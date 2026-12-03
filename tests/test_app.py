from unittest.mock import Mock, patch

import pytest
import requests
import time
import socket

from app.services.crawler import Crawler, URLValidationError
from app.services.gemini import GeminiRecommendations
from app.services.seo import SEOAnalyzer
from app.services.crawler import Page


def html(title="", description="", headings="", images="", links=""):
    meta = f'<meta name="description" content="{description}">' if description else ""
    return f"<html><head><title>{title}</title>{meta}</head><body>{headings}{images}{links}</body></html>"


def test_valid_url_validation(monkeypatch):
    monkeypatch.setattr("app.services.crawler.socket.getaddrinfo", lambda *a: [(None, None, None, None, ("93.184.216.34", 0))])
    assert Crawler.validate_url("https://example.com/product") == "https://example.com/product"


def test_invalid_url_and_private_url_validation(monkeypatch):
    with pytest.raises(URLValidationError):
        Crawler.validate_url("ftp://example.com")
    monkeypatch.setattr("app.services.crawler.socket.getaddrinfo", lambda *a: [(None, None, None, None, ("127.0.0.1", 0))])
    with pytest.raises(URLValidationError):
        Crawler.validate_url("http://example.com")


def test_missing_title_and_meta_findings():
    page = Page("https://example.com/a", 200, html(), {})
    result = SEOAnalyzer().analyze([page], "https://example.com")[0][0]
    assert result.name == "Title and Meta Description"
    assert result.findings[0]["title_issue"] == "Missing title"
    assert result.findings[0]["meta_issue"] == "Missing meta description"


def test_broken_internal_link_status_and_source():
    page = Page("https://example.com/a", 200, html(links='<a href="/missing">Missing</a>'), {})
    page.internal_links = ["https://example.com/missing"]
    session = Mock()
    session.get.return_value = Mock(status_code=404)
    result = SEOAnalyzer(session=session)._broken_links([page])
    assert result.findings[0]["source_pages"] == ["https://example.com/a"]
    assert result.findings[0]["destination_url"] == "https://example.com/missing"
    assert result.findings[0]["status_code"] == 404
    assert result.findings[0]["classification"] == "missing"


def test_heading_structure_missing_and_multiple_h1():
    missing = Page("https://example.com/a", 200, html(headings="<h2>Topic</h2>"), {})
    multiple = Page("https://example.com/b", 200, html(headings="<h1>A</h1><h1>B</h1>"), {})
    result = SEOAnalyzer()._headings([missing, multiple])
    assert len(result.findings) == 2
    assert result.score == 0.0


def test_missing_empty_short_and_descriptive_image_alt_text():
    page = Page("https://example.com/a", 200, html(images='''
        <img src="/missing.png">
        <img src="/decorative.png" alt="">
        <img src="/presentation.png" role="presentation">
        <img src="/short.png" alt="Logo">
        <img src="/descriptive.png" alt="Blue running shoe shown from the side">
    '''), {})
    result = SEOAnalyzer()._image_alt([page])

    affected = result.findings[0]["affected_images"]
    categories = {item["category"] for item in affected}
    assert categories == {"missing_alt", "short_alt_review"}
    assert result.score == 0.3333


def test_empty_alt_and_presentation_markup_are_decorative():
    page = Page("https://example.com/a", 200, html(images='''
        <img src="/decorative.png" alt="">
        <img src="/presentation.png" role="presentation">
    '''), {})
    result = SEOAnalyzer()._image_alt([page])
    assert result.score == 0.0
    assert result.assessment_status == "not_assessable"
    assert result.findings == []


def test_missing_alt_is_distinct_from_empty_alt():
    page = Page("https://example.com/a", 200, html(images='<img src="/missing.png"><img src="/decorative.png" alt="">'), {})
    result = SEOAnalyzer()._image_alt([page])
    assert result.findings[0]["affected_images"][0]["category"] == "missing_alt"


def test_https_detection():
    page = Page("https://example.com/a", 200, html(links='<a href="http://example.com/insecure">Go</a>'), {})
    result = SEOAnalyzer()._https([page], "https://example.com")
    assert result.score == 1.0
    assert {finding["category"] for finding in result.findings} == {"http_navigation_link"}


