from __future__ import annotations

from datetime import datetime
import re
from urllib.parse import urlparse

from app.connectors.base import CanonicalJob
from app.services.llm_client import LLMClient


class DiscoveryNormalizerService:
    LINKEDIN_LISTING_RE = re.compile(r"linkedin\.com/jobs/[^/?#]+-jobs(?:[/?#]|$)")
    LISTING_TITLE_RE = re.compile(
        r"^\d+[,+]?\s+.+jobs?\s+in\s+.+$|jobs?\s+in\s+.+$|explore top content|find curated posts|search results|job search",
        re.IGNORECASE,
    )

    def __init__(self) -> None:
        self.llm = LLMClient()

    def normalize(
        self,
        *,
        source: str,
        provider: str,
        model: str | None,
        plan: dict,
        search_item: dict,
        raw_content: str | None = None,
        fallback_payload: dict | None = None,
    ) -> CanonicalJob | None:
        fallback = fallback_payload or {}
        normalized = None
        if provider != "mock":
            normalized = self._normalize_with_llm(
                source=source,
                provider=provider,
                model=model,
                plan=plan,
                search_item=search_item,
                raw_content=raw_content,
                fallback_payload=fallback,
            )
        if not normalized:
            normalized = self._fallback(search_item=search_item, plan=plan, fallback_payload=fallback)
        if not normalized:
            return None

        canonical_url = str(normalized.get("canonical_url") or search_item.get("url") or fallback.get("url") or "")
        apply_url = str(normalized.get("apply_url") or canonical_url)
        title = self._clean_title(str(normalized.get("title") or search_item.get("title") or fallback.get("title") or fallback.get("positionName") or fallback.get("jobTitle") or "Untitled role"))
        if self._looks_like_listing_title(title):
            return None
        if not self._looks_like_job_result(canonical_url, normalized):
            return None

        salary_min = self._float_or_none(normalized.get("salary_min"))
        salary_max = self._float_or_none(normalized.get("salary_max"))
        applicant_count = self._int_or_none(normalized.get("applicant_count"))
        fallback_title = fallback.get("title") or fallback.get("positionName") or fallback.get("jobTitle") or "Untitled role"
        fallback_location = fallback.get("location") or fallback.get("locationText") or plan.get("location_scope") or "Unknown"
        fallback_remote = fallback.get("remoteType") or "unknown"
        fallback_employment = fallback.get("employmentType") or plan.get("employment_type") or "unknown"
        fallback_experience = fallback.get("experienceLevel") or plan.get("experience_band") or "unknown"
        fallback_salary_currency = fallback.get("salaryCurrency") or "USD"
        location_text = self._clean_location(str(normalized.get("location_text") or fallback_location))
        responsibilities = self._normalize_string_list(normalized.get("responsibilities"))
        qualifications = self._normalize_string_list(normalized.get("qualifications"))
        benefits = self._normalize_string_list(normalized.get("benefits"))
        metadata = {
            "confidence_label": "web_discovered" if source == "tavily" else "scraper_derived",
            "discovery_provider": source,
            "applicant_count": applicant_count,
            "plan": plan,
            "normalization": {
                "structured": True,
                "provider": provider,
                "model": model,
            },
            "structured_details": {
                "role_summary": str(normalized.get("role_summary") or normalized.get("description") or search_item.get("content") or "")[:600],
                "responsibilities": responsibilities,
                "qualifications": qualifications,
                "benefits": benefits,
                "why_it_stands_out": str(normalized.get("why_it_stands_out") or ""),
            },
        }
        if fallback:
            metadata["raw_source_item"] = fallback
        return CanonicalJob(
            external_job_id=str(normalized.get("external_job_id") or canonical_url or normalized.get("title") or "unknown"),
            title=title,
            company_name=str(normalized.get("company_name") or self._company_from_url(canonical_url)),
            description=str(normalized.get("description") or raw_content or search_item.get("content") or ""),
            location_text=location_text,
            remote_type=str(normalized.get("remote_type") or plan.get("remote_type") or fallback_remote),
            employment_type=str(normalized.get("employment_type") or fallback_employment),
            experience_level=str(normalized.get("experience_level") or fallback_experience),
            source_primary=source,
            canonical_url=canonical_url,
            apply_url=apply_url,
            posted_at=self._parse_date(normalized.get("posted_at_iso") or fallback.get("postedAt")),
            salary_min=salary_min,
            salary_max=salary_max,
            salary_currency=str(normalized.get("salary_currency") or fallback_salary_currency),
            skills=[str(skill) for skill in (normalized.get("skills") or []) if str(skill).strip()],
            metadata_json=metadata,
        )

    def extract_listing_jobs(
        self,
        *,
        source: str,
        provider: str,
        model: str | None,
        plan: dict,
        search_item: dict,
        raw_content: str | None = None,
    ) -> list[CanonicalJob]:
        content = (raw_content or search_item.get("content") or "").strip()
        if not content or provider == "mock":
            return []
        prompt = (
            "Return JSON only with a top-level key jobs, where jobs is an array of up to 3 objects.\n"
            "Each object must use keys title, company_name, location_text, remote_type, employment_type, "
            "experience_level, applicant_count, posted_at_iso, role_summary, skills.\n"
            "Extract the clearest individual job opportunities from this page or snippet. "
            "If no specific jobs are present, return {\"jobs\": []}.\n"
            f"User query: {plan.get('raw_query') or plan.get('search_query')}\n"
            f"Listing title: {search_item.get('title')}\n"
            f"Listing url: {search_item.get('url')}\n"
            f"Listing content: {content[:7000]}\n"
        )
        try:
            payload, actual_provider, model_name = self.llm.complete_json_resilient(
                provider=provider,
                model=model,
                prompt=prompt,
                system_prompt="You extract structured individual job leads from listing pages. Return JSON only.",
            )
        except Exception:
            return []

        jobs: list[CanonicalJob] = []
        for index, item in enumerate(payload.get("jobs") or []):
            title = self._clean_title(str(item.get("title") or "").strip())
            company_name = str(item.get("company_name") or self._company_from_url(str(search_item.get("url") or ""))).strip()
            if not title or self._looks_like_listing_title(title):
                continue
            summary = str(item.get("role_summary") or search_item.get("content") or "").strip()
            metadata = {
                "confidence_label": "web_discovered" if source == "tavily" else "scraper_derived",
                "discovery_provider": source,
                "normalization": {
                    "structured": True,
                    "provider": actual_provider,
                    "model": model_name,
                    "from_listing_page": True,
                },
                "structured_details": {
                    "role_summary": summary[:600],
                    "responsibilities": [],
                    "qualifications": [],
                    "benefits": [],
                    "why_it_stands_out": "",
                },
            }
            jobs.append(
                CanonicalJob(
                    external_job_id=f"{search_item.get('url', 'listing')}#{index}:{title}",
                    title=title,
                    company_name=company_name or "Unknown",
                    description=summary,
                    location_text=self._clean_location(str(item.get("location_text") or plan.get("location_scope") or "Unknown")),
                    remote_type=str(item.get("remote_type") or plan.get("remote_type") or "unknown"),
                    employment_type=str(item.get("employment_type") or plan.get("employment_type") or "unknown"),
                    experience_level=str(item.get("experience_level") or plan.get("experience_band") or "unknown"),
                    source_primary=source,
                    canonical_url=str(search_item.get("url") or ""),
                    apply_url=str(search_item.get("url") or ""),
                    posted_at=self._parse_date(item.get("posted_at_iso")),
                    skills=[str(skill) for skill in (item.get("skills") or []) if str(skill).strip()],
                    metadata_json=metadata,
                )
            )
        return jobs[:3]

    def _normalize_with_llm(
        self,
        *,
        source: str,
        provider: str,
        model: str | None,
        plan: dict,
        search_item: dict,
        raw_content: str | None,
        fallback_payload: dict,
    ) -> dict | None:
        prompt = (
            "Return JSON only with keys is_job_posting, title, company_name, location_text, salary_min, salary_max, "
            "salary_currency, applicant_count, posted_at_iso, apply_url, canonical_url, remote_type, employment_type, "
            "experience_level, description, skills, role_summary, responsibilities, qualifications, benefits, why_it_stands_out.\n"
            "Normalize this web result into a structured job row. If it is clearly a search page, category page, or not about a specific role, set is_job_posting to false.\n"
            "If the page is imperfect but still appears to describe one specific job opportunity, keep it as a job posting and extract the best structured fields you can.\n"
            "Prefer a clean title, company, location, apply URL, concise summary, responsibilities, qualifications, and benefits.\n"
            f"Source provider: {source}\n"
            f"User query: {plan.get('raw_query') or plan.get('search_query')}\n"
            f"Search title: {search_item.get('title')}\n"
            f"Search url: {search_item.get('url')}\n"
            f"Search snippet: {search_item.get('content')}\n"
            f"Fallback source item JSON: {fallback_payload}\n"
            f"Extracted content: {(raw_content or '')[:7000]}\n"
        )
        try:
            payload, _, _ = self.llm.complete_json_resilient(
                provider=provider,
                model=model,
                prompt=prompt,
                system_prompt="You normalize search and scraping results into structured job postings. Return JSON only.",
            )
            return payload if payload.get("is_job_posting", True) else None
        except Exception:
            return None

    def _fallback(self, *, search_item: dict, plan: dict, fallback_payload: dict) -> dict | None:
        url = str(search_item.get("url") or fallback_payload.get("url") or "")
        title = str(search_item.get("title") or fallback_payload.get("title") or fallback_payload.get("positionName") or fallback_payload.get("jobTitle") or "Untitled role")
        if not self._looks_like_job_url(url):
            return None
        cleaned_title = self._clean_title(title)
        if self._looks_like_listing_title(cleaned_title):
            return None
        company = fallback_payload.get("companyName") or fallback_payload.get("company") or fallback_payload.get("organization")
        return {
            "title": cleaned_title,
            "company_name": company or self._company_from_url(url),
            "location_text": self._clean_location(str(fallback_payload.get("location") or fallback_payload.get("locationText") or plan.get("location_scope") or "Unknown")),
            "apply_url": fallback_payload.get("applyUrl") or url,
            "canonical_url": url,
            "remote_type": fallback_payload.get("remoteType") or "unknown",
            "employment_type": fallback_payload.get("employmentType") or plan.get("employment_type"),
            "experience_level": fallback_payload.get("experienceLevel") or plan.get("experience_band"),
            "description": fallback_payload.get("description") or search_item.get("content"),
            "salary_min": fallback_payload.get("salaryMin"),
            "salary_max": fallback_payload.get("salaryMax"),
            "salary_currency": fallback_payload.get("salaryCurrency") or "USD",
            "applicant_count": fallback_payload.get("applicantCount"),
            "skills": [],
        }

    def _looks_like_job_result(self, url: str, normalized: dict) -> bool:
        if self._looks_like_listing_title(str(normalized.get("title") or "")):
            return False
        if normalized.get("apply_url") or normalized.get("applicant_count") or normalized.get("salary_min") or normalized.get("posted_at_iso"):
            return True
        if self._has_structured_signal(normalized):
            return True
        return self._looks_like_job_url(url)

    def _looks_like_job_url(self, url: str) -> bool:
        lowered = url.lower()
        if self.LINKEDIN_LISTING_RE.search(lowered):
            return False
        positive = [
            "/jobs/view/",
            "/viewjob",
            "/job/",
            "/jobs/",
            "/job-details/",
            "/jobs/details/",
            "/positions/",
            "/careers/job",
            "/careers/jobs/",
            "job-listing",
        ]
        negative = [
            "/jobs/search",
            "/jobs-",
            "/q-",
            "/search?",
            "/search/",
            "/company/",
        ]
        if any(marker in lowered for marker in ["/jobs/view/", "/viewjob", "job-listing", "/job-details/"]):
            return True
        if any(marker in lowered for marker in negative):
            return False
        if "/jobs/" in lowered and "/jobs/search" not in lowered:
            return True
        return any(marker in lowered for marker in positive)

    def _clean_title(self, value: str) -> str:
        for separator in [" - ", " | "]:
            if separator in value:
                return value.split(separator, 1)[0].strip()
        return value.strip()

    def _looks_like_listing_title(self, value: str) -> bool:
        cleaned = value.strip()
        if not cleaned:
            return True
        return bool(self.LISTING_TITLE_RE.search(cleaned))

    def _has_structured_signal(self, normalized: dict) -> bool:
        title = str(normalized.get("title") or "").strip()
        company = str(normalized.get("company_name") or "").strip()
        summary = " ".join(
            [
                str(normalized.get("role_summary") or ""),
                str(normalized.get("description") or ""),
                " ".join(self._normalize_string_list(normalized.get("responsibilities"))),
                " ".join(self._normalize_string_list(normalized.get("qualifications"))),
            ]
        ).lower()
        if not title or self._looks_like_listing_title(title):
            return False
        if company and len(company) > 1 and any(marker in summary for marker in ["responsib", "qualif", "apply", "experience", "team", "role"]):
            return True
        return False

    def _clean_location(self, value: str) -> str:
        cleaned = value.strip()
        lowered = cleaned.lower()
        replacements = {
            "united states": "United States",
            "us": "United States",
            "usa": "United States",
        }
        if lowered in replacements:
            return replacements[lowered]
        if cleaned and cleaned == lowered:
            return cleaned.title()
        return cleaned or "Unknown"

    def _normalize_string_list(self, value) -> list[str]:
        if isinstance(value, list):
            return [str(item).strip(" -•") for item in value if str(item).strip()][:6]
        if isinstance(value, str) and value.strip():
            return [segment.strip(" -•") for segment in value.split("\n") if segment.strip()][:6]
        return []

    def _company_from_url(self, url: str) -> str:
        domain = urlparse(url).netloc.replace("www.", "")
        return (domain.split(".")[0].replace("-", " ").title() or "Unknown").strip()

    def _parse_date(self, value) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None

    def _float_or_none(self, value) -> float | None:
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None

    def _int_or_none(self, value) -> int | None:
        try:
            return int(value) if value is not None else None
        except (TypeError, ValueError):
            return None
