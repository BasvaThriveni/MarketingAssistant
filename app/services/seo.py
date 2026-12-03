from __future__ import annotations

import logging
import ipaddress
import socket
from urllib.parse import urldefrag, urljoin, urlparse
import time
import threading
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError, wait, FIRST_COMPLETED

import requests
from bs4 import BeautifulSoup

from app.models.schemas import MetricResult
from app.services.crawler import Page

logger = logging.getLogger(__name__)


class SEOAnalyzer:
    WEIGHTS = {
        "Title and Meta Description": 0.25,
        "Broken Internal Links": 0.25,
        "Heading Structure": 0.20,
        "Image Alt Text": 0.15,
        "HTTPS Security": 0.15,
    }

    def __init__(self, session: requests.Session | None = None, timeout_seconds: float = 8.0):
        self.session = session or requests.Session()
        self.timeout_seconds = timeout_seconds

    def analyze(self, pages: list[Page], start_url: str) -> tuple[list[MetricResult], float, str]:
        results = [
            self._title_meta(pages),
            self._broken_links(pages),
            self._headings(pages),
            self._image_alt(pages),
            self._https(pages, start_url),
        ]
        assessable = [result for result in results if result.assessment_status != "not_assessable"]
        if assessable:
            weight_total = sum(result.weight for result in assessable)
            overall = round(100 * sum(result.score * result.weight for result in assessable) / weight_total, 1)
        else:
            overall = 0.0
        explanation = (
            "The overall score is 100 × the sum of assessable metric scores × weights, divided by the total weight of assessable metrics. "
            "Weights: title/meta 25%, broken links 25%, headings 20%, image alt text 15%, HTTPS 15%. "
            "Not-assessable metrics are excluded instead of being awarded an invented 100%; incomplete broken-link coverage is included in the broken-link score."
        )
        return results, overall, explanation

    def analyze_with_details(self, pages: list[Page], start_url: str, broken_link_deadline_seconds: float = 8.0):
        broken_metric, broken_details = self._broken_links(pages, broken_link_deadline_seconds, True)
        results = [
            self._title_meta(pages),
            broken_metric,
            self._headings(pages),
            self._image_alt(pages),
            self._https(pages, start_url),
        ]
        assessable = [result for result in results if result.assessment_status != "not_assessable"]
        if assessable:
            weight_total = sum(result.weight for result in assessable)
            overall = round(100 * sum(result.score * result.weight for result in assessable) / weight_total, 1)
        else:
            overall = 0.0
        explanation = (
            "The overall score is 100 × the sum of assessable metric scores × weights, divided by the total weight of assessable metrics. "
            "Weights: title/meta 25%, broken links 25%, headings 20%, image alt text 15%, HTTPS 15%. "
            "Not-assessable metrics are excluded instead of being awarded an invented 100%; incomplete broken-link coverage is included in the broken-link score."
        )
        return results, overall, explanation, broken_details

    def _title_meta(self, pages: list[Page]) -> MetricResult:
        findings = []
        passed = 0
        for page in pages:
            soup = BeautifulSoup(page.html, "html.parser")
            title_tag = soup.find("title")
            title = title_tag.get_text(" ", strip=True) if title_tag else ""
            meta = soup.find("meta", attrs={"name": lambda v: v and v.lower() == "description"})
            description = meta.get("content", "").strip() if meta else ""
            title_ok = 30 <= len(title) <= 60
            desc_ok = 70 <= len(description) <= 160
            if title_ok and desc_ok:
                passed += 1

            findings.append({
                "page": page.url,
                "title": title,
                "title_present": bool(title),
                "title_length": len(title),
                "title_status": "pass" if title_ok else "fail",
                "title_issue": self._text_issue(len(title), 30, 60, "Title"),
                "meta_description": description,
                "meta_present": bool(description),
                "meta_length": len(description),
                "meta_status": "pass" if desc_ok else "fail",
                "meta_issue": self._text_issue(len(description), 70, 160, "Meta description"),
                "static_html_limited": True,
                "limitation": "This is a static-HTML crawler limitation: JavaScript-generated values are not executed or measured. No dynamic content is assumed.",
            })
        rate = passed / len(pages) if pages else 0.0
        score = round(rate, 4)
        return MetricResult(
            name="Title and Meta Description", score=score, weight=self.WEIGHTS["Title and Meta Description"],
            pass_status="pass" if score == 1 else ("partial" if score > 0 else "fail"),
            summary=f"{passed}/{len(pages)} pages have titles and meta descriptions within recommended lengths.",
            why_it_matters="Titles and descriptions influence search snippets, relevance, and click-through rates.",
            measurement="Python checks title and meta[name=description] text on every crawled page and counts characters.",
            good_result="Title 30–60 characters and meta description 70–160 characters.",
            bad_result="Missing content or lengths outside the recommended ranges.", findings=findings,
        )

    @staticmethod
    def _text_issue(length: int, minimum: int, maximum: int, label: str) -> str:
        if length == 0:
            return f"Missing {label.lower()}"
        if length < minimum:
            return f"Too short (minimum {minimum})"
        if length > maximum:
            return f"Too long (maximum {maximum})"
        return "Good"


    @staticmethod
    def _validate_redirect_target(destination: str) -> tuple[bool, str]:
        parsed = urlparse(destination)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False, "invalid_redirect"
        try:
            addresses = {item[4][0] for item in socket.getaddrinfo(parsed.hostname, None)}
        except (socket.gaierror, ValueError):
            return False, "dns_failure"
        if not addresses:
            return False, "dns_failure"
        try:
            for address in addresses:
                ip = ipaddress.ip_address(address)
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_unspecified:
                    return False, "private_redirect"
        except ValueError:
            return False, "invalid_redirect"
        return True, "reachable"

    def _verify_destination(self, session, destination: str, use_head: bool):
        head_ms = 0.0
        get_ms = 0.0
        current = urldefrag(destination)[0]
        visited = set()

        for hop in range(6):
            valid, reason = self._validate_redirect_target(current)
            if not valid:
                return None, reason, head_ms, get_ms
            if current in visited:
                return status, "redirect_loop", head_ms, get_ms
            visited.add(current)

            try:
                request_start = time.perf_counter()
                if use_head:
                    response = session.head(current, timeout=self.timeout_seconds, allow_redirects=False)
                    head_ms += (time.perf_counter() - request_start) * 1000
                    status = response.status_code
                    if status in (405, 501):
                        use_head = False
                        get_start = time.perf_counter()
                        response = session.get(current, timeout=self.timeout_seconds, allow_redirects=False)
                        get_ms += (time.perf_counter() - get_start) * 1000
                        status = response.status_code
                else:
                    response = session.get(current, timeout=self.timeout_seconds, allow_redirects=False)
                    get_ms += (time.perf_counter() - request_start) * 1000
                    status = response.status_code

                if not isinstance(status, int):
                    return None, "request_failed", head_ms, get_ms
                if status not in (301, 302, 303, 307, 308):
                    return status, "final_status", head_ms, get_ms

                location = response.headers.get("Location") if isinstance(getattr(response, "headers", None), Mapping) else None
                if not location and use_head:
                    use_head = False
                    get_start = time.perf_counter()
                    try:
                        response = session.get(current, timeout=self.timeout_seconds, allow_redirects=False)
                        get_ms += (time.perf_counter() - get_start) * 1000
                        status = response.status_code
                        if not isinstance(status, int):
                            return None, "request_failed", head_ms, get_ms
                        if status not in (301, 302, 303, 307, 308):
                            return status, "final_status", head_ms, get_ms
                        location = response.headers.get("Location") if isinstance(getattr(response, "headers", None), Mapping) else None
                    except requests.RequestException:
                        get_ms += (time.perf_counter() - get_start) * 1000
                        return None, "request_failed", head_ms, get_ms
                if not location:
                    return status, "missing_location", head_ms, get_ms
                if hop >= 5:
                    return status, "redirect_hop_limit", head_ms, get_ms

                next_url = urldefrag(urljoin(current, location))[0]
                valid, reason = self._validate_redirect_target(next_url)
                if not valid:
                    return status, reason, head_ms, get_ms
                current = next_url
            except requests.RequestException:
                if use_head:
                    use_head = False
                    get_start = time.perf_counter()
                    try:
                        response = session.get(current, timeout=self.timeout_seconds, allow_redirects=False)
                        get_ms += (time.perf_counter() - get_start) * 1000
                        status = response.status_code
                        if isinstance(status, int) and status not in (301, 302, 303, 307, 308):
                            return status, "final_status", head_ms, get_ms
                        if isinstance(status, int):
                            location = response.headers.get("Location") if isinstance(getattr(response, "headers", None), Mapping) else None
                            if not location:
                                return status, "missing_location", head_ms, get_ms
                            if hop >= 5:
                                return status, "redirect_hop_limit", head_ms, get_ms
                            next_url = urldefrag(urljoin(current, location))[0]
                            valid, reason = self._validate_redirect_target(next_url)
                            if not valid:
                                return status, reason, head_ms, get_ms
                            current = next_url
                            continue
                    except requests.RequestException:
                        get_ms += (time.perf_counter() - get_start) * 1000
                return None, "request_failed", head_ms, get_ms

        return status, "redirect_hop_limit", head_ms, get_ms

    def _broken_links(self, pages: list[Page], deadline_seconds: float = 12.0, return_details: bool = False):
        # Compatibility note: this method now returns (metric, timings) so the API can
        # report exact checked/unchecked counts and stage duration.
        findings = []
        checked: dict[str, int | None] = {}
        checked_classifications: dict[str, str] = {}
        deadline_reached: set[str] = set()
        source_map: dict[str, set[str]] = {}
        timings = {"head_checks_ms": 0.0, "get_fallback_ms": 0.0, "broken_link_verification_ms": 0.0}
        worker_sessions = threading.local()

        stage_start = time.perf_counter()
        deadline_at = stage_start + max(0.001, deadline_seconds)

        for page in pages:
            for destination in set(page.internal_links):
                sources = getattr(page, "internal_link_sources", {}).get(destination, {page.url})
                source_map.setdefault(destination, set()).update(sources)

        destinations = sorted(source_map)

        def check_destination(destination: str):
            if time.perf_counter() >= deadline_at:
                return destination, None, "not_checked_deadline", 0.0, 0.0

            if isinstance(self.session, requests.Session):
                session = getattr(worker_sessions, "session", None)
                if session is None:
                    session = requests.Session()
                    session.headers.update({"User-Agent": "AI-Marketing-Intelligence-Assistant/1.0"})
                    worker_sessions.session = session
                use_head = True
            else:
                session = self.session
                use_head = False

            status, classification, head_ms, get_ms = self._verify_destination(session, destination, use_head)
            return destination, status, classification, head_ms, get_ms

        futures = set()
        executor = ThreadPoolExecutor(max_workers=min(8, max(1, len(destinations))))
        try:
            for destination in destinations:
                if time.perf_counter() >= deadline_at:
                    deadline_reached.update(dest for dest in destinations if dest not in checked)
                    break
                futures.add(executor.submit(check_destination, destination))

            while futures:
                remaining = deadline_at - time.perf_counter()
                if remaining <= 0:
                    deadline_reached.update(dest for dest in destinations if dest not in checked)
                    break
                done, pending = wait(futures, timeout=remaining, return_when=FIRST_COMPLETED)
                if not done:
                    deadline_reached.update(dest for dest in destinations if dest not in checked)
                    break
                for future in done:
                    try:
                        destination, status, classification, head_ms, get_ms = future.result()
                        timings["head_checks_ms"] += head_ms
                        timings["get_fallback_ms"] += get_ms
                        if classification == "not_checked_deadline":
                            deadline_reached.add(destination)
                        else:
                            checked[destination] = status
                            checked_classifications[destination] = classification
                    except Exception:
                        deadline_reached.update(dest for dest in destinations if dest not in checked)
                futures = pending

        finally:
            executor.shutdown(wait=False, cancel_futures=True)

        for destination in destinations:
            if destination not in checked:
                deadline_reached.add(destination)

        timings["broken_link_verification_ms"] = (time.perf_counter() - stage_start) * 1000
        if timings["broken_link_verification_ms"] > deadline_seconds * 1000:
            timings["broken_link_verification_ms"] = deadline_seconds * 1000

        checked_count = len(checked)
        unchecked_count = len(deadline_reached)

        confirmed_broken = set()
        restricted = set()
        rate_limited = set()
        unavailable = set()

        for destination, status in checked.items():
            sources = sorted(source_map.get(destination, set()))
            extra_classification = checked_classifications.get(destination)
            if status is not None and 200 <= status <= 299:
                continue
            redirect_uncertainties = {"missing_location", "redirect_loop", "redirect_hop_limit", "invalid_redirect", "private_redirect", "dns_failure", "request_failed"}
            if extra_classification in redirect_uncertainties:
                classification = extra_classification
                unavailable.add(destination)
                explanation = {
                    "missing_location": "A redirect response did not provide a valid Location header.",
                    "redirect_loop": "The redirect chain repeated a destination.",
                    "redirect_hop_limit": "The redirect chain exceeded the five-hop limit.",
                    "invalid_redirect": "The redirect target is invalid or uses a non-HTTP(S) scheme.",
                    "private_redirect": "A private, loopback, link-local, reserved or unspecified target was rejected for SSRF safety.",
                    "dns_failure": "DNS resolution failed for the destination or redirect target.",
                    "request_failed": "The destination could not be reached or timed out; it is not confirmed broken.",
                }[classification]
                findings.append({"destination_url": destination, "source_pages": sources,
                                 "source_page_count": len(sources), "status_code": status,
                                 "classification": classification, "explanation": explanation})
                continue
            if status in (404, 410):
                classification = "missing"; confirmed_broken.add(destination)
                explanation = "404/410 response confirms that the destination is missing or intentionally removed."
            elif status is not None and 500 <= status <= 599:
                classification = "server_error"; confirmed_broken.add(destination)
                explanation = f"HTTP {status} indicates a server-side failure and may require repair or retry."
            elif status == 429:
                classification = "rate_limited"; rate_limited.add(destination)
                explanation = "HTTP 429 means access was rate-limited; this is not confirmed as a broken page."
            elif status == 403:
                classification = "restricted_access"; restricted.add(destination)
                explanation = "HTTP 403 may indicate restricted access or bot blocking; this is not confirmed as a missing page."
            elif status is not None and 300 <= status <= 399:
                classification = "uncertain_redirect"; unavailable.add(destination)
                explanation = "A redirect remained unresolved and its final destination status was not verified."
            elif status is not None and 400 <= status <= 499:
                classification = "uncertain_client_error"; unavailable.add(destination)
                explanation = f"HTTP {status} is not automatically treated as confirmed broken; the response requires review."
            else:
                classification = extra_classification or "request_failed"; unavailable.add(destination)
                explanation = {
                    "dns_failure": "DNS resolution failed for the destination or redirect target.",
                    "private_redirect": "A private, loopback, link-local, reserved or unspecified target was rejected for SSRF safety.",
                    "invalid_redirect": "The redirect target is invalid or uses a non-HTTP(S) scheme.",
                    "missing_location": "A redirect response did not provide a valid Location header.",
                    "redirect_loop": "The redirect chain repeated a destination.",
                    "redirect_hop_limit": "The redirect chain exceeded the five-hop limit.",
                    "request_failed": "The destination could not be reached or timed out; it is not confirmed broken.",
                }.get(classification, "The destination remains uncertain and was not confirmed broken.")

            findings.append({"destination_url": destination, "source_pages": sources,
                             "source_page_count": len(sources), "status_code": status,
                             "classification": classification, "explanation": explanation})

        for destination in sorted(deadline_reached):
            sources = sorted(source_map.get(destination, set()))
            findings.append({"destination_url": destination, "source_pages": sources,
                             "source_page_count": len(sources), "status_code": None,
                             "classification": "not_checked_deadline",
                             "explanation": "Not checked because the broken-link verification deadline expired; status is unknown."})

        total = len(destinations)
        confirmed_count = len(confirmed_broken)
        assessable_statuses = sum(
            1 for status in checked.values()
            if status is not None and (
                200 <= status <= 299
                or status in (404, 410)
                or 500 <= status <= 599
            )
        )

        if total == 0:
            score = 0.0
            assessment_status = "not_assessable"
            coverage = 0.0
        elif assessable_statuses == 0:
            score = 0.0
            assessment_status = "not_assessable"
            coverage = 0.0
        else:
            health = 1.0 - (confirmed_count / assessable_statuses)
            coverage = assessable_statuses / total
            score = round(max(0.0, health * coverage), 4)
            assessment_status = "assessed" if checked_count == total and len(unavailable) == 0 else "partial"

        summary = (f"{confirmed_count} confirmed broken of {checked_count} checked destinations; "
                   f"{unchecked_count} not checked due to deadline; "
                   f"{len(rate_limited)} rate-limited, {len(restricted)} access-restricted, "
                   f"and {len(unavailable)} uncertain responses. "
                   f"Verification coverage: {assessable_statuses}/{total} destinations ({round(coverage * 100, 1)}%).")

        metric = MetricResult(
            name="Broken Internal Links", score=score, weight=self.WEIGHTS["Broken Internal Links"],
            pass_status="not_assessable" if assessment_status == "not_assessable" else (
                "pass" if assessment_status == "assessed" and confirmed_count == 0
                else "partial" if confirmed_count == 0 else "fail"
            ),
            assessment_status=assessment_status,
            assessed_items=assessable_statuses,
            coverage=coverage,
            summary=summary,
            why_it_matters="Broken links waste crawl equity, hurt usability, and can reduce conversions and organic visibility.",
            measurement="Coverage-adjusted score: health × verified coverage. Health is 1 minus confirmed broken destinations divided by assessable checked destinations. Coverage is assessable checked destinations divided by all discovered destinations. 404/410 and 5xx count as broken; 403 and 429 and deadline-expired destinations do not count as healthy verification.",
            good_result="All destinations checked, no confirmed broken or uncertain destinations, and 100% coverage.",
            bad_result="Low verification coverage, confirmed 404/410 or 5xx destinations, or many restricted/rate-limited/uncertain destinations.", findings=findings,
        )

        details = timings | {
            "total_unique_destinations": float(total),
            "checked_destinations": float(checked_count),
            "confirmed_broken_destinations": float(confirmed_count),
            "uncertain_destinations": float(len(unavailable)),
            "not_checked_deadline_destinations": float(unchecked_count),
        }
        return (metric, details) if return_details else metric

    def _headings(self, pages: list[Page]) -> MetricResult:
        findings = []
        good = 0

        for page in pages:
            soup = BeautifulSoup(page.html, "html.parser")
            headings = []
            carousel_h1_count = 0
            carousel_detected = False

            carousel_containers = []
            for container in soup.find_all(class_=lambda value: value and any(
                token in " ".join(value).lower()
                for token in ("flex-slideshow", "slideshow", "carousel", "slider")
            )):
                carousel_containers.append(container)
            for container in soup.select('.slides'):
                if container not in carousel_containers:
                    carousel_containers.append(container)

            for tag in soup.find_all(["h1", "h2", "h3"]):
                hidden = False
                for element in [tag, *tag.parents]:
                    if getattr(element, "name", None) is None:
                        continue
                    style = (element.get("style") or "").lower().replace(" ", "")
                    aria_hidden = (element.get("aria-hidden") or "").lower()
                    if element.has_attr("hidden") or aria_hidden in {"true", "1"} or "display:none" in style or "visibility:hidden" in style:
                        hidden = True
                        break
                if hidden:
                    continue

                in_carousel = any(
                    container is not None and (tag is container or container in tag.parents)
                    for container in carousel_containers
                )
                in_slide_container = bool(tag.find_parent("li") and in_carousel)
                if tag.name == "h1" and in_slide_container:
                    carousel_detected = True
                    carousel_h1_count += 1

                headings.append((int(tag.name[1]), tag.get_text(" ", strip=True)))

            h1_count = sum(level == 1 for level, _ in headings)
            issues = []
            if h1_count == 0:
                issues.append("Missing H1")
            elif h1_count > 1:
                issues.append("Multiple H1 headings")

            for previous, current in zip(headings, headings[1:]):
                if current[0] > previous[0] + 1:
                    issues.append("Skipped heading level before H" + str(current[0]))
                    break

            if not issues:
                good += 1
            else:
                finding = {
                    "page": page.url,
                    "h1_count": h1_count,
                    "heading_count": len(headings),
                    "issues": issues,
                    "static_html_limited": True,
                    "limitation": "Static HTML heading analysis cannot establish browser or JavaScript-managed visibility.",
                    "headings": [{"level": level, "text": text} for level, text in headings],
                }
                if carousel_detected:
                    finding["carousel_detected"] = True
                    finding["carousel_h1_count"] = carousel_h1_count
                    finding["limitation"] = (
                        "Static HTML contains multiple H1 elements inside a detected carousel. "
                        "The static crawler cannot establish which slides are currently visible in the browser."
                    )
                findings.append(finding)

        if not pages:
            score = 0.0
            assessment_status = "not_assessable"
        else:
            score = round(good / len(pages), 4)
            assessment_status = "assessed"

        return MetricResult(
            name="Heading Structure",
            assessment_status=assessment_status,
            assessed_items=len(pages),
            score=score,
            weight=self.WEIGHTS["Heading Structure"],
            pass_status="not_assessable" if assessment_status == "not_assessable" else ("pass" if score == 1 else ("partial" if score > 0 else "fail")),
            summary="No crawled pages were available to assess heading structure." if assessment_status == "not_assessable" else f"{good}/{len(pages)} pages have one H1 and no detected heading-level skips.",
            why_it_matters="Logical headings improve scanability, accessibility, and help search engines understand page topics.",
            measurement="Python counts visible by static-markup H1, H2 and H3 elements and checks one-H1 presence and H1-to-H3 hierarchy. Hidden HTML and hidden ancestors are excluded where determinable.",
            good_result="Exactly one visible-by-static-markup H1 and a logical, sequential heading hierarchy.",
            bad_result="Missing or multiple H1 elements, or heading levels that skip unexpectedly.",
            findings=findings,
        )

    def _image_alt(self, pages: list[Page]) -> MetricResult:
        findings = []
        descriptive = 0
        assessed = 0
        decorative = 0
        missing_count = 0
        short_count = 0
        placeholder_count = 0
        unique_assets: set[str] = set()

        for page in pages:
            soup = BeautifulSoup(page.html, "html.parser")
            affected = []
            for image in soup.find_all("img"):
                src = urljoin(page.url, image.get("src", "") or "")
                has_alt = image.has_attr("alt")
                alt = (image.get("alt") or "").strip()

                explicitly_decorative = has_alt and alt == ""
                presentation_marked = (
                    (image.get("role") or "").lower() == "presentation"
                    or (image.get("aria-hidden") or "").lower() in {"true", "1"}
                )

                if explicitly_decorative or presentation_marked:
                    decorative += 1
                    continue

                if not has_alt:
                    missing_count += 1
                    assessed += 1
                    unique_assets.add(src)
                    evidence = " ".join([
                        src.lower(),
                        str(image.get("class") or "").lower(),
                        str(image.get("id") or "").lower(),
                        str(image.get("data-src") or "").lower(),
                        str(image.get("loading") or "").lower(),
                    ])
                    placeholder = any(token in evidence for token in (
                        "placeholder", "skeleton", "loading", "lazy-load", "lazyload", "spinner",
                    ))
                    if placeholder:
                        placeholder_count += 1
                        category = "placeholder_missing_alt"
                        issue = "Placeholder/loading image is missing an alt attribute"
                    else:
                        category = "missing_alt"
                        issue = "Missing alt attribute"
                    affected.append({"image_url": src, "category": category, "issue": issue})
                elif len(alt) < 10:
                    short_count += 1
                    assessed += 1
                    unique_assets.add(src)
                    affected.append({
                        "image_url": src,
                        "category": "short_alt_review",
                        "issue": "Short alt text needs review; it is not automatically incorrect",
                        "alt_length": len(alt),
                    })
                else:
                    descriptive += 1
                    assessed += 1
                    unique_assets.add(src)

            if affected:
                findings.append({
                    "page": page.url,
                    "static_html_limited": True,
                    "limitation": "Static HTML crawler limitation: JavaScript-generated images or alt attributes are not executed or measured. No dynamic image content is assumed.",
                    "affected_images": affected,
                })

        failures = missing_count + short_count
        if assessed == 0:
            score = 0.0
            assessment_status = "not_assessable"
        else:
            score = round(descriptive / assessed, 4)
            assessment_status = "assessed"
        pct = round(score * 100, 1)

        return MetricResult(
            name="Image Alt Text", score=score, weight=self.WEIGHTS["Image Alt Text"],
            pass_status="not_assessable" if assessed == 0 else ("pass" if score >= 0.9 else ("partial" if score >= 0.5 else "fail")),
            assessment_status=assessment_status,
            assessed_items=assessed,
            coverage=(1.0 if assessed > 0 else 0.0),
            unique_assets_assessed=len(unique_assets),
            decorative_items=decorative,
            placeholder_items=placeholder_count,
            review_items=missing_count + short_count,
            summary=(
                f"{descriptive}/{assessed} assessed informative image occurrences have descriptive alt text ({pct}%); "
                f"{decorative} images are explicitly decorative or presentation-marked; "
                f"{failures} occurrences need review; {len(unique_assets)} unique image assets are represented."
            ),
            why_it_matters="Meaningful alt text supports screen-reader users and provides context to image search; decorative images should be hidden from redundant announcements.",
            measurement="An explicit alt='' or role=presentation/aria-hidden=true marks a decorative image and is excluded from informative-image failures. Missing alt and short alt text are findings needing review, not proof that visual meaning is incorrect. Descriptive alt text is a heuristic with at least 10 characters; static HTML cannot verify semantic accuracy.",
            good_result="At least 90% of assessed informative images have meaningful alt text, plus accurate decorative markup.",
            bad_result="Informative images without alt attributes or with short alt text needing review.",
            findings=findings,
        )

    def _https(self, pages: list[Page], start_url: str) -> MetricResult:
        findings = []
        navigation_http = set()
        insecure_resources = set()
        http_pages = set()
        root = urlparse(start_url)

        for page in pages:
            soup = BeautifulSoup(page.html, "html.parser")
            if urlparse(page.url).scheme.lower() != "https":
                http_pages.add(page.url)

            for tag, attribute in (("a", "href"), ("img", "src"), ("script", "src"), ("link", "href"), ("iframe", "src"), ("source", "src"), ("video", "src"), ("audio", "src")):
                for element in soup.find_all(tag, attrs={attribute: True}):
                    target = urldefrag(urljoin(page.url, element.get(attribute) or ""))[0]
                    parsed = urlparse(target)
                    if parsed.scheme != "http":
                        continue
                    if tag == "a":
                        navigation_http.add((page.url, target))
                    else:
                        insecure_resources.add((page.url, target, tag))

        for page_url, target in sorted(navigation_http):
            findings.append({
                "category": "http_navigation_link",
                "page": page_url,
                "resource_url": target,
                "issue": "Internal HTTP navigation link; not active mixed content",
            })
        for page_url, target, tag in sorted(insecure_resources):
            findings.append({
                "category": "insecure_embedded_resource",
                "page": page_url,
                "resource_url": target,
                "element": tag,
                "issue": "HTTP active resource loaded by the page; mixed-content risk",
            })
        for page_url in sorted(http_pages):
            findings.append({"category": "http_page", "page": page_url, "issue": "Page loaded over HTTP"})

        navigation_count = len(navigation_http)
        resource_count = len(insecure_resources)
        page_count = len(http_pages)

        if urlparse(start_url).scheme.lower() != "https":
            score = 0.0
            assessment_status = "assessed"
        elif page_count == 0 and resource_count == 0:
            score = 1.0
            assessment_status = "assessed"
        else:
            penalty = resource_count + page_count
            score = round(max(0.0, 1 - penalty / max(1, len(pages))), 4)
            assessment_status = "assessed"

        return MetricResult(
            name="HTTPS Security", score=score, weight=self.WEIGHTS["HTTPS Security"],
            assessment_status=assessment_status,
            assessed_items=len(pages), coverage=1.0,
            pass_status="pass" if score == 1 else ("partial" if score > 0 else "fail"),
            summary=(f"HTTPS metric: {page_count} HTTP pages, {resource_count} insecure embedded resources, "
                     f"and {navigation_count} HTTP navigation links. HTTP navigation links are reported separately and are not active mixed content."),
            why_it_matters="HTTPS protects user data and browser sessions. Loading active HTTP resources on an HTTPS page creates mixed-content risk; navigation links have a less direct loading risk.",
            measurement="Python checks crawled page schemes, HTTP anchor destinations, and HTTP src/href attributes on scripts, stylesheets, images, iframes, and media. Static HTML is inspected; browser-rendered and network-upgrade behavior is not verified.",
            good_result="HTTPS pages with no HTTP embedded resources or HTTP pages.",
            bad_result="HTTP pages or active embedded resources; HTTP navigation links are informational but not active mixed content.", findings=findings,
        )
