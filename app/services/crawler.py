from __future__ import annotations

import ipaddress
import logging
import re
import socket
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urldefrag, urljoin, urlparse, parse_qsl, urlencode

import requests
from bs4 import BeautifulSoup

from app.models.schemas import CrawlInfo

logger = logging.getLogger(__name__)


class URLValidationError(ValueError):
    pass


class Page:
    def __init__(self, url: str, status: int, html: str, headers: dict[str, str]):
        self.url = url
        self.status = status
        self.html = html
        self.headers = headers
        self.internal_links: list[str] = []
        self.internal_link_sources: dict[str, set[str]] = {}
        self.source: str = ""
        self.normalized_url: str = ""


class Crawler:
    def __init__(self, max_pages: int = 20, timeout_seconds: float = 8.0, max_depth: int = 3):
        self.max_pages = max_pages
        self.timeout_seconds = timeout_seconds
        self.max_depth = max_depth
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": "AI-Marketing-Intelligence-Assistant/1.0"})

    @staticmethod
    def validate_url(value: str) -> str:
        parsed = urlparse(value.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise URLValidationError("URL must start with http:// or https:// and include a valid host.")
        if parsed.username or parsed.password:
            raise URLValidationError("URLs containing credentials are not allowed.")
        host = parsed.hostname
        if not host:
            raise URLValidationError("URL hostname is missing.")
        if host.lower() in {"localhost", "localhost.localdomain"}:
            raise URLValidationError("Localhost targets are not allowed.")
        try:
            addresses = {item[4][0] for item in socket.getaddrinfo(host, None)}
        except socket.gaierror:
            raise URLValidationError("The hostname could not be resolved.")
        for address in addresses:
            ip = ipaddress.ip_address(address)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_unspecified:
                raise URLValidationError("Private, loopback, or reserved-network targets are not allowed.")
        return value.strip()

    def crawl(self, start_url: str) -> tuple[list[Page], CrawlInfo]:
        start_url = self.validate_url(start_url)
        start_url = self.normalize_url(start_url)
        root = urlparse(start_url)
        root_origin = f"{root.scheme.lower()}://{root.netloc.lower()}"
        queue: deque[tuple[str, int]] = deque([(start_url, 0)])
        visited: set[str] = set()
        pages: list[Page] = []
        unique_destinations: set[str] = set()
        destination_sources: dict[str, set[str]] = {}
        failed_requests = 0
        skipped_external = 0

        while queue and len(pages) < self.max_pages:
            batch = []
            while queue and len(batch) < 4:
                candidate, depth = queue.popleft()
                normalized = self.normalize_url(candidate)
                if normalized in visited or depth > self.max_depth:
                    continue
                visited.add(normalized)
                batch.append((normalized, depth))

            if not batch:
                break

            with ThreadPoolExecutor(max_workers=min(4, len(batch))) as executor:
                futures = {executor.submit(self.fetch_page, url, root_origin): (url, depth) for url, depth in batch}
                for future in as_completed(futures):
                    requested_url, depth = futures[future]
                    try:
                        result = future.result()
                    except requests.RequestException as exc:
                        failed_requests += 1
                        logger.warning("Request failed for %s: %s", requested_url, exc.__class__.__name__)
                        continue
                    if result is None:
                        failed_requests += 1
                        continue

                    page, internal_links, external_count, fetch_status = result
                    skipped_external += external_count
                    if fetch_status in (404, 410) or fetch_status is None:
                        failed_requests += 1
                    if page is None:
                        continue
                    if len(pages) >= self.max_pages:
                        break
                    pages.append(page)
                    for absolute in internal_links:
                        unique_destinations.add(absolute)
                        destination_sources.setdefault(absolute, set()).add(page.url)
                        if absolute not in page.internal_links:
                            page.internal_links.append(absolute)
                        page.internal_link_sources.setdefault(absolute, set()).add(page.url)
                        if absolute not in visited and depth < self.max_depth:
                            queue.append((absolute, depth + 1))

        limitations = [
            "Crawler does not execute JavaScript; values rendered only in a browser may be absent from the HTML finding.",
            "Only same-origin HTTP/HTTPS HTML pages within the configured depth and page limit were crawled.",
        ]
        info = CrawlInfo(
            start_url=start_url,
            crawled_pages=len(pages),
            discovered_links=len(unique_destinations),
            failed_requests=failed_requests,
            skipped_external_links=skipped_external,
            max_pages=self.max_pages,
            max_depth=self.max_depth,
            unique_internal_destinations=len(unique_destinations),
            unique_crawled_urls=len({page.url for page in pages}),
            limitations=limitations,
        )
        return pages, info

    def fetch_page(self, url: str, root_origin: str):
        session = requests.Session()
        session.headers.update({"User-Agent": "AI-Marketing-Intelligence-Assistant/1.0"})
        response = session.get(url, timeout=self.timeout_seconds, allow_redirects=False)
        for _ in range(5):
            if response.status_code not in (301, 302, 303, 307, 308):
                break
            location = response.headers.get("Location")
            if not location:
                break
            redirect_url = self.normalize_url(urljoin(response.url, location))
            parsed_redirect = urlparse(redirect_url)
            if parsed_redirect.scheme not in ("http", "https"):
                return None, [], 1, response.status_code
            redirect_origin = f"{parsed_redirect.scheme.lower()}://{parsed_redirect.netloc.lower()}"
            if redirect_origin != root_origin:
                return None, [], 1, response.status_code
            try:
                resolved_redirect = {item[4][0] for item in socket.getaddrinfo(parsed_redirect.hostname, None)}
                for address in resolved_redirect:
                    ip = ipaddress.ip_address(address)
                    if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_unspecified:
                        return None, [], 1, response.status_code
            except (socket.gaierror, ValueError):
                return None, [], 1, response.status_code
            response = session.get(redirect_url, timeout=self.timeout_seconds, allow_redirects=False)
        else:
            return None, [], 1, response.status_code
        final_url = self.normalize_url(response.url)
        final_root = urlparse(final_url)
        try:
            addresses = {item[4][0] for item in socket.getaddrinfo(final_root.hostname, None)}
            for address in addresses:
                ip = ipaddress.ip_address(address)
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_unspecified:
                    return None, [], 1, response.status_code
        except (socket.gaierror, ValueError):
            return None, [], 1, response.status_code
        if f"{final_root.scheme.lower()}://{final_root.netloc.lower()}" != root_origin:
            return None, [], 1, response.status_code
        if not response.ok:
            return None, [], 0, response.status_code
        content_type = response.headers.get("Content-Type", "")
        if "text/html" in content_type.lower() or "application/xhtml+xml" in content_type.lower():
            pass
        else:
            return None, [], 0, response.status_code

        page = Page(final_url, response.status_code, response.text, dict(response.headers))
        soup = BeautifulSoup(response.text, "html.parser")
        internal_links = []
        external_count = 0
        for link in soup.find_all("a", href=True):
            absolute = urljoin(final_url, link["href"])
            absolute = self.normalize_url(absolute)
            parsed = urlparse(absolute)
            if parsed.scheme not in ("http", "https"):
                continue
            origin = f"{parsed.scheme.lower()}://{parsed.netloc.lower()}"
            if origin != root_origin:
                external_count += 1
                continue
            internal_links.append(absolute)
        return page, list(dict.fromkeys(internal_links)), external_count, response.status_code

    @staticmethod
    def normalize_url(value: str) -> str:
        value = urldefrag(value)[0].strip()
        parsed = urlparse(value)
        scheme = parsed.scheme.lower()
        host = (parsed.hostname or "").lower()
        if parsed.port:
            port = parsed.port
        else:
            port = None
        if (scheme == "http" and port == 80) or (scheme == "https" and port == 443):
            port = None
        netloc = host
        if parsed.username or parsed.password:
            return value
        if ":" in host:
            netloc = f"[{host}]"
        if port:
            netloc = f"{netloc}:{port}"
        tracking = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid", "_ga", "mc_cid", "mc_eid"}
        pairs = [(key, val) for key, val in parse_qsl(parsed.query, keep_blank_values=True) if key.lower() not in tracking]
        pairs.sort(key=lambda item: (item[0].lower(), item[1]))
        query = urlencode(pairs, doseq=True)
        path = parsed.path or "/"
        path = re.sub(r"/+", "/", path)
        if path != "/":
            path = path.rstrip("/") or "/"
        return f"{scheme}://{netloc}{path}" + (f"?{query}" if query else "")

    @staticmethod
    def get_url_source(url: str) -> str:
        """Determine the source of the URL based on its characteristics."""
        parsed = urlparse(url)
        if parsed.netloc.endswith(".edu"):
            return "educational"
        if parsed.netloc.endswith(".gov"):
            return "government"
        if parsed.netloc.endswith(".org"):
            return "nonprofit"
        return "commercial"
