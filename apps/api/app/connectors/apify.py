from __future__ import annotations

import json
import re
from datetime import datetime
from urllib.parse import quote

import httpx

from app.connectors.base import CanonicalJob
from app.services.discovery_normalizer import DiscoveryNormalizerService


class ApifyConnector:
    slug = "apify"
    display_name = "Apify"
    DEFAULT_ACTOR_ID = "apify/rag-web-browser"
    JOB_LINK_RE = re.compile(r"\[(?P<title>[^\]]+)\]\((?P<url>https?://[^\s)]+)\)")
    COMPANY_RE = re.compile(r"^#### \[(?P<company>.+?)\]\(")
    APPLICANT_RE = re.compile(r"(?P<count>\d+)\+?\s+applicants?", re.IGNORECASE)
    POSTED_RE = re.compile(r"\s+\d+\s+(?:minute|minutes|hour|hours|day|days|week|weeks|month|months)\s+ago$", re.IGNORECASE)

    def __init__(self, *, api_token: str | None, actor_id: str | None, input_template_json: str | None = None, max_results: int = 8) -> None:
        self.api_token = api_token
        self.actor_id = actor_id
        self.input_template_json = input_template_json
        self.max_results = max_results
        self.normalizer = DiscoveryNormalizerService()

    def search_jobs(self, plan: dict, *, llm_provider: str = "ollama", llm_model: str | None = None) -> list[CanonicalJob]:
        if not self.api_token:
            raise ValueError("Apify API token is missing")
        actor_id = self.actor_id or self.DEFAULT_ACTOR_ID
        actor_input = self._build_actor_input(plan)
        response = httpx.post(
            f"https://api.apify.com/v2/acts/{quote(actor_id, safe='')}/run-sync-get-dataset-items",
            params={"token": self.api_token},
            json=actor_input,
            timeout=120,
        )
        response.raise_for_status()
        items = response.json()
        jobs: list[CanonicalJob] = []
        candidates = self._extract_candidates(items if isinstance(items, list) else [])
        for index, item in enumerate(candidates[: max(self.max_results, 1)]):
            url = item.get("url") or item.get("applyUrl") or item.get("jobUrl") or ""
            normalized = self.normalizer.normalize(
                source=self.slug,
                provider=llm_provider,
                model=llm_model,
                plan=plan,
                search_item={
                    "title": item.get("title") or item.get("positionName") or item.get("jobTitle") or "Untitled role",
                    "url": url,
                    "content": item.get("description") or item.get("snippet") or item.get("text") or "",
                },
                raw_content=item.get("description") or item.get("text") or item.get("snippet") or "",
                fallback_payload=item,
            )
            if normalized:
                jobs.append(normalized)
        return jobs

    def _extract_candidates(self, items: list[dict]) -> list[dict]:
        seen_urls: set[str] = set()
        candidates: list[dict] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            direct_candidates = self._extract_markdown_jobs(item.get("markdown") or "")
            for candidate in direct_candidates:
                url = str(candidate.get("url") or "")
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)
                candidates.append(candidate)

            direct_url = (
                item.get("url")
                or item.get("applyUrl")
                or item.get("jobUrl")
                or (item.get("metadata") or {}).get("url")
                or (item.get("searchResult") or {}).get("url")
            )
            if self.normalizer._looks_like_job_url(str(direct_url or "")) and str(direct_url) not in seen_urls:
                seen_urls.add(str(direct_url))
                candidates.append(
                    {
                        "title": item.get("title")
                        or item.get("jobTitle")
                        or (item.get("metadata") or {}).get("title")
                        or (item.get("searchResult") or {}).get("title")
                        or "Untitled role",
                        "url": direct_url,
                        "description": item.get("description")
                        or item.get("text")
                        or item.get("snippet")
                        or item.get("markdown")
                        or "",
                        "companyName": item.get("companyName"),
                        "location": item.get("location") or item.get("locationText"),
                        "applicantCount": item.get("applicantCount"),
                    }
                )
        return candidates

    def _extract_markdown_jobs(self, markdown: str) -> list[dict]:
        if not markdown:
            return []
        jobs: list[dict] = []
        lines = [line.rstrip() for line in markdown.splitlines()]
        index = 0
        while index < len(lines):
            line = lines[index].strip()
            if not line.startswith("*"):
                index += 1
                continue
            match = self.JOB_LINK_RE.search(line)
            if not match:
                index += 1
                continue
            url = match.group("url")
            if not self.normalizer._looks_like_job_url(url):
                index += 1
                continue

            title = match.group("title").strip()
            company_name = None
            location_text = None
            applicant_count = None
            snippet_lines: list[str] = []
            cursor = index + 1
            while cursor < len(lines):
                candidate_line = lines[cursor].strip()
                if candidate_line.startswith("*   [") or candidate_line.startswith("* ["):
                    break
                if candidate_line:
                    snippet_lines.append(candidate_line)
                    if candidate_line.startswith("### "):
                        title = candidate_line.removeprefix("### ").strip()
                    elif company_match := self.COMPANY_RE.match(candidate_line):
                        company_name = company_match.group("company").strip()
                    elif not location_text and not candidate_line.startswith("#") and not candidate_line.startswith("["):
                        location_text = self.POSTED_RE.sub("", candidate_line).strip()
                    if not applicant_count:
                        applicant_match = self.APPLICANT_RE.search(candidate_line)
                        if applicant_match:
                            try:
                                applicant_count = int(applicant_match.group("count"))
                            except ValueError:
                                applicant_count = None
                cursor += 1

            jobs.append(
                {
                    "title": title,
                    "url": url,
                    "description": "\n".join(snippet_lines[:8]),
                    "companyName": company_name,
                    "location": location_text,
                    "applicantCount": applicant_count,
                }
            )
            index = cursor
        return jobs

    def _build_actor_input(self, plan: dict) -> dict:
        if not self.actor_id or self.actor_id == self.DEFAULT_ACTOR_ID:
            query_variants = plan.get("search_queries") or [plan.get("search_query") or plan.get("clean_query") or plan.get("raw_query") or ""]
            return {
                "query": query_variants[0],
                "queries": query_variants[:3],
                "maxResults": max(self.max_results, 8),
                "outputFormats": ["markdown"],
            }
        if self.input_template_json:
            raw = self.input_template_json.replace("{{query}}", plan["search_query"])
            raw = raw.replace("{{keywords}}", " ".join(plan.get("keywords", [])))
            raw = raw.replace("{{posted_within_days}}", str(plan.get("posted_within_days", 7)))
            return json.loads(raw)
        return {"queries": plan["search_query"]}

    def _parse_date(self, value: str | None) -> datetime | None:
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
