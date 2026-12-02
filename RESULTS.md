# Results

## Selected product website

**Primary website:** https://www.shopify.com/

Shopify was selected as the primary product website because it is an established commerce platform with multiple pages, product-related content, images, metadata, and many internal destinations. It provides a useful real-world test of the crawler beyond a simple single-page website.

Python.org and Wikipedia were also audited to evaluate the application against different website structures.

## Multi-website audit results

All three websites were tested using the application interface. These are actual audit results, not illustrative values.

| Website | Score | Pages crawled | Internal destinations |
|---|---:|---:|---:|
| Shopify | 58/100 | 3 | 311 |
| Wikipedia | 71/100 | 1 | 1 |
| Python.org | 40/100 | 1 | 63 |

### Shopify — Primary product website

**Overall score: 58/100 — Needs improvement**

Crawl summary:
- 3 unique pages crawled.
- 311 unique internal destinations discovered.
- 204 destinations checked.
- 107 destinations not checked because the verification deadline expired.
- 0 confirmed broken destinations.
- 1 uncertain response (HTTP 401).
- Verification coverage: 65.3%.

Metric results:

1. **Title and Meta Description — Fail:** 0/3 pages met both configured length requirements. Titles were 63–66 characters. Meta descriptions included values that were too short or too long.
2. **Broken Internal Links — Partial:** No confirmed broken destinations among checked destinations, but verification coverage was only 65.3%.
3. **Heading Structure — Pass:** All 3 pages had one H1 and no detected heading-level skips.
4. **Image Alt Text — Fail:** 35 of 79 informative image occurrences met the 10-character heuristic (44.3%). Another 44 occurrences needed review. 77 images were explicitly marked decorative or presentation-related.
5. **HTTPS Security — Pass:** No HTTP pages, insecure embedded resources, or HTTP navigation links were detected.

The login destination returned HTTP 401 and was classified as uncertain rather than automatically declared broken.

### Wikipedia — Additional website test

**Overall score: 71/100 — Good with clear gaps**

Crawl summary:
- 1 unique page crawled.
- 1 unique internal destination.
- 0 failed requests.
- 0 confirmed broken destinations.
- 100% link verification coverage.

Metric results:

1. **Title and Meta Description — Fail:** The title `Wikipedia` was 9 characters. The 130-character meta description passed.
2. **Broken Internal Links — Pass:** 0 confirmed broken destinations out of 1 checked.
3. **Heading Structure — Pass:** 1/1 pages met the heading requirements.
4. **Image Alt Text — Not assessable:** 7 images were explicitly marked decorative; no informative image occurrences were assessed.
5. **HTTPS Security — Pass:** No HTTP pages, insecure embedded resources, or HTTP navigation links were detected.

### Python.org — Additional website test

**Overall score: 40/100 — Needs improvement**

Crawl summary:
- 1 unique page crawled.
- 63 unique internal destinations.
- 0 failed requests.
- 0 confirmed broken destinations.
- 100% link verification coverage.

Metric results:

1. **Title and Meta Description — Fail:** The title was 21 characters and the meta description was 52 characters.
2. **Broken Internal Links — Pass:** 0 confirmed broken destinations out of 63 checked.
3. **Heading Structure — Fail:** 5 H1 elements were detected among 14 headings. Multiple H1 elements occurred in detected carousel context.
4. **Image Alt Text — Fail:** The assessed Python logo had 7 characters of alt text and needed review.
5. **HTTPS Security — Pass:** No HTTP pages, insecure embedded resources, or HTTP navigation links were detected.

## Scoring policy

The five metric weights are:

| Metric | Weight |
|---|---:|
| Title and Meta Description | 25% |
| Broken Internal Links | 25% |
| Heading Structure | 20% |
| Image Alt Text | 15% |
| HTTPS Security | 15% |

The overall score is calculated in Python as a weighted average of assessable metric scores. Unassessable metrics are excluded. Broken-link scoring accounts for verification coverage, so unchecked destinations are not treated as healthy.

Gemini generates recommendations from crawler findings. It does not calculate or modify metric values or the overall score.

## Observations

- Different websites produce different SEO scores and findings.
- A website can have zero confirmed broken links but still have incomplete verification coverage.
- Decorative images are distinguished from informative images.
- HTTP 401 responses are treated as uncertain, not automatically broken.
- Static HTML analysis cannot fully inspect JavaScript-generated content or browser-rendered visibility.

## Limitations

- The crawler analyzes retrieved static HTML and does not execute JavaScript.
- External CSS and browser-managed visibility cannot always be determined.
- The 10-character alt-text rule is a heuristic, not a semantic image-understanding test.
- Redirect verification is limited to five hops, with target validation.
- Results represent the pages retrieved during each audit, not a complete audit of every page on each website.