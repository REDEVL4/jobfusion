from __future__ import annotations

import re
from typing import Any

from app.config import settings
from app.services.llm_client import LLMClient


class QueryPlannerService:
    DEFAULT_DOMAINS = [
        "linkedin.com",
        "indeed.com",
        "glassdoor.com",
        "careerbuilder.com",
        "wellfound.com",
        "roberthalf.com",
        "ziprecruiter.com",
    ]

    def __init__(self) -> None:
        self.llm = LLMClient()

    def plan(self, query: str, *, provider: str = "ollama", model: str | None = None) -> dict[str, Any]:
        cleaned_query = self.clean_query(query)
        prompt = (
            "Return JSON only with keys search_query, search_queries, keywords, role_titles, include_domains, employment_type, experience_band, "
            "location_scope, sponsorship_required, posted_within_days, remote_type, salary_focus, direct_apply_required, query_summary.\n"
            "Turn the following natural language job search into a web discovery plan.\n"
            "Prefer direct job posting URLs over generic search or category pages, but still produce a broad enough query to discover real openings.\n"
            "Write search_query for web search and scraping so it targets actual job openings, posting recency, candidate level, sponsorship, "
            "and salary if requested. Also write search_queries as 2 to 4 progressively broader variants.\n"
            f"User query: {cleaned_query}\n"
        )
        try:
            payload, resolved_provider, model_name = self.llm.complete_json_resilient(
                provider=provider,
                model=model,
                prompt=prompt,
                system_prompt="You turn job search requests into structured JSON plans for web discovery.",
            )
            return {
                "search_query": payload.get("search_query") or cleaned_query,
                "search_queries": self._normalize_query_list(payload.get("search_queries"), cleaned_query),
                "keywords": payload.get("keywords") or [],
                "role_titles": payload.get("role_titles") or [],
                "include_domains": payload.get("include_domains") or self.DEFAULT_DOMAINS,
                "employment_type": payload.get("employment_type"),
                "experience_band": payload.get("experience_band"),
                "location_scope": payload.get("location_scope"),
                "sponsorship_required": payload.get("sponsorship_required"),
                "posted_within_days": payload.get("posted_within_days") or 7,
                "remote_type": payload.get("remote_type"),
                "salary_focus": payload.get("salary_focus"),
                "direct_apply_required": payload.get("direct_apply_required", True),
                "query_summary": payload.get("query_summary") or cleaned_query,
                "raw_query": query,
                "clean_query": cleaned_query,
                "planner_provider": resolved_provider,
                "planner_model": model_name,
            }
        except Exception:
            return self.fallback_plan(query)

    def fallback_plan(self, query: str) -> dict[str, Any]:
        cleaned_query = self.clean_query(query)
        lowered = cleaned_query.lower()
        posted_within_days = 1 if "24 hour" in lowered or "24 hours" in lowered else 7
        sponsorship_required = "visa" in lowered or "sponsorship" in lowered or "h1b" in lowered
        role_titles = self._infer_role_titles(cleaned_query)
        location_scope = self._infer_location_scope(lowered)
        search_query = self._build_discovery_query(
            role_titles=role_titles,
            location_scope=location_scope,
            posted_within_days=posted_within_days,
            sponsorship_required=sponsorship_required,
            remote_type="remote" if "remote" in lowered else None,
            employment_type="full_time" if "full time" in lowered else None,
            experience_band="entry_to_mid" if "entry" in lowered or "mid" in lowered else None,
            salary_focus="salary" if "salary" in lowered else None,
        )
        return {
            "search_query": search_query,
            "search_queries": self._fallback_search_queries(
                search_query=search_query,
                role_titles=role_titles,
                location_scope=location_scope,
                sponsorship_required=sponsorship_required,
                posted_within_days=posted_within_days,
            ),
            "keywords": [token for token in cleaned_query.replace(",", " ").split() if len(token) > 2][:12],
            "role_titles": role_titles,
            "include_domains": self.DEFAULT_DOMAINS,
            "employment_type": "full_time" if "full time" in lowered else None,
            "experience_band": "entry_to_mid" if "entry" in lowered or "mid" in lowered else None,
            "location_scope": location_scope,
            "sponsorship_required": sponsorship_required,
            "posted_within_days": posted_within_days,
            "remote_type": "remote" if "remote" in lowered else None,
            "salary_focus": "salary" if "salary" in lowered else None,
            "direct_apply_required": True,
            "query_summary": cleaned_query,
            "raw_query": query,
            "clean_query": cleaned_query,
            "planner_provider": "fallback",
            "planner_model": "rules",
        }

    def clean_query(self, query: str) -> str:
        cleaned = " ".join(query.strip().split())
        prefixes = [
            "use apify to search",
            "use tavily to search",
            "use apify search",
            "use tavily search",
        ]
        lowered = cleaned.lower()
        for prefix in prefixes:
            if lowered.startswith(prefix):
                cleaned = cleaned[len(prefix):].strip(" :,-")
                lowered = cleaned.lower()
                break

        structured_markers = [
            ". Return a structured table with:",
            " Return a structured table with:",
            ". return a structured table with:",
        ]
        for marker in structured_markers:
            index = cleaned.lower().find(marker.lower())
            if index >= 0:
                cleaned = cleaned[:index].strip()
                break

        cleaned = cleaned.replace("[", "(").replace("]", ")")
        cleaned = cleaned.replace("+", " OR ")
        cleaned = " ".join(cleaned.split())
        return cleaned

    def provider_for_planning(self) -> tuple[str, str | None]:
        provider = "ollama" if settings.OLLAMA_BASE_URL else settings.LLM_PROVIDER
        model = settings.OLLAMA_MODEL if provider == "ollama" else settings.OPENAI_MODEL
        return provider, model

    def _normalize_query_list(self, value: Any, fallback: str) -> list[str]:
        if isinstance(value, list):
            items = [" ".join(str(item).split()) for item in value if str(item).strip()]
            return items[:4] or [fallback]
        if isinstance(value, str) and value.strip():
            return [" ".join(value.split())]
        return [fallback]

    def _infer_role_titles(self, query: str) -> list[str]:
        lowered = query.lower()
        known_titles = [
            "data engineer",
            "data analyst",
            "data scientist",
            "junior data scientist",
            "machine learning engineer",
            "analytics engineer",
            "business intelligence engineer",
        ]
        matched = [title for title in known_titles if title in lowered]
        if matched:
            return matched[:4]
        words = [token for token in query.replace(",", " ").split() if token]
        if not words:
            return ["data engineer"]
        return [" ".join(words[:4])]

    def _infer_location_scope(self, lowered: str) -> str | None:
        if "united states" in lowered or "usa" in lowered or re.search(r"\bus\b", lowered):
            return "United States"
        return None

    def _build_discovery_query(
        self,
        *,
        role_titles: list[str],
        location_scope: str | None,
        posted_within_days: int,
        sponsorship_required: bool,
        remote_type: str | None,
        employment_type: str | None,
        experience_band: str | None,
        salary_focus: str | None,
    ) -> str:
        title_clause = " OR ".join(f'"{title}"' for title in role_titles[:4]) if role_titles else '"data engineer"'
        clauses = [title_clause, "job opening"]
        if location_scope:
            clauses.append(location_scope)
        if posted_within_days <= 1:
            clauses.append("posted in the last 24 hours")
        elif posted_within_days:
            clauses.append(f"posted in the last {posted_within_days} days")
        if sponsorship_required:
            clauses.append('"visa sponsorship" OR "H1B sponsorship"')
        if remote_type:
            clauses.append(remote_type.replace("_", " "))
        if employment_type:
            clauses.append(employment_type.replace("_", " "))
        if experience_band == "entry_to_mid":
            clauses.append("entry level OR junior OR mid level")
        elif experience_band:
            clauses.append(experience_band.replace("_", " "))
        if salary_focus:
            clauses.append("salary")
        return " ".join(clauses)

    def _fallback_search_queries(
        self,
        *,
        search_query: str,
        role_titles: list[str],
        location_scope: str | None,
        sponsorship_required: bool,
        posted_within_days: int,
    ) -> list[str]:
        titles = " OR ".join(f'"{title}"' for title in role_titles[:3]) if role_titles else search_query
        variants = [
            search_query,
            f"{titles} {location_scope or ''} job opening apply now".strip(),
            f"{titles} {location_scope or ''} posted in the last {max(posted_within_days, 1)} days".strip(),
        ]
        if sponsorship_required:
            variants.append(f'{titles} {location_scope or ""} "visa sponsorship" "H1B sponsorship"'.strip())
        deduped: list[str] = []
        for item in variants:
            normalized = " ".join(item.split())
            if normalized and normalized not in deduped:
                deduped.append(normalized)
        return deduped[:4]
