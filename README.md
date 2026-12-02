# AI Marketing Intelligence Assistant

A FastAPI application that crawls a website, evaluates five SEO metrics, calculates a transparent overall score, and generates prioritized recommendations using Gemini or deterministic fallback recommendations.

## Features

- URL validation and same-origin website crawling with SSRF protections.
- Configurable page limits, crawl depth, timeouts, and request pacing.
- Five SEO metrics:
  1. Title and Meta Description
  2. Broken Internal Links
  3. Heading Structure
  4. Image Alt Text
  5. HTTPS Security
- Weighted SEO score calculated entirely in Python.
- Gemini-generated recommendations with deterministic fallback.
- Responsive web interface and structured REST API.
- Bounded concurrent crawling and broken-link verification.
- Automated tests using mocked HTTP responses.

## Architecture

| Component | Responsibility |
|---|---|
| `app/main.py` | FastAPI routes and web interface |
| `app/services/crawler.py` | URL validation, page crawling, and link verification |
| `app/services/seo.py` | SEO analysis, metric scores, and overall score |
| `app/services/gemini.py` | Gemini recommendations and fallback handling |
| `app/models/schemas.py` | Request and response data models |
| `app/static/` | Frontend HTML, CSS, and JavaScript |
| `tests/` | Automated tests |

## Requirements

- Python 3.10 or later
- Internet connection for live website crawling and Gemini requests

## Setup

Clone or download the project, then run:

```bash
cd ~/MarketingAssistant
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Gemini API configuration

Keep your Gemini API key in the root-level file:

`MarketingAssistantGeminiKey`

The key is read locally and must never be committed to Git or exposed in application responses.

The application uses `gemini-3.5-flash-lite` with a 12-second request timeout. If Gemini is unavailable or returns an invalid response, deterministic fallback recommendations are used.

## Run the application

```bash
cd ~/MarketingAssistant
source .venv/bin/activate
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open:

`http://127.0.0.1:8000`

Interactive API documentation:

`http://127.0.0.1:8000/docs`

## API

**Endpoint:** `POST /api/audit`

Example request:

```json
{
  "url": "https://example.com",
  "max_pages": 20,
  "timeout_seconds": 8,
  "max_depth": 3
}
```

The API returns structured crawl information, SEO metrics, the overall score, scoring explanation, recommendations, and AI status.

Invalid requests return appropriate HTTP error responses.

## Run automated tests

```bash
cd ~/MarketingAssistant
source .venv/bin/activate
python -m pytest -q
```

## Scoring and measurement

- Title: 30–60 characters.
- Meta description: 70–160 characters.
- Broken internal links: zero confirmed 4xx/5xx destinations is the passing condition.
- Heading structure: exactly one H1 and no detected heading-level skips.
- Image alt text: a 10-character descriptive-text heuristic; decorative images are handled separately.
- HTTPS: checks page security and insecure embedded resources.

Metric weights:

| Metric | Weight |
|---|---:|
| Title and Meta Description | 25% |
| Broken Internal Links | 25% |
| Heading Structure | 20% |
| Image Alt Text | 15% |
| HTTPS Security | 15% |

The overall score is a weighted average of assessable metric scores. Unassessable metrics are excluded. Broken-link scoring accounts for verification coverage so that unchecked destinations are not treated as healthy.

## Limitations

- The crawler analyzes retrieved static HTML; it does not execute JavaScript.
- External CSS and browser-managed visibility cannot always be determined.
- Short alt text is a review signal, not proof of incorrect meaning.
- Redirects are followed for up to five hops, with target URL and address validation.
- Rate-limited, restricted, timed-out, and uncertain destinations are not treated as verified healthy links.
- Gemini does not calculate or modify SEO metrics or scores.