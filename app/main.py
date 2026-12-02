from __future__ import annotations

import logging
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.models.schemas import AuditRequest, AuditResponse, ErrorResponse
from app.services.crawler import Crawler, URLValidationError
from app.services.gemini import GeminiRecommendations
from app.services.seo import SEOAnalyzer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("marketing_assistant")

app = FastAPI(title="AI Marketing Intelligence Assistant", version="1.0.0")
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.exception_handler(URLValidationError)
async def url_validation_handler(request: Request, exc: URLValidationError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.get("/", include_in_schema=False)
def index():
    return FileResponse("app/static/index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "AI Marketing Intelligence Assistant"}


@app.post("/api/audit", response_model=AuditResponse, responses={400: {"model": ErrorResponse}, 422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}})
def audit(request: AuditRequest):
    start_url = str(request.url)
    try:
        crawler = Crawler(request.max_pages, request.timeout_seconds, request.max_depth)
        crawl_started = time.perf_counter()
        pages, crawl = crawler.crawl(start_url)
        crawl_ms = round((time.perf_counter() - crawl_started) * 1000, 1)
        if not pages:
            raise HTTPException(status_code=502, detail="The audit could not crawl any HTML pages. Verify the URL is reachable and try again.")
        seo_started = time.perf_counter()
        analyzer = SEOAnalyzer(crawler.session, request.timeout_seconds)
        metrics, overall, explanation, broken_details = analyzer.analyze_with_details(
            pages, start_url, request.broken_link_deadline_seconds
        )
        seo_ms = round((time.perf_counter() - seo_started) * 1000, 1)
        ai_started = time.perf_counter()
        recommendations, ai_status, gemini_details = GeminiRecommendations().generate_with_details(metrics, overall)
        ai_ms = round((time.perf_counter() - ai_started) * 1000, 1)
        crawl.broken_link_deadline_seconds = request.broken_link_deadline_seconds
        crawl.broken_destinations_checked = int(broken_details["checked_destinations"])
        crawl.confirmed_broken_destinations = int(broken_details["confirmed_broken_destinations"])
        crawl.uncertain_destinations = int(broken_details["uncertain_destinations"])
        crawl.broken_destinations_not_checked = int(broken_details["not_checked_deadline_destinations"])
        return AuditResponse(crawl=crawl, metrics=metrics, overall_score=overall,
                             score_explanation=explanation, recommendations=recommendations,
                             ai_status=ai_status,
                             stage_timings_ms={**broken_details, **gemini_details,
                                               "crawl": crawl_ms, "seo_analysis": seo_ms,
                                               "gemini_or_fallback": ai_ms,
                                               "total": round(crawl_ms + seo_ms + ai_ms, 1)})
    except URLValidationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Unexpected audit failure")
        raise HTTPException(status_code=502, detail="The website audit failed due to an unexpected crawler or response error.")
