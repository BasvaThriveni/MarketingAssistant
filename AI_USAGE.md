# AI Usage

## AI tools and their roles
- **GitHub Copilot:** Assisted with project structure, implementation ideas, edge cases, boilerplate, and automated tests.
- **Gemini API:** Used at runtime to generate prioritized recommendations from crawler findings. It does not calculate SEO metrics or the overall score.

## Specific AI mistakes and how they were handled
1. **LLM-based scoring:** An early AI-generated design allowed the possibility of an LLM determining SEO scores. I rejected this approach because scores must be based on measurable website data. All metric and overall-score calculations are handled by Python in `app/services/seo.py`.
2. **Unsupported recommendation URLs:** An initial recommendation draft included URLs that were not found during crawling. I added validation to allow only URLs supported by the crawler's findings. Invalid AI output is filtered, and deterministic fallback recommendations are available.

## Gemini safeguards
- The API key is read from `MarketingAssistantGeminiKey` and is not logged or returned.
- Gemini receives metric summaries and findings, not authority to calculate scores.
- Prompts prohibit invented findings, URLs, metric values, and scores.
- Recommendation priorities are restricted to Critical, High, Medium, and Low.
- Missing, invalid, or unavailable AI responses trigger deterministic fallback recommendations.
- The current configured model is `gemini-3.5-flash-lite`, with a 12-second request timeout.

## Work checked without AI
I independently reviewed the scoring policy and URL security rules, including private and loopback address blocking, redirect validation, URL limits, and metric thresholds. These decisions affect security and scoring correctness, so they must be understandable, testable, and verifiable directly in the source code.

## What I would improve with one more day
I would add browser-based rendering to inspect JavaScript-generated content, strengthen DNS rebinding protection, test the crawler against more types of websites, and add historical audit comparisons. I would also improve integration testing for redirects and inaccessible pages.