# Project Decisions

## 1. Assumptions and Rationale

- The crawler audits HTML pages because the selected SEO metrics depend on page structure. PDFs and binary assets are excluded.
- The assignment does not specify metric weights. I chose Title/Meta 25%, Broken Links 25%, Headings 20%, Image Alt Text 15%, and HTTPS 15%. The two mandatory metrics receive the highest weights.
- Title length is considered good at 30–60 characters; meta description length at 70–160 characters.
- Heading structure passes when a page has exactly one H1 and no detected heading-level skips.
- Image alt text of at least 10 characters is treated as descriptive using a simple heuristic. At least 90% of assessed informative image occurrences should qualify. This does not prove semantic accuracy.
- Explicitly decorative images (`alt=""`, presentation role, or `aria-hidden`) are excluded from informative-image failures.
- The overall score is a weighted average of assessable metrics. Metrics without sufficient data are excluded rather than assigned an invented score.
- The crawler uses static HTML and does not execute JavaScript.

## 2. Additional Metrics: Business Relevance and Measurement

| Metric | Business relevance | Measurement and passing criteria |
|---|---|---|
| Heading Structure | Clear headings improve content organization, readability, and accessibility. | Percentage of assessed pages with exactly one H1 and no detected heading-level skips. Pass: 100% of assessed pages. |
| Image Alt Text | Alternative text helps screen-reader users understand informative images and improves accessibility. | Percentage of assessed informative image occurrences with alt text of at least 10 characters. Pass: at least 90%. |
| HTTPS Security | Secure connections protect visitors and build trust. | Checks page URLs, embedded resources, and navigation links. Pass: no detected HTTP pages, insecure embedded resources, or HTTP navigation links. |

## 3. Unclear Assignment Details and Resolutions

- **Metric weights:** The assignment does not specify weights. I selected and documented weights based on the importance of each metric.
- **Broken-link status codes:** The brief says all internal 4xx/5xx links should be broken. I treat confirmed 404/410 and 5xx responses as broken. Responses such as 403, 429, and other uncertain client errors are reported separately because access restrictions or rate limits do not necessarily mean a page is missing. This is a conservative implementation choice.
- **Incomplete verification:** The brief does not specify how to handle large websites or time limits. I use a configurable verification deadline and include coverage in the broken-link score so unchecked destinations are not treated as healthy.
- **Dynamic websites:** JavaScript rendering is not specified. I chose static HTML crawling to keep the implementation lightweight and report this limitation.
- **AI responsibility:** The brief asks for AI-generated recommendations but does not define its role in scoring. Python calculates all metric values and scores; Gemini only generates recommendations. A deterministic fallback is used when Gemini is unavailable.

## 4. Implementation and Safety Decisions

- URLs are normalized to avoid duplicate checks while preserving meaningful query parameters.
- Each unique internal destination is checked once, while its source-page references are retained.
- Link verification uses concurrent HEAD requests with GET fallback where needed. Redirects are followed manually for up to five hops, with target validation.
- Private and reserved network targets are blocked to reduce Server-Side Request Forgery (SSRF) risks. DNS rebinding remains a limitation because the resolved address is not pinned to the HTTP connection.
- Unchecked destinations remain explicitly classified rather than silently omitted.
- Carousel headings are reported with context rather than automatically removed from counts.
- Gemini uses `gemini-3.5-flash-lite`, with a 12-second request timeout and deterministic fallback. The API key is kept outside source control.

## 5. Three Decisions to Revisit

1. Replace character-count title and description checks with search-result pixel-width and language-aware analysis.
2. Add optional browser rendering and deeper CSS/JavaScript analysis for dynamic websites.
3. Strengthen DNS rebinding protection and expand HTTPS checks using browser-level network inspection.