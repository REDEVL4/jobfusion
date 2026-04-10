from __future__ import annotations

from datetime import datetime
from urllib.parse import urlparse

import httpx

from app.connectors.base import CanonicalJob
from app.services.discovery_normalizer import DiscoveryNormalizerService


class TavilyConnector:
    slug = "tavily"
    display_name = "Tavily"

    def __init__(self, *, api_key: str | None, max_results: int = 10, include_domains: list[str] | None = None) -> None:
        self.api_key = api_key
        self.max_results = max_results
        self.include_domains = include_domains or []
        self.normalizer = DiscoveryNormalizerService()

    def search_jobs(self, plan: dict, *, llm_provider: str = "ollama", llm_model: str | None = None) -> list[CanonicalJob]:
        if not self.api_key:
            raise ValueError("Tavily API key is missing")
        raw_results = self._search_results(plan)
        extract_map = self._extract_pages(plan, raw_results)
        jobs: list[CanonicalJob] = []
        seen_external_ids: set[str] = set()
        for index, item in enumerate(raw_results):
            normalized = self.normalizer.normalize(
                source=self.slug,
                provider=llm_provider,
                model=llm_model,
                plan=plan,
                search_item=item,
                raw_content=extract_map.get(item.get("url", ""), item.get("content") or ""),
            )
            if normalized:
                normalized.posted_at = normalized.posted_at or self._parse_date(item.get("published_date"))
                normalized.metadata_json["domain"] = urlparse(item.get("url", "")).netloc.replace("www.", "")
                if normalized.external_job_id not in seen_external_ids:
                    seen_external_ids.add(normalized.external_job_id)
                    jobs.append(normalized)
                continue

            listing_jobs = self.normalizer.extract_listing_jobs(
                source=self.slug,
                provider=llm_provider,
                model=llm_model,
                plan=plan,
                search_item=item,
                raw_content=extract_map.get(item.get("url", ""), item.get("content") or ""),
            )
            for listing_job in listing_jobs:
                listing_job.posted_at = listing_job.posted_at or self._parse_date(item.get("published_date"))
                listing_job.metadata_json["domain"] = urlparse(item.get("url", "")).netloc.replace("www.", "")
                if listing_job.external_job_id in seen_external_ids:
                    continue
                seen_external_ids.add(listing_job.external_job_id)
                jobs.append(listing_job)
        return jobs

    def _search_results(self, plan: dict) -> list[dict]:
        include_domains = self.include_domains or plan.get("include_domains", [])
        seen_urls: set[str] = set()
        merged_results: list[dict] = []
        queries = [self._build_search_query(plan, variant) for variant in (plan.get("search_queries") or [plan.get("search_query")])]
        for raw_query in queries[:3]:
            response = httpx.post(
                "https://api.tavily.com/search",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "api_key": self.api_key,
                    "query": raw_query,
                    "include_domains": include_domains,
                    "topic": "general",
                    "search_depth": "advanced",
                    "max_results": min(int(self.max_results), 12),
                    "include_answer": False,
                    "include_raw_content": False,
                },
                timeout=45,
            )
            response.raise_for_status()
            payload = response.json()
            for item in payload.get("results", []):
                url = item.get("url")
                if not url or url in seen_urls:
                    continue
                seen_urls.add(url)
                merged_results.append(item)
        return merged_results[: min(int(self.max_results), 20)]

    def _extract_pages(self, plan: dict, results: list[dict]) -> dict[str, str]:
        urls = [item.get("url") for item in results if item.get("url")]
        if not urls:
            return {}
        response = httpx.post(
            "https://api.tavily.com/extract",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "api_key": self.api_key,
                "urls": urls[: min(len(urls), 5)],
                "query": plan["search_query"],
                "extract_depth": "advanced",
                "format": "text",
                "chunks_per_source": 3,
            },
            timeout=60,
        )
        response.raise_for_status()
        payload = response.json()
        return {item.get("url", ""): item.get("raw_content", "") for item in payload.get("results", [])}

    def _build_search_query(self, plan: dict, query_text: str | None = None) -> str:
        base_query = str(query_text or plan.get("search_query") or plan.get("raw_query") or "").strip()
        compact_query = " ".join(base_query.split())
        if len(compact_query) > 240:
            keywords = [str(item).strip() for item in (plan.get("keywords") or []) if str(item).strip()]
            compact_query = " ".join(keywords[:12]) or compact_query[:240]
        return f"{compact_query} job opening apply link OR careers"

    def _parse_date(self, value: str | None) -> datetime | None:
        if not value:
            return None
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
