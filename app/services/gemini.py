from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from app.models.schemas import MetricResult, Recommendation

logger = logging.getLogger(__name__)


class GeminiRecommendations:
    def __init__(self, key_path: str = "MarketingAssistantGeminiKey"):
        self.key_path = Path(key_path)

    def _load_key(self) -> str:
        if not self.key_path.exists():
            raise RuntimeError("Gemini key file is missing")
        key = self.key_path.read_text(encoding="utf-8").strip()
        if not key:
            raise RuntimeError("Gemini key file is empty")
        return key

    def generate(self, metrics: list[MetricResult], overall_score: float) -> tuple[list[Recommendation], str]:
        try:
            from google import genai
            from google.genai import types
            key = self._load_key()
            client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=12000))
            payload = {
                "metrics": [
                    metric.model_dump(exclude={"why_it_matters", "measurement", "good_result", "bad_result", "weight", "score"})
                    for metric in metrics
                    if getattr(metric, "assessment_status", "assessed") != "not_assessable" and metric.findings
                ],
            }
            prompt = (
                "Use only the supplied SEO findings. Never invent pages, URLs, metric values, or scores. "
                "Return JSON with a 'recommendations' array. Describe short alt text as needing review, not as definitely incorrect. Do not claim search penalties; base importance only on actual evidence. Each item has priority (Critical/High/Medium/Low), "
                "title, affected_urls, reason, and action. Prioritize actual problems and keep it concise.\n"
                + json.dumps(payload, ensure_ascii=False)
            )
            response = None
            model_name = "gemini-3.5-flash-lite"
            config = types.GenerateContentConfig(response_mime_type="application/json")
            try:
                start_time = time.monotonic()
                response = client.models.generate_content(model=model_name, contents=prompt, config=config)
                generation_time = time.monotonic() - start_time
                logger.info("Gemini generation time: %.2f seconds", generation_time)
            except Exception as model_error:
                logger.info("Gemini model %s unavailable: %s", model_name, model_error.__class__.__name__)
            if response is None:
                raise RuntimeError("No configured free-tier Gemini model was available")
            text = response.text.strip()
            if text.startswith("```"):
                text = text.strip("`").strip()
                if text.lower().startswith("json"):
                    text = text[4:].strip()
            parsed = json.loads(text)
            parsing_time = time.monotonic() - (start_time + generation_time)
            logger.info("Gemini response parsing time: %.2f seconds", parsing_time)
            recs = self._validate_recommendations(parsed.get("recommendations", []), metrics)
            if recs:
                return recs, "gemini"
        except Exception as exc:
            logger.warning("Gemini unavailable; using deterministic fallback: %s", exc.__class__.__name__)
        return self.fallback(metrics), "fallback"

    def generate_with_details(self, metrics: list[MetricResult], overall_score: float):
        timings = {"gemini_generation_ms": 0.0, "gemini_response_parse_ms": 0.0}
        try:
            from google import genai
            from google.genai import types
            key = self._load_key()
            client = genai.Client(api_key=key, http_options=types.HttpOptions(timeout=12000))
            payload = {"metrics": [
                metric.model_dump(exclude={"why_it_matters", "measurement", "good_result", "bad_result", "weight", "score"})
                for metric in metrics
                if getattr(metric, "assessment_status", "assessed") != "not_assessable" and metric.findings
            ]}
            prompt = ("Use only the supplied SEO findings. Never invent pages, URLs, metric values, or scores. "
                      "Return JSON with a 'recommendations' array. Describe short alt text as needing review, not as definitely incorrect. Do not claim search penalties; base importance only on actual evidence. Each item has priority (Critical/High/Medium/Low), "
                      "title, affected_urls, reason, and action. Prioritize actual problems and keep it concise.\n"
                      + json.dumps(payload, ensure_ascii=False))
            generation_start = time.perf_counter()
            try:
                response = client.models.generate_content(
                    model="gemini-3.5-flash-lite",
                    contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json"),
                )
                timings["gemini_generation_ms"] = (time.perf_counter() - generation_start) * 1000
            except Exception:
                timings["gemini_generation_ms"] = (time.perf_counter() - generation_start) * 1000
                return self.fallback(metrics), "fallback", timings

            parse_start = time.perf_counter()
            text = response.text.strip()
            if text.startswith("```"):
                text = text.strip("`").strip()
                if text.lower().startswith("json"):
                    text = text[4:].strip()
            parsed = json.loads(text)
            recs = self._validate_recommendations(parsed.get("recommendations", []), metrics)
            timings["gemini_response_parse_ms"] = (time.perf_counter() - parse_start) * 1000
            if recs:
                return recs, "gemini", timings
        except Exception as exc:
            logger.warning("Gemini unavailable; using deterministic fallback: %s", exc.__class__.__name__)
        timings["gemini_response_parse_ms"] = timings.get("gemini_response_parse_ms", 0.0)
        return self.fallback(metrics), "fallback", timings

    def _validate_recommendations(self, items: list[dict], metrics: list[MetricResult]) -> list[Recommendation]:
        allowed_priorities = {"Critical", "High", "Medium", "Low"}
        known_urls = set()
        for metric in metrics:
            for finding in metric.findings:
                known_urls.update(str(finding.get(key)) for key in ("page", "source_page", "destination_url", "resource_url", "image_url") if finding.get(key))
                known_urls.update(str(url) for url in finding.get("source_pages", []) if isinstance(url, str))
                for nested in finding.get("affected_images", []) + finding.get("missing_images", []):
                    if nested.get("image_url"):
                        known_urls.add(str(nested["image_url"]))
        result = []
        for item in items[:5]:
            if not isinstance(item, dict):
                continue
            priority = item.get("priority")
            if priority not in allowed_priorities:
                continue
            urls = [url for url in item.get("affected_urls", []) if isinstance(url, str) and url in known_urls]
            title = str(item.get("title", "")).strip()
            reason = str(item.get("reason", "")).strip()
            action = str(item.get("action", "")).strip()
            if title and reason and action:
                result.append(Recommendation(priority=priority, title=title, affected_urls=urls, reason=reason, action=action))
        return result

    def fallback(self, metrics: list[MetricResult]) -> list[Recommendation]:
        recs = []
        for metric in metrics:
            if getattr(metric, "assessment_status", "assessed") == "not_assessable" and metric.name != "Broken Internal Links":
                continue
            if not metric.findings:
                continue

            if metric.name == "Heading Structure":
                carousel_findings = [finding for finding in metric.findings if finding.get("carousel_detected")]
                if carousel_findings:
                    urls = list(dict.fromkeys(finding["page"] for finding in carousel_findings if finding.get("page")))
                    recs.append(Recommendation(
                        priority="Low",
                        title="Review carousel heading structure",
                        affected_urls=urls,
                        reason=metric.summary,
                        action="Do not remove valid carousel H1 elements solely because static HTML contains several. Preserve semantic heading order and verify browser visibility before changing heading levels.",
                    ))
                    continue

            if metric.name == "Broken Internal Links":
                classifications = {finding.get("classification") for finding in metric.findings}
                if classifications and classifications <= {"not_checked_deadline", "request_failed", "restricted_access", "rate_limited", "uncertain_client_error"}:
                    urls = [finding["destination_url"] for finding in metric.findings if finding.get("destination_url")][:5]
                    recs.append(Recommendation(
                        priority="Medium",
                        title="Complete broken-link verification",
                        affected_urls=urls,
                        reason=metric.summary,
                        action="Recheck unresolved destinations within the configured deadline and review restricted or rate-limited responses without treating them as confirmed broken links.",
                    ))
                    continue

            urls = []
            for finding in metric.findings[:5]:
                for key in ("page", "source_page", "destination_url", "resource_url", "image_url"):
                    if finding.get(key):
                        urls.append(str(finding[key]))
                for nested in finding.get("affected_images", []) + finding.get("missing_images", []):
                    if nested.get("image_url"):
                        urls.append(str(nested["image_url"]))
                for source in finding.get("source_pages", []):
                    urls.append(str(source))
            urls = list(dict.fromkeys(urls))

            actions = {
                "Title and Meta Description": ("High", "Fix title and meta descriptions", "Write a unique, relevant title and summary for affected pages that fall outside the documented length ranges."),
                "Broken Internal Links": ("Critical", "Repair confirmed broken links", "Update or remove confirmed 404/410 or 5xx destinations and redirect old URLs only when appropriate."),
                "Heading Structure": ("High", "Improve page heading structure", "Use one H1 per page and organize H2/H3 sections in a logical reading order."),
                "Image Alt Text": ("Medium", "Review image alt text", "Review missing or short alt attributes. Preserve explicit empty alt values for decorative images and add useful descriptions only for informative images."),
                "HTTPS Security": ("Critical", "Resolve HTTPS issues", "Replace active HTTP embedded resources and enforce HTTPS for affected pages; HTTP navigation links are reported separately and do not by themselves indicate active mixed content."),
            }
            priority, title, action = actions[metric.name]
            recs.append(Recommendation(priority=priority, title=title, affected_urls=urls,
                                       reason=metric.summary, action=action))

        priority_order = {"Critical": 0, "High": 1, "Medium": 2, "Low": 3}
        return sorted(recs, key=lambda item: priority_order[item.priority])[:5]