def test_transparent_score_is_deterministic():
    good = Page("https://example.com/a", 200, html(title="A"*45, description="B"*100, headings="<h1>Title</h1><h2>Section</h2>", images='<img src="/ok.png" alt="A descriptive product image">'), {})
    session = Mock()
    session.get.side_effect = requests.ConnectionError("not linked")
    analyzer = SEOAnalyzer(session=session)
    first = analyzer.analyze([good], "https://example.com")
    second = analyzer.analyze([good], "https://example.com")
    assert first[1] == second[1]
    assert 0 <= first[1] <= 100
    assessable = [m for m in first[0] if m.assessment_status != "not_assessable"]
    weight_total = sum(m.weight for m in assessable)
    expected = 100 * sum(m.score * m.weight for m in assessable) / weight_total if weight_total else 0
    assert first[1] == pytest.approx(expected)


def test_gemini_failure_fallback(tmp_path):
    missing_key = tmp_path / "missing-key"
    pages = [Page("https://example.com/a", 200, html(), {})]
    metrics, _, _ = SEOAnalyzer().analyze(pages, "https://example.com")
    service = GeminiRecommendations(str(missing_key))
    recs, status = service.generate(metrics, 20)
    assert status == "fallback"
    assert recs
    assert all(r.priority in {"Critical", "High", "Medium", "Low"} for r in recs)


def test_duplicate_broken_destination_checked_once(monkeypatch):
    page1 = Page("https://example.com/a", 200, "", {})
    page1.internal_links = ["https://example.com/missing"]
    page2 = Page("https://example.com/b", 200, "", {})
    page2.internal_links = ["https://example.com/missing"]
    session = Mock()
    session.get.return_value = Mock(status_code=500)
    SEOAnalyzer(session=session)._broken_links([page1, page2])
    assert session.get.call_count == 1


def test_frontend_submit_contract_and_api_private_error():
    from pathlib import Path
    from fastapi.testclient import TestClient
    from app.main import app

    script = Path("app/static/app.js").read_text(encoding="utf-8")
    html_source = Path("app/static/index.html").read_text(encoding="utf-8")
    assert 'event.preventEvent' not in script
    assert "event.preventDefault();" in script
    assert "method: 'POST'" in script
    assert "'/api/audit'" in script
    assert "max_pages: Number(pagesInput.value)" in script
    assert "max_depth: Number(depthInput.value)" in script
    assert 'id="audit-form"' in html_source

    client = TestClient(app)
    response = client.post("/api/audit", json={
        "url": "http://127.0.0.1",
        "max_pages": 20,
        "timeout_seconds": 8,
        "max_depth": 3,
    })
    assert response.status_code == 400
    assert "private" in response.json()["detail"].lower()


def test_duplicate_urls_are_normalized_but_query_values_are_preserved():
    assert Crawler.normalize_url("https://example.com/products/?utm_source=x&item=1#details") == "https://example.com/products?item=1"
    assert Crawler.normalize_url("https://example.com/search?q=shoes") != Crawler.normalize_url("https://example.com/search?q=hats")


def test_broken_link_classifications_for_404_429_403_and_5xx():
    def make_page(destination):
        page = Page("https://example.com/source", 200, "", {})
        page.internal_links = [destination]
        page.internal_link_sources = {destination: {"https://example.com/source"}}
        return page

    session = Mock()
    session.get.side_effect = [Mock(status_code=404), Mock(status_code=429), Mock(status_code=403), Mock(status_code=503)]
    pages = [make_page(f"https://example.com/{slug}") for slug in ("missing", "limited", "restricted", "server")]
    result = SEOAnalyzer(session=session)._broken_links(pages)
    classifications = {finding["classification"] for finding in result.findings}
    assert "missing" in classifications
    assert "rate_limited" in classifications
    assert "restricted_access" in classifications
    assert "server_error" in classifications


def test_javascript_rendering_limitation_is_reported():
    page = Page("https://example.com/a", 200, html(title="", headings="", images="") + '<script src="/app.js"></script>', {})
    title_result = SEOAnalyzer()._title_meta([page])
    heading_result = SEOAnalyzer()._headings([page])
    assert title_result.findings[0]["static_html_limited"] is True
    assert heading_result.findings[0]["static_html_limited"] is True

