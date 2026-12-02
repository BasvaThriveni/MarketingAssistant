from pydantic import BaseModel, Field, HttpUrl
from typing import Any, Optional


class AuditRequest(BaseModel):
    url: HttpUrl
    max_pages: int = Field(default=20, ge=1, le=50)
    timeout_seconds: float = Field(default=8.0, ge=1.0, le=30.0)
    max_depth: int = Field(default=3, ge=0, le=5)
    broken_link_deadline_seconds: float = Field(default=8.0, ge=1.0, le=60.0)


class CrawlInfo(BaseModel):
    start_url: str
    crawled_pages: int
    discovered_links: int
    failed_requests: int
    skipped_external_links: int
    max_pages: int
    max_depth: int
    unique_internal_destinations: int = 0
    unique_crawled_urls: int = 0
    limitations: list[str] = []
    broken_link_deadline_seconds: float = 8.0
    broken_destinations_checked: int = 0
    confirmed_broken_destinations: int = 0
    uncertain_destinations: int = 0
    broken_destinations_not_checked: int = 0


class MetricResult(BaseModel):
    name: str
    score: float
    weight: float
    pass_status: str
    assessment_status: str = "assessed"
    assessed_items: int = 0
    coverage: float | None = None
    unique_assets_assessed: int = 0
    decorative_items: int = 0
    placeholder_items: int = 0
    review_items: int = 0
    summary: str
    why_it_matters: str
    measurement: str
    good_result: str
    bad_result: str
    findings: list[dict[str, Any]]


class Recommendation(BaseModel):
    priority: str
    title: str
    affected_urls: list[str] = []
    reason: str
    action: str


class AuditResponse(BaseModel):
    crawl: CrawlInfo
    metrics: list[MetricResult]
    overall_score: float
    score_explanation: str
    recommendations: list[Recommendation]
    ai_status: str
    stage_timings_ms: dict[str, float] = {}


class ErrorResponse(BaseModel):
    detail: str
