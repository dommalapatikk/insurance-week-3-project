# Week 3 Insurance Decision Assistant

[Live Week 3 demo](https://insurance-week-3.vercel.app/assistant) · [GitHub code](https://github.com/dommalapatikk/insurance-week-3-project) · [Week 3 course brief](https://docs.google.com/document/d/1ixizY2Bd-FUkT6nhYPNRVbtP-LFGqUWHP9tB9HgcH6Q/edit) · [Submission form](https://forms.gle/waBYFkkf5xxmcouV9)

## One liner

My agent helps Swiss residents find 2027 basic health insurance within a monthly budget in one web app, using three read-only tools to replace separate price and guidance searches and present offers for the resident to review, with a target of under two minutes and at least eight of ten end-to-end scenarios passing.

## Use case

I extended my Week 2 project for Swiss residents reviewing their renewal. Residents can enter a monthly budget and decide whether the search may consider other insurance models. The result shows the lowest qualifying premium, any change in model and what to check before choosing.

## Why I chose a LangGraph pipeline

I chose the code track and built a **LangGraph pipeline with a bounded feedback loop**. The municipality must be confirmed before pricing. After the first search, the price result and the resident’s permission determine whether the graph calls the pricing tool again.

I considered ReAct for model-led tool selection. This task uses structured inputs and exact prices, so I put the decision in code where I could test it directly. The three tools share one comparison, and one graph carries their inputs and results. [Workflow code](../../backend/src/insurance_agent/orchestration/graph.py)

![The graph checks inputs and resolves the municipality before pricing. It loops back through pricing once if a completed search misses the budget and the resident allows other models. The graph then retrieves guidance and presents results for review.](assets/week-3-flow.png)

## Tools and data

1. **Resolve the municipality.** Use swisstopo locality data and BAG’s 2027 premium regions.
2. **Compare premiums.** Filter and rank published 2027 BAG premiums using the existing comparison engine.
3. **Retrieve cited guidance.** Search Week 2’s 11 chunks from five official BAG and Priminfo pages.

[Premium and municipality data](../../data/SOURCES.md) · [Week 2 guidance and chunk list](https://github.com/dommalapatikk/insurance-week-2-project/blob/main/assignment/week-2/HANDOUT.md#how-ask-uses-rag)

## Design decisions

| Decision | Why I chose it |
| --- | --- |
| Start with the preferred model | Honour that preference when it fits the budget. Widen once after a completed search misses the budget, with the resident’s permission. Keep the deductible, accident cover and other filters. |
| Separate prices and guidance | Calculate price differences from published premiums so both figures are traceable. Use RAG to explain the lowest plan’s care rules or what to verify about accident cover. |
| Keep state for one run | The graph needs the inputs and tool results for the current comparison. The form keeps the resident’s choices when they clarify a detail and resubmit. |
| Clarify and hand off | A wrong municipality can change the premium region. The resident confirms the location, reviews the read-only comparison and decides whether to switch. |
| Retry once and label partial results | One retry can recover a temporary failure. If the wider search fails, keep any verified starting price and mark the check incomplete. A confirmed budget miss shows the lowest checked price. |

[Recovery and budget rules](../../backend/src/insurance_agent/application/workflow.py)

## How I built and tested it

I used Copilot for the initial design and Codex to reuse the pricing and guidance tools, isolate the Week 3 URL and test failures. I moved tool history behind **How this comparison was made** so the price and care trade-off come first. Then I added the budget loop.

**17 checks passed**, including five budget cases for an exact match, permission, successful expansion, a budget miss and a failed wider search. The two-minute target still needs a timed resident test. [Release tests](../../backend/tests/test_release_assistant.py)

## Try the live demo

1. Choose **Use Zürich example**, then **Compare plans**. The preferred model starts at CHF 633.00. The wider search finds an HMO plan at **CHF 535.10 per month** under the CHF 600 budget, with the same deductible and accident cover.
2. Clear **Check other insurance models if needed** and compare again. Open **How this comparison was made** to see the shorter search.
3. Enter **80** to test municipality clarification, then select a match and compare again.