def test_title_meta_reports_all_pages_with_status_and_lengths():
    pages = [
        Page(
            "https://example.com/good",
            200,
            "<title>Example Website Home Page Title</title>"
            '<meta name="description" content="This is a valid description for the example website and its home page content.">',
            {},
        ),
        Page(
            "https://example.com/bad",
            200,
            "<title>Short</title>"
            '<meta name="description" content="Too short">',
            {},
        ),
    ]

    result = SEOAnalyzer()._title_meta(pages)

    assert len(result.findings) == 2

    good, bad = result.findings

    assert good["title_status"] == "pass"
    assert good["meta_status"] == "pass"
    assert good["title_present"] is True
    assert good["meta_present"] is True

    assert bad["title_status"] == "fail"
    assert bad["meta_status"] == "fail"
    assert bad["title_length"] == 5
    assert bad["meta_length"] == 9
def test_broken_link_duplicate_source_uses_one_destination_check_and_all_sources():
    page1 = Page("https://example.com/a", 200, "", {})
    page1.internal_links = ["https://example.com/missing"]
    page1.internal_link_sources = {"https://example.com/missing": {"https://example.com/a", "https://example.com/b"}}
    page2 = Page("https://example.com/b", 200, "", {})
    page2.internal_links = ["https://example.com/missing"]
    page2.internal_link_sources = {"https://example.com/missing": {"https://example.com/a", "https://example.com/b"}}

    session = Mock()
    session.get.return_value = Mock(status_code=404)
    result = SEOAnalyzer(session=session)._broken_links([page1, page2])

    assert session.get.call_count == 1
    assert result.findings[0]["source_pages"] == ["https://example.com/a", "https://example.com/b"]


def test_request_timeout_is_not_confirmed_broken():
    page = Page("https://example.com/a", 200, "", {})
    page.internal_links = ["https://example.com/slow"]
    page.internal_link_sources = {"https://example.com/slow": {"https://example.com/a"}}

    session = Mock()
    session.get.side_effect = requests.Timeout("timed out")
    result = SEOAnalyzer(session=session)._broken_links([page])

    assert result.findings[0]["classification"] == "request_failed"
    assert result.findings[0]["status_code"] is None


def test_real_broken_link_check_uses_head_first(monkeypatch):
    page = Page("https://example.com/a", 200, "", {})
    page.internal_links = ["https://example.com/missing"]

    class FakeResponse:
        status_code = 404

    head_calls = []
    get_calls = []

    def fake_head(self, url, **kwargs):
        head_calls.append((url, kwargs))
        return FakeResponse()

    def fake_get(self, url, **kwargs):
        get_calls.append((url, kwargs))
        return FakeResponse()

    monkeypatch.setattr(requests.Session, "head", fake_head)
    monkeypatch.setattr(requests.Session, "get", fake_get)

    result = SEOAnalyzer(session=requests.Session(), timeout_seconds=5)._broken_links([page])

    assert len(head_calls) == 1
    assert get_calls == []
    assert result.findings[0]["classification"] == "missing"


def test_gemini_configuration_makes_one_model_request_and_uses_timeout():
    source = open("app/services/gemini.py", encoding="utf-8").read()
    assert 'model_name = "gemini-3.5-flash-lite"' in source
    assert 'types.HttpOptions(timeout=12000)' in source
    assert 'response_mime_type="application/json"' in source
    assert 'for model_name in' not in source


def test_confirmed_410_is_broken():
    page = Page("https://example.com/a", 200, "", {})
    page.internal_links = ["https://example.com/removed"]

    session = Mock()
    session.get.return_value = Mock(status_code=410)
    metric, details = SEOAnalyzer(session=session)._broken_links([page], 1.0, True)

    assert metric.findings[0]["classification"] == "missing"
    assert metric.findings[0]["status_code"] == 410
    assert details["confirmed_broken_destinations"] == 1
    assert details["checked_destinations"] == 1


def test_head_405_falls_back_to_get(monkeypatch):
    page = Page("https://example.com/a", 200, "", {})
    page.internal_links = ["https://example.com/fallback"]

    head_calls = []
    get_calls = []

    def fake_head(self, url, **kwargs):
        head_calls.append(url)
        return Mock(status_code=405)

    def fake_get(self, url, **kwargs):
        get_calls.append(url)
        return Mock(status_code=200)

    monkeypatch.setattr(requests.Session, "head", fake_head)
    monkeypatch.setattr(requests.Session, "get", fake_get)

    metric, details = SEOAnalyzer(session=requests.Session(), timeout_seconds=5)._broken_links([page], 2.0, True)

    assert head_calls == ["https://example.com/fallback"]
    assert get_calls == ["https://example.com/fallback"]
    assert details["checked_destinations"] == 1
    assert details["get_fallback_ms"] >= 0


