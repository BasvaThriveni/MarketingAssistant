# AI Usage

## 1. AI Tools and Their Roles

- **GitHub Copilot:** Assisted with project structure, implementation ideas, edge cases, boilerplate code, and automated tests.
- **ChatGPT:** Used for code explanations, debugging assistance, reviewing implementation decisions, and improving project documentation.
- **Gemini API:** Used at runtime to generate prioritized recommendations from crawler findings. It does not calculate SEO metrics or the overall score.

## 2. Specific AI Mistakes and How They Were Detected

1. **LLM-based scoring:** An AI-generated design suggested allowing an LLM to determine SEO scores. I rejected this after checking the assignment requirements, which require scores to be based on measurable website data. I implemented deterministic metric and overall-score calculations in Python instead.

2. **Unsupported recommendation URLs:** An initial AI-generated recommendation included URLs that were not present in the crawler results. I detected this by comparing the suggested URLs against the actual crawl findings. I added validation so recommendations can only reference URLs supported by crawler findings. Invalid AI output is filtered, with deterministic fallback recommendations available.

## 3. Gemini Safeguards

- The API key is read from `MarketingAssistantGeminiKey` and is not logged or returned.
- Gemini receives metric summaries and findings but cannot calculate or modify scores.
- Prompts prohibit invented findings, URLs, metric values, and scores.
- Recommendation priorities are restricted to Critical, High, Medium, and Low.
- Missing, invalid, or unavailable AI responses trigger deterministic fallback recommendations.
- The configured model is `gemini-3.5-flash-lite`, with a 12-second request timeout.

## 4. Work Checked Without AI

I independently reviewed the scoring policy and URL security rules, including private and loopback address blocking, redirect validation, URL limits, and metric thresholds. I also checked the corresponding implementation and test results. I did this because security and scoring correctness need to be directly verifiable rather than accepted based only on AI suggestions.

## 5. What I Would Improve With One More Day

I would add browser-based rendering for JavaScript-generated content, strengthen DNS rebinding protection, test the crawler against more website types, and add historical audit comparisons. I would also expand integration testing for redirects and inaccessible pages.