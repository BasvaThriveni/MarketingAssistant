# Results

## Selected product website

**Primary website:** [https://www.shopify.com/](https://www.shopify.com/)

Shopify was selected as the primary product website because it is an established commerce platform with multiple pages, product-related content, images, metadata, and many internal destinations. It provides a useful real-world test of the crawler beyond a simple single-page website.

Wikipedia and Python.org were also audited to evaluate the application against different website structures and SEO conditions.

## Multi-website audit results

All three websites were tested using the application interface. These are actual audit results, not illustrative values.

| Website | Overall score | Pages crawled | Internal destinations |
|---|---:|---:|---:|
| Shopify | 52/100 | 20 | 1,848 |
| Wikipedia | 71/100 | 1 | 1 |
| Python.org | 40/100 | 1 | 63 |

### Shopify — Primary product website

**Overall score: 52/100 — Needs improvement**

Crawl summary:
- 20 unique pages crawled.
- Crawl depth limit: 3.
- 1,848 unique internal destinations discovered.
- 145 destinations checked.
- 1,703 destinations not checked because the verification deadline expired.
- 0 confirmed broken destinations.
- 0 uncertain, rate-limited, or access-restricted responses.
- Verification coverage: 7.8%.
- JavaScript execution was unavailable; the audit used static HTML.
- Deterministic fallback recommendations were used.

Metric results:

1. **Title and Meta Description — Partial (30/100):** 6/20 pages had both values within the configured length requirements. Titles must be 30–60 characters and meta descriptions 70–160 characters. The report includes title and meta-description presence, character lengths, and pass/fail status for every crawled page.

2. **Broken Internal Links — Partial (8/100):** No confirmed broken destinations were found among the 145 checked destinations. However, 1,703 destinations were not checked before the deadline, resulting in only 7.8% verification coverage. Unchecked destinations are not assumed to be healthy.

3. **Heading Structure — Partial (90/100):** 18/20 pages had one H1 and no detected heading-level skips. Two pages had heading issues: one had a missing H1, and another had a skipped heading level before H3.

4. **Image Alt Text — Partial (62/100):** 372 of 601 assessed informative image occurrences met the 10-character descriptive-alt heuristic (61.9%). Another 229 occurrences needed manual review. 270 images were explicitly marked decorative or presentation-related. The findings represented 249 unique image assets.

5. **HTTPS Security — Pass (100/100):** No HTTP pages, insecure embedded resources, or HTTP navigation links were detected.

The broken-link result is limited by verification coverage. Zero confirmed broken links does not establish that all 1,848 destinations are working because only 145 were checked.

Examples from the title and meta-description findings:
- Homepage: title 66 characters (too long); meta description 142 characters (within the recommended range).
- `/sell`: title 63 characters (too long); meta description 170 characters (too long).
- `/checkout`: title 66 characters (too long); meta description 248 characters (too long).
- `/enterprise`: title 58 characters and meta description 130 characters (both within the recommended ranges).
- `/start`: title 64 characters (too long); meta description 62 characters (too short).

The report provides findings for all 20 pages. The deterministic fallback action plan prioritized title and meta-description improvements, heading structure, completing broken-link verification, and reviewing image alt text.

### Wikipedia — Additional website test

**Overall score: 71/100 — Good with clear gaps**

Crawl summary:
- 1 unique page crawled.
- Crawl depth limit: 3.
- 1 unique internal destination discovered and checked.
- 0 failed requests.
- 0 confirmed broken destinations.
- 100% link verification coverage.
- JavaScript execution was unavailable; the audit used static HTML.
- Gemini recommendations were generated.

Metric results:

1. **Title and Meta Description — Fail (0/100):** The title `Wikipedia` was 9 characters, below the 30-character minimum. The 130-character meta description passed the configured length requirement. The page therefore did not pass both checks.

2. **Broken Internal Links — Pass (100/100):** 0 confirmed broken destinations out of 1 checked.

3. **Heading Structure — Pass (100/100):** 1/1 pages met the heading requirements.

4. **Image Alt Text — Not assessable:** No informative image occurrences were assessed. Seven images were explicitly marked decorative or presentation-related.

5. **HTTPS Security — Pass (100/100):** No HTTP pages, insecure embedded resources, or HTTP navigation links were detected.

Gemini recommended expanding the page title to meet the minimum recommended length.

### Python.org — Additional website test

**Overall score: 40/100 — Needs improvement**

Crawl summary:
- 1 unique page crawled.
- Crawl depth limit: 3.
- 63 unique internal destinations discovered and checked.
- 0 failed requests.
- 0 confirmed broken destinations.
- 100% link verification coverage.
- JavaScript execution was unavailable; the audit used static HTML.
- Gemini recommendations were generated.

Metric results:

1. **Title and Meta Description — Fail (0/100):** The title was 21 characters and the meta description was 52 characters. Both were shorter than their configured minimum lengths.

2. **Broken Internal Links — Pass (100/100):** 0 confirmed broken destinations out of 63 checked.

3. **Heading Structure — Fail (0/100):** The page contained 5 H1 elements among 14 detected headings. These multiple H1 elements occurred in a detected carousel. The static crawler cannot establish which carousel slides are visible in the browser.

4. **Image Alt Text — Fail (0/100):** The assessed Python logo had 7 characters of alt text and was flagged for manual review. Short alt text is not automatically proof of incorrect image description.

5. **HTTPS Security — Pass (100/100):** No HTTP pages, insecure embedded resources, or HTTP navigation links were detected.

Gemini recommended reviewing the title and meta-description lengths, heading structure, and short image alt text.

## Scoring policy

The five metric weights are:

| Metric | Weight |
|---|---:|
| Title and Meta Description | 25% |
| Broken Internal Links | 25% |
| Heading Structure | 20% |
| Image Alt Text | 15% |
| HTTPS Security | 15% |

The overall score is calculated in Python as a weighted average of assessable metric scores. Unassessable metrics are excluded.

Broken-link scoring accounts for verification coverage. The score considers the health of checked destinations and the proportion of discovered destinations that were verified. Unchecked destinations are not treated as healthy.

Gemini generates recommendations from crawler findings. It does not calculate or modify metric values or the overall score. When Gemini recommendations are unavailable, the application uses deterministic fallback recommendations.

## Observations

- Different websites produce different SEO scores and findings.
- Shopify's larger crawl discovered 1,848 internal destinations, but the verification deadline limited link checks to 145.
- Wikipedia achieved a higher overall score, with its title length as the main identified issue.
- Python.org had title and meta-description length issues, multiple H1 elements in a detected carousel, and short logo alt text.
- A website can have zero confirmed broken links but still have incomplete verification coverage.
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
- A high score does not guarantee search-engine rankings or overall website quality.