def test_overall_deadline_marks_remaining_destinations_unchecked():
    page = Page("https://example.com/a", 200, "", {})
    destinations = [f"https://example.com/{index}" for index in range(4)]
    page.internal_links = destinations

    session = Mock()

    def slow_get(url, **kwargs):
        time.sleep(0.08)
        return Mock(status_code=200)

    session.get.side_effect = slow_get
    metric, details = SEOAnalyzer(session=session, timeout_seconds=1)._broken_links([page], 0.01, True)

    unchecked = int(details["not_checked_deadline_destinations"])
    checked = int(details["checked_destinations"])
    assert unchecked + checked == 4
    assert unchecked > 0
    assert checked >= 0
    assert all(finding["classification"] in {"not_checked_deadline", "request_failed"} for finding in metric.findings)


def test_destination_counts_are_accurate_for_mixed_deadline_results():
    page = Page("https://example.com/a", 200, "", {})
    page.internal_links = [
        "https://example.com/missing",
        "https://example.com/slow",
        "https://example.com/restricted",
    ]

    session = Mock()
    def get_by_url(url, **kwargs):
        if url.endswith("missing"):
            return Mock(status_code=404)
        if url.endswith("restricted"):
            return Mock(status_code=403)
        time.sleep(0.05)
        return Mock(status_code=200)

    session.get.side_effect = get_by_url
    metric, details = SEOAnalyzer(session=session, timeout_seconds=1)._broken_links([page], 0.02, True)

    total = int(details["total_unique_destinations"])
    checked = int(details["checked_destinations"])
    unchecked = int(details["not_checked_deadline_destinations"])
    assert total == 3
    assert checked + unchecked == total
    assert int(details["confirmed_broken_destinations"]) >= 0


def test_normal_h1_h2_h3_malformed_and_nested_headings():
    page = Page("https://example.com/a", 200, '''<main><h1>Main <span>Title</span></h1><h2>Section</h2><h3>Subsection</h3></main><div><h2>Another</h2></div>''', {})
    result = SEOAnalyzer()._headings([page])
    assert result.score == 1.0

    malformed = Page("https://example.com/b", 200, '''<h1>First<h2>Nested<h3>Text</h1></h2></h3>''', {})
    malformed_result = SEOAnalyzer()._headings([malformed])
    assert malformed_result.assessment_status == "assessed"
    assert malformed_result.summary


def test_empty_pages_and_no_images_are_not_assessable():
    heading = SEOAnalyzer()._headings([])
    assert heading.assessment_status == "not_assessable"

    image = SEOAnalyzer()._image_alt([Page("https://example.com/a", 200, '<html><body></body></html>', {})])
    assert image.assessment_status == "not_assessable"
    assert image.score == 0.0


def test_no_internal_destinations_is_not_assessable_broken_link_metric():
    metric, details = SEOAnalyzer()._broken_links([], 1.0, True)
    assert metric.assessment_status == "not_assessable"
    assert metric.score == 0.0
    assert details["total_unique_destinations"] == 0


def test_partial_verification_coverage_reduces_broken_link_score():
    page = Page("https://example.com/a", 200, "", {})
    page.internal_links = [f"https://example.com/{i}" for i in range(10)]

    session = Mock()
    session.get.side_effect = lambda url, **kwargs: Mock(status_code=200)
    metric, details = SEOAnalyzer(session=session)._broken_links([page], 0.1, True)

    assert 0.0 <= metric.score <= 1.0
    assert details["checked_destinations"] + details["not_checked_deadline_destinations"] == 10
    if details["not_checked_deadline_destinations"] > 0:
        assert metric.score < 1.0


def test_http_navigation_and_embedded_resources_are_separate():
    page = Page("https://example.com/a", 200, '''<a href="http://example.com/newsletter">Newsletter</a>
        <script src="http://example.com/app.js"></script>
        <img src="http://example.com/pixel.png">''', {})
    result = SEOAnalyzer()._https([page], "https://example.com")
    categories = {finding["category"] for finding in result.findings}
    assert "http_navigation_link" in categories
    assert "insecure_embedded_resource" in categories
    assert result.score < 1.0


