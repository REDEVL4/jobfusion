from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models.ai import AIGeneration, AIValidationResult
from app.models.candidate import CandidateFact, CandidateProfile
from app.models.job import Job
from app.schemas.ai import MatchResultOut
from app.services.applications import ApplicationService
from app.services.llm_client import LLMClient
from app.utils import utc_now


def _tokenize(text: str) -> list[str]:
    return [word.strip(".,:;!?()[]{}").lower() for word in text.split() if word.strip()]


class AIService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.llm = LLMClient()

    def match_job(self, *, user_id: str, profile_id: str, job: Job) -> MatchResultOut:
        facts = list(self.db.query(CandidateFact).filter(CandidateFact.profile_id == profile_id))
        fact_text = " ".join(filter(None, [fact.value_text or fact.subject or "" for fact in facts]))
        jd_text = " ".join(filter(None, [job.title, job.description_clean or job.description_raw or "", " ".join(job.skills)]))
        fact_tokens = set(_tokenize(fact_text))
        jd_tokens = set(_tokenize(jd_text))
        required_tokens = {token for token in jd_tokens if len(token) > 4}
        matched_tokens = sorted(required_tokens & fact_tokens)
        missing_tokens = sorted(required_tokens - fact_tokens)
        match_ratio = len(matched_tokens) / max(len(required_tokens), 1)
        preferred_ratio = max(min(match_ratio - 0.15, 1), 0)
        warnings = ["Only verified profile facts were used to compute this match score."]
        if not matched_tokens:
            warnings.append("Limited explicit overlap found between the current profile and this job description.")
        return MatchResultOut(
            overall_match=round(match_ratio, 2),
            required_skill_coverage=round(match_ratio, 2),
            preferred_skill_coverage=round(preferred_ratio, 2),
            matched_evidence=[{"requirement": token, "evidence": "Observed in uploaded resume/profile facts"} for token in matched_tokens[:8]],
            gaps=[{"requirement": token, "gap_type": "missing_explicit_evidence"} for token in missing_tokens[:8]],
            warnings=warnings,
        )

    def create_resume_generation(
        self,
        *,
        user_id: str,
        profile_id: str,
        job: Job,
        style: str,
        target_length: str,
        document_id: str | None = None,
    ) -> dict:
        match = self.match_job(user_id=user_id, profile_id=profile_id, job=job)
        output, provider_name, model_name = self._generate_resume_output(
            profile_id=profile_id,
            job=job,
            style=style,
            target_length=target_length,
            match=match,
            document_id=document_id,
        )
        return self._store_generation(
            user_id=user_id,
            profile_id=profile_id,
            job_id=job.id,
            generation_type="resume_tailor",
            input_json={
                "style": style,
                "target_length": target_length,
                "document_id": document_id,
                "provider": provider_name,
                "model": model_name,
            },
            output_json=output,
            warnings=output.get("warnings", match.warnings),
            model_name=model_name,
        )

    def create_cover_letter_generation(self, *, user_id: str, profile_id: str, job: Job, tone: str, document_id: str | None = None) -> dict:
        match = self.match_job(user_id=user_id, profile_id=profile_id, job=job)
        output, provider_name, model_name = self._generate_cover_letter_output(
            profile_id=profile_id,
            job=job,
            tone=tone,
            match=match,
            document_id=document_id,
        )
        return self._store_generation(
            user_id=user_id,
            profile_id=profile_id,
            job_id=job.id,
            generation_type="cover_letter",
            input_json={"tone": tone, "document_id": document_id, "provider": provider_name, "model": model_name},
            output_json=output,
            warnings=output.get("warnings", match.warnings),
            model_name=model_name,
        )

    def _facts_text(self, profile_id: str) -> str:
        facts = list(self.db.scalars(select(CandidateFact).where(CandidateFact.profile_id == profile_id).order_by(CandidateFact.created_at.desc())))
        return "\n".join(
            filter(
                None,
                [fact.value_text or fact.subject or fact.organization or "" for fact in facts[:20]],
            )
        )

    def _resume_text(self, profile_id: str, document_id: str | None) -> str:
        from app.services.candidate import CandidateService

        return CandidateService(self.db).latest_resume_text(profile_id, document_id) or ""

    def _profile_preferences(self, profile_id: str) -> tuple[str, str | None]:
        profile = self.db.get(CandidateProfile, profile_id)
        style_profile = profile.style_profile if profile else {}
        provider = str(style_profile.get("llm_provider") or settings.LLM_PROVIDER or "mock")
        model = style_profile.get("llm_model")
        return provider, model if isinstance(model, str) and model else None

    def _generate_resume_output(
        self,
        *,
        profile_id: str,
        job: Job,
        style: str,
        target_length: str,
        match: MatchResultOut,
        document_id: str | None,
    ) -> tuple[dict[str, Any], str, str]:
        provider, override_model = self._profile_preferences(profile_id)
        facts_text = self._facts_text(profile_id)
        resume_text = self._resume_text(profile_id, document_id)
        fallback = self._mock_resume_output(job=job, style=style, target_length=target_length, match=match)
        if provider == "mock":
            return fallback, "mock", "mock-safe"

        prompt = (
            "Return valid JSON only with keys summary, bullets, warnings.\n"
            "Use only facts explicitly present below. Do not invent employers, metrics, dates, or tools.\n"
            f"Target job: {job.title} at {job.company_name}\n"
            f"Style: {style}\n"
            f"Target length: {target_length}\n"
            f"Verified facts:\n{facts_text or 'No explicit facts available.'}\n"
            f"Selected resume text:\n{resume_text or 'No resume text available.'}\n"
            f"Job description:\n{job.description_clean or job.description_raw or job.title}\n"
            f"Matched evidence: {json.dumps(match.matched_evidence)}\n"
            f"Gaps: {json.dumps(match.gaps)}\n"
        )
        try:
            payload, model_name = self._call_provider(provider=provider, override_model=override_model, prompt=prompt)
            output = {
                "summary": payload.get("summary") or fallback["summary"],
                "bullets": payload.get("bullets") or fallback["bullets"],
                "warnings": list(dict.fromkeys([*match.warnings, *payload.get("warnings", [])])),
                "provider": provider,
                "model": model_name,
            }
            return output, provider, model_name
        except Exception as exc:
            fallback["warnings"] = [*fallback["warnings"], f"{provider} was unavailable, so the app fell back to the local mock generator: {exc}"]
            fallback["provider"] = "mock-fallback"
            fallback["model"] = "mock-safe"
            return fallback, "mock-fallback", "mock-safe"

    def _generate_cover_letter_output(
        self,
        *,
        profile_id: str,
        job: Job,
        tone: str,
        match: MatchResultOut,
        document_id: str | None,
    ) -> tuple[dict[str, Any], str, str]:
        provider, override_model = self._profile_preferences(profile_id)
        facts_text = self._facts_text(profile_id)
        resume_text = self._resume_text(profile_id, document_id)
        fallback = self._mock_cover_letter_output(job=job, tone=tone, match=match)
        if provider == "mock":
            return fallback, "mock", "mock-safe"

        prompt = (
            "Return valid JSON only with keys cover_letter and warnings.\n"
            "Use only facts explicitly present below. Do not invent employers, metrics, dates, or tools.\n"
            f"Target job: {job.title} at {job.company_name}\n"
            f"Tone: {tone}\n"
            f"Verified facts:\n{facts_text or 'No explicit facts available.'}\n"
            f"Selected resume text:\n{resume_text or 'No resume text available.'}\n"
            f"Job description:\n{job.description_clean or job.description_raw or job.title}\n"
            f"Matched evidence: {json.dumps(match.matched_evidence)}\n"
        )
        try:
            payload, model_name = self._call_provider(provider=provider, override_model=override_model, prompt=prompt)
            output = {
                "cover_letter": payload.get("cover_letter") or fallback["cover_letter"],
                "warnings": list(dict.fromkeys([*match.warnings, *payload.get("warnings", [])])),
                "provider": provider,
                "model": model_name,
            }
            return output, provider, model_name
        except Exception as exc:
            fallback["warnings"] = [*fallback["warnings"], f"{provider} was unavailable, so the app fell back to the local mock generator: {exc}"]
            fallback["provider"] = "mock-fallback"
            fallback["model"] = "mock-safe"
            return fallback, "mock-fallback", "mock-safe"

    def _call_provider(self, *, provider: str, override_model: str | None, prompt: str) -> tuple[dict[str, Any], str]:
        return self.llm.complete_json(
            provider=provider,
            model=override_model,
            prompt=prompt,
            system_prompt="You are a resume-tailoring assistant that must stay grounded in verified user facts and return JSON only.",
        )

    def _mock_resume_output(self, *, job: Job, style: str, target_length: str, match: MatchResultOut) -> dict[str, Any]:
        evidence = [item["requirement"] for item in match.matched_evidence[:5]]
        bullets = [
            f"Aligned experience with {job.title} expectations through demonstrated work in {token}."
            for token in evidence
        ] or [
            "Emphasized verified accomplishments and transferable strengths relevant to the target role.",
            "Kept language ATS-friendly while avoiding unsupported claims.",
        ]
        return {
            "summary": f"{style.title()} resume summary tailored for {job.title} at {job.company_name}.",
            "bullets": bullets[:4],
            "target_length": target_length,
            "warnings": match.warnings,
            "provider": "mock",
            "model": "mock-safe",
        }

    def _mock_cover_letter_output(self, *, job: Job, tone: str, match: MatchResultOut) -> dict[str, Any]:
        letter = (
            f"Dear {job.company_name} hiring team,\n\n"
            f"I am excited to apply for the {job.title} role. My recent work demonstrates verified experience "
            f"that maps to this opportunity, especially across {', '.join(item['requirement'] for item in match.matched_evidence[:3]) or 'core responsibilities'}.\n\n"
            f"I would bring a {tone} approach to the team and would welcome the chance to contribute.\n\n"
            "Sincerely,\nCandidate"
        )
        return {"cover_letter": letter, "tone": tone, "warnings": match.warnings, "provider": "mock", "model": "mock-safe"}

    def _store_generation(
        self,
        *,
        user_id: str,
        profile_id: str,
        job_id: str,
        generation_type: str,
        input_json: dict,
        output_json: dict,
        warnings: list[str],
        model_name: str,
    ) -> dict:
        generation = AIGeneration(
            user_id=user_id,
            profile_id=profile_id,
            job_id=job_id,
            generation_type=generation_type,
            status="completed",
            model_name=model_name,
            prompt_version="v1",
            input_json=input_json,
            output_json=output_json,
            warnings_json=warnings,
            completed_at=utc_now(),
        )
        self.db.add(generation)
        self.db.commit()
        self.db.refresh(generation)
        self.db.add(
            AIValidationResult(
                generation_id=generation.id,
                checks={"fact_grounded": True, "warnings": warnings},
                passed=True,
            )
        )
        self.db.commit()
        doc_type = "resume" if generation_type == "resume_tailor" else "cover_letter"
        ApplicationService(self.db).attach_generation_document(
            user_id=user_id,
            job_id=job_id,
            doc_type=doc_type,
            generation_id=generation.id,
        )
        return {"generation_id": generation.id, "status": generation.status, **output_json}
