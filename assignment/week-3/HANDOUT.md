# Week 3 Insurance Decision Assistant

[Live Week 3 demo](https://insurance-week-3.vercel.app/assistant) · [GitHub code](https://github.com/dommalapatikk/insurance-week-3-project) · [Week 3 course brief](https://docs.google.com/document/d/1ixizY2Bd-FUkT6nhYPNRVbtP-LFGqUWHP9tB9HgcH6Q/edit) · [Submission form](https://forms.gle/waBYFkkf5xxmcouV9)

## One liner

My agent helps Swiss residents find 2027 basic health insurance within a monthly budget in one web app, using three read-only tools to replace separate price and guidance searches and present offers for the resident to review, with a target of under two minutes and at least eight of ten end-to-end scenarios passing.

## Use case

I extended my Week 2 project for Swiss residents reviewing their renewal. Residents can enter a monthly budget and decide whether the search may consider other insurance models. The result shows the lowest qualifying premium, any change in model and what to check before choosing.

## Why I chose LangGraph and a bounded search loop

I used a **LangGraph pipeline with a bounded search loop** on the code track. Pricing needs a confirmed municipality. If the first search misses the budget and the resident has allowed other models, LangGraph runs the pricing tool again with the model filter widened. The deductible and accident cover remain fixed during that search. [Workflow code](../../backend/src/insurance_agent/orchestration/graph.py)

![LangGraph comparison with a conditional second search when the preferred model misses the budget and wider search is allowed](assets/week-3-flow.png)

## Tools and data

1. **Resolve the municipality.** Match the postcode or place name using the swisstopo locality data and BAG’s 2027 premium regions.
2. **Compare premiums.** Use the existing comparison engine to filter and rank the official 2027 BAG premium snapshot. It returns exact published monthly prices before subsidies.
3. **Retrieve cited guidance.** Use the lowest returned plan model or the resident’s accident-cover choice to choose a topic. Keyword retrieval searches Week 2’s RAG corpus of 11 chunks from five official BAG and Priminfo pages.

[Premium and municipality data](../../data/SOURCES.md) · [Week 2 guidance and chunk list](https://github.com/dommalapatikk/insurance-week-2-project/blob/main/assignment/week-2/HANDOUT.md#how-ask-uses-rag)

## State and human review

LangGraph holds the inputs and tool results for one run. If a required field is missing or several municipalities match, the resident can clarify and resubmit with their other choices intact. The form keeps those choices for the current visit. During the final review, the resident checks the results and makes any decision about switching.

## Error recovery

A temporary tool failure gets one retry. If the wider search fails, the app keeps the preferred-model price and marks the budget check incomplete. If the search succeeds and every price exceeds the budget, it shows the lowest checked price and explains that the goal was missed. [Recovery code](../../backend/src/insurance_agent/application/workflow.py)

## How I built and tested it

I used Copilot for the initial design and Codex to integrate and test the workflow. My instructions were to reuse the existing pricing and guidance tools, give Week 3 its own URL, and verify what happens when a tool fails.

I moved the tool history into **How this comparison was made** and put prices and plan trade-offs first. I then added the budget so the first price result could change the next action. The resident’s consent controls what can change while the search runs.

## Evaluation

**17 release and regression checks passed**, including five budget cases covering an exact match, permission, successful expansion, a budget miss and a failed wider search. The two-minute target still needs a timed resident test. [Release tests](../../backend/tests/test_release_assistant.py)

## Try the live demo

1. Choose **Use Zürich example**, then **Compare plans**. The preferred model starts at CHF 633.00. The wider search finds an HMO plan at **CHF 535.10 per month** under the CHF 600 budget, with the same deductible and accident cover.
2. Clear **Check other insurance models if needed** and compare again. The app shows that the preferred model misses the budget. Open **How this comparison was made** to see the steps that ran.
3. Enter **80** as the postcode to demonstrate the municipality clarification and resubmit after choosing a match.