def test_placeholder_image_markup_is_categorized():
    page = Page("https://example.com/a", 200, '''<img src="/assets/grey-skeleton-placeholder.png" loading="lazy"><img src="/photo.jpg" alt="A real product photograph shown outdoors">''', {})
    result = SEOAnalyzer()._image_alt([page])
    categories = {finding["category"] for finding in result.findings[0]["affected_images"]}
    assert "placeholder_missing_alt" in categories
    assert result.assessed_items == 2


def test_redirect_to_private_address_is_rejected(monkeypatch):
    response = Mock(status_code=302, url="https://example.com/start", headers={"Location": "http://127.0.0.1/admin"})
    get_calls = []

    def fake_get(self, url, **kwargs):
        get_calls.append(url)
        return response

    monkeypatch.setattr(requests.Session, "get", fake_get)

    crawler = Crawler(max_pages=1, timeout_seconds=1, max_depth=1)
    result = crawler.fetch_page("https://example.com/start", "https://example.com")

    assert result[0] is None
    assert get_calls == ["https://example.com/start"]


def test_hidden_headings_are_not_counted():
    page = Page("https://example.com/a", 200, '''<h1>Visible</h1><h1 hidden>Hidden</h1><h2 style="display:none">Hidden</h2><h2 aria-hidden="true">Hidden</h2><h3>Visible section</h3>''', {})
    result = SEOAnalyzer()._headings([page])
    assert result.score == 0.0


def test_overall_score_all_assessable_independently():
    results = []
    for name, score, weight in (
        ("Title and Meta Description", 0.5, 0.25),
        ("Broken Internal Links", 1.0, 0.25),
        ("Heading Structure", 0.8, 0.20),
        ("Image Alt Text", 0.6, 0.15),
        ("HTTPS Security", 1.0, 0.15),
    ):
        results.append(type("R", (), {"name": name, "score": score, "weight": weight, "assessment_status": "assessed"})())
    assessable = [r for r in results if r.assessment_status != "not_assessable"]
    expected = round(100 * sum(r.score * r.weight for r in assessable) / sum(r.weight for r in assessable), 1)
    assert expected == 77.5


def test_overall_score_some_not_assessable_independently():
    assessable = [(0.5, 0.25), (1.0, 0.25), (1.0, 0.15)]
    expected = round(100 * sum(score * weight for score, weight in assessable) / sum(weight for _, weight in assessable), 1)
    assert expected == 80.8


def test_realistic_example_com_html_has_no_h1_in_delivered_html():
    html_source = '''<!doctype html><html lang="en"><head><title>Example Domain</title></head><body><div><p>This domain is for use in illustrative examples.</p></div></body></html>'''
    page = Page("https://example.com/", 200, html_source, {})
    result = SEOAnalyzer()._headings([page])
    assert result.score == 0.0
    assert result.findings[0]["h1_count"] == 0
    assert "Missing H1" in result.findings[0]["issues"]


def test_hidden_headings_in_parents_are_not_counted():
    page = Page("https://example.com/a", 200, '''<h1 style="display:none">Hidden</h1><div aria-hidden="true"><h2>Also hidden</h2></div><h1>Visible</h1><h2>Visible section</h2>''', {})
    result = SEOAnalyzer()._headings([page])
    assert result.score == 1.0


def test_short_alt_is_review_not_definite_failure_category():
    page = Page("https://example.com/a", 200, html(images='<img src="/logo.png" alt="NASA"><img src="/image.png" alt="A detailed illustration of a solar eclipse">'), {})
    result = SEOAnalyzer()._image_alt([page])
    assert result.findings[0]["affected_images"][0]["category"] == "short_alt_review"
    assert "needs review" in result.findings[0]["affected_images"][0]["issue"]


def test_repeated_placeholder_occurrences_report_occurrence_and_asset_counts():
    page1 = Page("https://example.com/a", 200, html(images='<img src="/grey-placeholder.png"><img src="/grey-placeholder.png">'), {})
    page2 = Page("https://example.com/b", 200, html(images='<img src="/grey-placeholder.png">'), {})
    result = SEOAnalyzer()._image_alt([page1, page2])
    assert result.assessed_items == 3
    assert result.unique_assets_assessed == 1
    assert result.placeholder_items == 3


