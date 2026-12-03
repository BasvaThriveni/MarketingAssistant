# Results

## Selected product website

**Primary website:** https://www.shopify.com/

Shopify was selected as the primary product website because it is an established commerce platform with multiple pages, product-related content, images, metadata, and many internal destinations. It provides a useful real-world test of the crawler beyond a simple single-page website.

Python.org and Wikipedia were also audited to evaluate the application against different website structures.

## Multi-website audit results

All three websites were tested using the application interface. These are actual audit results, not illustrative values.

| Website | Score | Pages crawled | Internal destinations |
|---|---:|---:|---:|
| Shopify | 56/100 | 10 | 951 |
| Wikipedia | 71/100 | 1 | 1 |
| Python.org | 40/100 | 1 | 63 |

### Shopify — Primary product website

**Overall score: 56/100 — Needs improvement**

Crawl summary:
- 10 unique pages crawled.
- Crawl depth limit: 2.
- 951 unique internal destinations discovered.
- 298 destinations checked.
- 653 destinations not checked because the verification deadline expired.
- 0 confirmed broken destinations.
- 0 uncertain, rate-limited, or access-restricted responses.
- Verification coverage: 31.3%.
- JavaScript execution was unavailable; the audit used static HTML.

Metric results:

1. **Title and Meta Description — Partial:** 2/10 pages had both values within the configured length requirements. The report now includes title and meta-description presence, character lengths, and pass/fail status for all 10 crawled pages. Several titles exceeded 60 characters or were shorter than 30 characters. Some meta descriptions were shorter than 70 or longer than 160 characters.
2. **Broken Internal Links — Partial:** No confirmed broken destinations were found among the 298 checked destinations. However, 653 destinations were not checked before the deadline, resulting in 31.3% verification coverage. Unchecked destinations are not assumed to be healthy.
3. **Heading Structure — Pass:** All 10 crawled pages had one H1 and no detected heading-level skips.
4. **Image Alt Text — Partial:** 174 of 318 assessed informative image occurrences met the 10-character descriptive-alt heuristic (54.7%). Another 144 occurrences needed manual review. 170 images were explicitly marked decorative or presentation-related. The 146 unique image assets were represented in the findings.
5. **HTTPS Security — Pass:** No HTTP pages, insecure embedded resources, or HTTP navigation links were detected.

The broken-link result is limited by verification coverage. Zero confirmed broken links does not establish that all 951 destinations are working because only 298 were checked.

Examples from the title and meta-description findings:
- Homepage: title 66 characters (too long); meta description 142 characters (within the recommended range).
- `/sell`: title 63 characters (too long); meta description 170 characters (too long).
- `/checkout`: title 66 characters (too long); meta description 248 characters (too long).
- `/start`: title 64 characters (too long); meta description 62 characters (too short).
- `/enterprise`: title 58 characters and meta description 130 characters (both within the recommended ranges).
- `/customer-accounts`: title 27 characters (too short); meta description 100 characters (within the recommended range).

The report provides findings for all 10 pages, rather than only pages with issues. The Gemini action plan prioritized reviewing title and meta-description lengths, followed by short image alt text. It did not calculate the SEO score or metric values.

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
- Shopify's larger crawl discovered 951 internal destinations, but the verification deadline limited link checks to 298.
- The title and meta-description report provides presence, length, and status information for every crawled page.
- Decorative images are distinguished from informative images.
- Short alt text is flagged for manual review; it is not automatically considered incorrect.
- Static HTML analysis cannot fully inspect JavaScript-generated content or browser-rendered visibility.

## Limitations

- The crawler analyzes retrieved static HTML and does not execute JavaScript.
- External CSS and browser-managed visibility cannot always be determined.
- The 10-character alt-text rule is a heuristic, not a semantic image-understanding test.
- Broken-link verification has a time deadline, so some discovered destinations may remain unchecked.
- Redirect verification is limited to five hops, with target validation.
- Results represent the pages retrieved during each audit, not a complete audit of every page on each website.