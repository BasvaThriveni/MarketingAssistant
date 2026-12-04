# AI Marketing Intelligence Assistant

A FastAPI application that crawls a website, evaluates five SEO metrics, calculates a transparent overall SEO score, and generates prioritized recommendations using Gemini or deterministic fallback recommendations.

## Live Application

**Try the application:** https://marketingassistant.onrender.com

The application is deployed on Render and is publicly accessible.

**API Documentation (Swagger UI):** https://marketingassistant.onrender.com/docs

## Features

- URL validation and same-origin website crawling with Server-Side Request Forgery (SSRF) protections.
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
| `app/services/crawler.py` | URL validation and website crawling |
| `app/services/seo.py` | SEO analysis, metric scores, and overall score |
| `app/services/gemini.py` | Gemini recommendations and fallback handling |
| `app/models/schemas.py` | Request and response data models |
| `app/static/` | Frontend HTML, CSS, and JavaScript |
| `tests/` | Automated tests |

The crawler collects website information. The SEO analyzer calculates metric results and the overall score. Gemini receives the findings and generates recommendations; it does not calculate or change metric values or scores.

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

## Gemini API Configuration

Keep your Gemini API key in the root-level file:

`MarketingAssistantGeminiKey`

The key is read locally and must never be committed to Git or exposed in application responses.

The application uses `gemini-3.5-flash-lite` with a 12-second request timeout. If Gemini is unavailable or returns an invalid response, deterministic fallback recommendations are used.

The application can still generate recommendations through its fallback mechanism when Gemini is unavailable.

## Run the Application

```bash
cd ~/MarketingAssistant
source .venv/bin/activate
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Open the application:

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

## Run Automated Tests

```bash
cd ~/MarketingAssistant
source .venv/bin/activate
python -m pytest -q
```

The test suite currently contains 64 passing tests.

## Scoring and Measurement

| Metric | Measurement and Passing Criteria |
|---|---|
| Title and Meta Description | Title must be 30–60 characters and meta description 70–160 characters. Both must meet their respective ranges. |
| Broken Internal Links | Checks internal destinations and records their HTTP status and source pages. Confirmed missing pages (404/410) and server errors (5xx) are treated as broken. |
| Heading Structure | Checks for exactly one H1 and no detected heading-level skips. |
| Image Alt Text | Reviews informative images for missing or short alternative text. A 10-character heuristic is used; decorative images are handled separately. |
| HTTPS Security | Checks page security, insecure embedded resources, and HTTP navigation links. |

### Metric Weights

| Metric | Weight |
|---|---:|
| Title and Meta Description | 25% |
| Broken Internal Links | 25% |
| Heading Structure | 20% |
| Image Alt Text | 15% |
| HTTPS Security | 15% |

The overall score is a weighted average of assessable metric scores. Unassessable metrics are excluded.

Broken-link scoring accounts for verification coverage. Unchecked destinations are not treated as healthy. Restricted, rate-limited, timed-out, and uncertain destinations are reported separately rather than automatically classified as broken or healthy.

## Limitations

- The crawler analyzes retrieved static HTML; it does not execute JavaScript.
- External CSS and browser-managed visibility cannot always be determined.
- Short alt text is a review signal, not proof of incorrect meaning.
- Redirects are followed for up to five hops, with target URL and address validation.
- Some destinations may remain unchecked when the verification deadline is reached.
- SEO scores are based on the implemented checks and are not a guarantee of search-engine rankings.

## Project Documentation

- [Audit Results](RESULTS.md) – Results from the selected websites and the reasons for choosing them.
- [Technical Decisions](DECISIONS.md) – Assumptions, ambiguities, and decisions made during development.
- [AI Usage](AI_USAGE.md) – AI tools used, mistakes identified, independent work, and possible improvements.