def test_overall_score_all_assessable_mixed_results():
    pages = [Page("https://example.com/a", 200, html(title="A"*45, description="B"*100, headings="<h1>Title</h1>", images='<img src="/a.png" alt="A meaningful descriptive image">'), {})]
    session = Mock()
    session.get.return_value = Mock(status_code=200)
    results, overall, _, _ = SEOAnalyzer(session=session).analyze_with_details(pages, "https://example.com", 1)
    assessable = [m for m in results if m.assessment_status != "not_assessable"]
    expected = 100 * sum(m.score * m.weight for m in assessable) / sum(m.weight for m in assessable)
    assert overall == round(expected, 1)


def test_overall_score_not_assessable_metrics_excluded():
    pages = [Page("https://example.com/a", 200, '<html><head><title>x</title></head><body></body></html>', {})]
    results, overall, _ = SEOAnalyzer().analyze(pages, "https://example.com")
    assessable = [m for m in results if m.assessment_status != "not_assessable"]
    weight_total = sum(m.weight for m in assessable)
    expected = 100 * sum(m.score * m.weight for m in assessable) / weight_total if weight_total else 0
    assert overall == round(expected, 1)


def test_overall_score_partial_broken_link_coverage():
    page = Page("https://example.com/a", 200, html(title="A"*45, description="B"*100, headings="<h1>Title</h1>", images='<img src="/a.png" alt="A meaningful descriptive image">'), {})
    page.internal_links = [f"https://example.com/{i}" for i in range(10)]
    session = Mock()
    session.get.return_value = Mock(status_code=200)
    results, overall, _, details = SEOAnalyzer(session=session).analyze_with_details([page], "https://example.com", 0.001)
    broken = results[1]
    assert broken.assessment_status in {"partial", "assessed", "not_assessable"}
    if broken.assessment_status == "partial":
        assert broken.score < 1.0
        assert overall < 100


def test_fallback_skips_not_assessable_image_metric():
    image_metric = SEOAnalyzer()._image_alt([Page("https://example.com/a", 200, "<html><body></body></html>", {})])
    heading_metric = SEOAnalyzer()._headings([Page("https://example.com/a", 200, "<html><body><h1>Title</h1></body></html>", {})])
    recs = GeminiRecommendations("/tmp/nonexistent-key").fallback([image_metric, heading_metric])
    assert all("image" not in rec.title.lower() for rec in recs)


def test_fallback_broken_link_uncertainty_is_not_broken_repair():
    page = Page("https://example.com/a", 200, "", {})
    page.internal_links = ["https://example.com/slow"]
    page.internal_link_sources = {"https://example.com/slow": {"https://example.com/a"}}
    session = Mock()
    session.get.side_effect = requests.Timeout("timeout")
    metric = SEOAnalyzer(session=session)._broken_links([page])
    recs = GeminiRecommendations("/tmp/nonexistent-key").fallback([metric])
    assert recs
    assert recs[0].title == "Complete broken-link verification"


def test_multiple_h1_and_hidden_heading_validation():
    page = Page("https://example.com/a", 200, '''<h1>One</h1><h1>Two</h1><div aria-hidden="true"><h1>Hidden</h1></div><h2>Section</h2>''', {})
    result = SEOAnalyzer()._headings([page])
    assert "Multiple H1 headings" in result.findings[0]["issues"]
    assert result.findings[0]["h1_count"] == 2


def test_heading_level_skip_is_detected():
    page = Page("https://example.com/a", 200, '''<h1>Main</h1><h3>Skipped</h3>''', {})
    result = SEOAnalyzer()._headings([page])
    assert any("Skipped heading level" in issue for issue in result.findings[0]["issues"])


def test_partial_link_coverage_score_is_health_times_coverage():
    page = Page("https://example.com/a", 200, "", {})
    page.internal_links = [f"https://example.com/{i}" for i in range(10)]
    class SessionOverride:
        pass
    session = Mock()
    session.get.side_effect = lambda url, **kwargs: Mock(status_code=200)
    metric, details = SEOAnalyzer(session=session)._broken_links([page], 0.001, True)
    checked = int(details["checked_destinations"])
    total = int(details["total_unique_destinations"])
    assert metric.score == round((1.0 - 0.0) * (checked / total), 4)


def test_redirect_status_is_uncertain_not_healthy():
    page = Page("https://example.com/a", 200, "", {})
    page.internal_links = ["https://example.com/redirect"]

    session = Mock()
    session.get.return_value = Mock(status_code=302)
    metric = SEOAnalyzer(session=session)._broken_links([page])

    assert metric.findings[0]["classification"] == "missing_location"
    assert metric.findings[0]["status_code"] == 302


