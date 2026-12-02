# Project Decisions

## Assumptions and rationale

- The crawler audits HTML pages because the selected SEO metrics depend on page structure. PDFs and binary assets are not crawled.
- The assignment does not specify metric weights. I chose transparent weights: Title/Meta 25%, Broken Links 25%, Headings 20%, Image Alt Text 15%, and HTTPS 15%. Mandatory metrics receive the highest weights.
- Title length is considered good at 30–60 characters; meta description at 70–160 characters.
- Heading structure is considered good when a page has exactly one H1 and no detected H1-to-H3 hierarchy skip.
- Image alt text of at least 10 characters is treated as descriptive by a simple heuristic. At least 90% of assessed informative images should qualify. This does not prove semantic accuracy.
- Explicitly decorative images (`alt=""`, presentation role, or `aria-hidden`) are excluded from informative-image failures.
- The overall score is a weighted average of assessable metrics. Metrics without sufficient data are excluded rather than assigned an invented score.

## Measurement and scoring

- **Title and Meta:** Percentage of crawled pages meeting the recommended title and description lengths.
- **Broken Links:** Verified link health multiplied by verification coverage. Confirmed 404/410 and 5xx responses count as broken. Restricted, rate-limited, uncertain, and deadline-expired destinations are not treated as healthy.
- **Headings:** Percentage of assessed pages with one H1 and no detected heading-level skips.
- **Image Alt Text:** Percentage of assessed informative image occurrences with descriptive alt text. Decorative images are excluded.
- **HTTPS:** Checks page schemes, insecure embedded resources, and HTTP navigation links. Navigation links are reported separately from active mixed content.

## Implementation and safety decisions

- URLs are normalized to avoid duplicate checks while preserving meaningful query parameters.
- Each unique internal destination is checked once, while its source-page references are retained.
- Link verification uses concurrent HEAD requests with GET fallback where needed. Redirects are followed manually for up to five hops, with target validation.
- Private and reserved network targets are blocked to reduce server-side request forgery (SSRF) risk. DNS rebinding is a remaining limitation because the resolved address is not pinned to the HTTP connection.
- Broken-link checks have a configurable deadline (default 8 seconds). Unchecked destinations remain explicitly classified rather than silently omitted.
- The crawler analyses delivered static HTML and does not execute JavaScript or fully calculate browser-rendered CSS visibility. Carousel headings are reported with context, not automatically removed from counts.
- Gemini generates recommendations only. Python calculates all metric values and scores. The configured model is `gemini-3.5-flash-lite`, with a 12-second SDK timeout and deterministic fallback when AI is unavailable. The API key is kept outside source control.

## Three decisions to revisit

1. Replace character-count title and description checks with search-result pixel-width and language-aware analysis.
2. Add optional browser rendering and deeper CSS/JavaScript analysis for dynamic websites.
3. Strengthen DNS rebinding protection and expand HTTPS checks using browser-level network inspection.