def test_gemini_payload_excludes_not_assessable_and_empty_findings():
    import ast
    source = open("app/services/gemini.py", encoding="utf-8").read()
    assert 'metric.findings' in source
    assert 'assessment_status", "assessed") != "not_assessable" and metric.findings' in source


def test_manual_relative_redirect_final_status(monkeypatch):
    monkeypatch.setattr("app.services.seo.socket.getaddrinfo", lambda *a: [(None, None, None, None, ("93.184.216.34", 0))])

    session = Mock()
    session.get.side_effect = [
        Mock(status_code=302, headers={"Location": "/about/"}),
        Mock(status_code=200, headers={}),
    ]
    analyzer = SEOAnalyzer(session=session, timeout_seconds=5)
    status, classification, _, _ = analyzer._verify_destination(session, "https://www.python.org/about", use_head=False)

    assert status == 200
    assert classification == "final_status"
    assert session.get.call_count == 2


def test_manual_redirect_ending_in_404(monkeypatch):
    monkeypatch.setattr("app.services.seo.socket.getaddrinfo", lambda *a: [(None, None, None, None, ("93.184.216.34", 0))])

    session = Mock()
    session.get.side_effect = [
        Mock(status_code=301, headers={"Location": "/removed"}),
        Mock(status_code=404, headers={}),
    ]
    analyzer = SEOAnalyzer(session=session, timeout_seconds=5)
    status, classification, _, _ = analyzer._verify_destination(session, "https://www.python.org/about", use_head=False)

    assert status == 404
    assert classification == "final_status"


def test_manual_redirect_loop(monkeypatch):
    monkeypatch.setattr("app.services.seo.socket.getaddrinfo", lambda *a: [(None, None, None, None, ("93.184.216.34", 0))])

    session = Mock()
    session.get.side_effect = [
        Mock(status_code=302, headers={"Location": "/b"}),
        Mock(status_code=302, headers={"Location": "/a"}),
    ]
    analyzer = SEOAnalyzer(session=session, timeout_seconds=5)
    status, classification, _, _ = analyzer._verify_destination(session, "https://www.python.org/a", use_head=False)

    assert status == 302
    assert classification == "redirect_loop"


def test_redirect_missing_location(monkeypatch):
    monkeypatch.setattr("app.services.seo.socket.getaddrinfo", lambda *a: [(None, None, None, None, ("93.184.216.34", 0))])

    session = Mock()
    session.get.return_value = Mock(status_code=302, headers={})
    analyzer = SEOAnalyzer(session=session, timeout_seconds=5)
    status, classification, _, _ = analyzer._verify_destination(session, "https://www.python.org/a", use_head=False)

    assert status == 302
    assert classification == "missing_location"


def test_redirect_invalid_location_scheme(monkeypatch):
    monkeypatch.setattr("app.services.seo.socket.getaddrinfo", lambda *a: [(None, None, None, None, ("93.184.216.34", 0))])

    session = Mock()
    session.get.return_value = Mock(status_code=302, headers={"Location": "file:///tmp/private"})
    analyzer = SEOAnalyzer(session=session, timeout_seconds=5)
    status, classification, _, _ = analyzer._verify_destination(session, "https://www.python.org/a", use_head=False)

    assert status == 302
    assert classification == "invalid_redirect"


def test_redirect_private_ip_attempt(monkeypatch):
    def fake_getaddrinfo(host, *args):
        address = "127.0.0.1" if host == "127.0.0.1" else "93.184.216.34"
        return [(None, None, None, None, (address, 0))]

    monkeypatch.setattr("app.services.seo.socket.getaddrinfo", fake_getaddrinfo)

    session = Mock()
    session.get.return_value = Mock(status_code=302, headers={"Location": "http://127.0.0.1/admin"})
    analyzer = SEOAnalyzer(session=session, timeout_seconds=5)
    status, classification, _, _ = analyzer._verify_destination(session, "https://www.python.org/a", use_head=False)

    assert status == 302
    assert classification == "private_redirect"


def test_redirect_dns_failure(monkeypatch):
    def fake_getaddrinfo(host, *args):
        raise socket.gaierror("not found")

    monkeypatch.setattr("app.services.seo.socket.getaddrinfo", fake_getaddrinfo)

    session = Mock()
    analyzer = SEOAnalyzer(session=session, timeout_seconds=5)
    status, classification, _, _ = analyzer._verify_destination(session, "https://missing.example/a", use_head=False)

    assert status is None
    assert classification == "dns_failure"


def test_redirect_maximum_hop_limit(monkeypatch):
    monkeypatch.setattr("app.services.seo.socket.getaddrinfo", lambda *a: [(None, None, None, None, ("93.184.216.34", 0))])

    call_count = [0]
    session = Mock()
    def redirect_response(url, **kwargs):
        call_count[0] += 1
        return Mock(status_code=302, headers={"Location": f"/{call_count[0]}"})

    session.get.side_effect = redirect_response
    analyzer = SEOAnalyzer(session=session, timeout_seconds=5)
    status, classification, _, _ = analyzer._verify_destination(session, "https://www.python.org/start", use_head=False)

    assert status == 302
    assert classification == "redirect_hop_limit"
    assert call_count[0] == 6


def test_head_redirect_is_followed_then_final_head_verified(monkeypatch):
    monkeypatch.setattr("app.services.seo.socket.getaddrinfo", lambda *a: [(None, None, None, None, ("93.184.216.34", 0))])

    head_calls = []
    get_calls = []

    def fake_head(self, url, **kwargs):
        head_calls.append(url)
        if url.endswith("/about"):
            return Mock(status_code=301, headers={"Location": "/about/"})
        return Mock(status_code=200, headers={})

    def fake_get(self, url, **kwargs):
        get_calls.append(url)
        return Mock(status_code=200, headers={})

    monkeypatch.setattr(requests.Session, "head", fake_head)
    monkeypatch.setattr(requests.Session, "get", fake_get)

    session = requests.Session()
    analyzer = SEOAnalyzer(session=session, timeout_seconds=5)
    status, classification, _, _ = analyzer._verify_destination(session, "https://www.python.org/about", use_head=True)

    assert status == 200
    assert classification == "final_status"
    assert head_calls == ["https://www.python.org/about", "https://www.python.org/about/"]
    assert get_calls == []


def test_normal_page_exactly_one_h1():
    page = Page("https://example.com/a", 200, "<h1>Example</h1><h2>Section</h2><h3>Detail</h3>", {})
    result = SEOAnalyzer()._headings([page])
    assert result.score == 1.0
    assert result.findings == []


def test_normal_page_multiple_h1_without_carousel():
    page = Page("https://example.com/a", 200, "<h1>One</h1><h1>Two</h1><h2>Section</h2>", {})
    result = SEOAnalyzer()._headings([page])
    finding = result.findings[0]
    assert "Multiple H1 headings" in finding["issues"]
    assert finding.get("carousel_detected") is None


def test_multiple_h1_in_recognized_carousel():
    page = Page("https://example.com/a", 200, '''<div class="flex-slideshow"><ul class="slides"><li><h1>One</h1><h2>Section A</h2></li><li><h1>Two</h1><h3>Detail B</h3></li></ul></div>''', {})
    result = SEOAnalyzer()._headings([page])
    finding = result.findings[0]
    assert "Multiple H1 headings" in finding["issues"]
    assert finding["carousel_detected"] is True
    assert finding["carousel_h1_count"] == 2
    assert "currently visible" in finding["limitation"]


def test_carousel_h1_h2_h3_are_detected_in_document_order():
    page = Page("https://example.com/a", 200, '''<div class="carousel"><div class="slides"><li><h1>One</h1><h2>Section</h2><h3>Detail</h3></li></div></div>''', {})
    result = SEOAnalyzer()._headings([page])
    assert result.assessment_status == "assessed"


def test_explicitly_hidden_heading_inside_carousel_is_excluded():
    page = Page("https://example.com/a", 200, '''<div class="flex-slideshow"><ul class="slides"><li><h1 style="display:none">Hidden</h1></li><li><h1>Visible</h1></li></ul></div>''', {})
    result = SEOAnalyzer()._headings([page])
    assert result.score == 1.0


def test_carousel_fallback_recommendation_is_conservative():
    page = Page("https://example.com/a", 200, '''<div class="carousel"><ul class="slides"><li><h1>One</h1></li><li><h1>Two</h1></li></ul></div>''', {})
    metric = SEOAnalyzer()._headings([page])
    recs = GeminiRecommendations("/tmp/nonexistent-key").fallback([metric])
    assert recs
    assert "do not remove" in recs[0].action.lower()
