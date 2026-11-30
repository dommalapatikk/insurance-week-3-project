# Week 3 Insurance Decision Assistant

[Public comparison](https://insurance-week-3.vercel.app/assistant) · [Run ReAct locally](../../README.md#run-the-react-agent-locally) · [GitHub repository](https://github.com/dommalapatikk/insurance-week-3-project)

## One line description

My agent helps Swiss residents compare 2027 basic insurance against a monthly budget in a web app, using three read-only tools to replace manual price and guidance searches, asking the resident to resolve missing details and review the offers, with a target of a usable comparison in under two minutes and at least eight of ten end-to-end checks passing.

## Use case

I brought my own use case and extended my Week 2 project. At renewal, a lower monthly premium can change which doctor or practice a resident can visit first. The app puts the premium and the care rules side by side.

### The Zürich budget example

The resident sets a **CHF 600 monthly budget**, a CHF 300 deductible, and accident cover. Their preferred model, free choice of doctor, starts at **CHF 633.00**. With permission to try other models, the agent finds an **Atupri HMO offer at CHF 535.10**, a difference of **CHF 97.90 per month**. The result links to official guidance about designated practices and referral rules.

With permission off, the result stays at CHF 633.00 and shows the budget miss. With a CHF 633.00 budget, the preferred model already fits, so the agent can finish without widening the search.

## Architecture

![LangGraph validates the form and confirms the municipality. The local ReAct agent chooses tools, observes their results, and returns a brief for the resident. The public workflow applies the same pricing and permission rules.](assets/week-3-flow.png)

### The three tools

1. **Resolve the municipality.** Match the postcode or name against swisstopo locality data and BAG premium regions.
2. **Compare premiums.** Rank published prices from the BAG 2027 snapshot. With permission, reuse this tool with a wider model filter.
3. **Retrieve guidance.** Use Week 2’s RAG search over 11 chunks from five official BAG and Priminfo pages to explain care rules and cite the sources.

[Premium and municipality data](../../data/SOURCES.md) · [Week 2 guidance and chunks](https://github.com/dommalapatikk/insurance-week-2-project/blob/main/assignment/week-2/HANDOUT.md#how-ask-uses-rag)

### Why I chose single-agent ReAct

Once LangGraph confirms the municipality, one model selects a tool, observes what happened, and selects its next action. In Zürich, a budget miss and the resident’s permission let it request a wider search. The server enforces that permission, keeps the deductible and accident cover, and sends only outcome flags back to the model. One agent covers those choices. [ReAct code](../../backend/src/insurance_agent/orchestration/react.py)

### State and human review

LangGraph holds the request and tool results for one run. The form keeps the inputs while the resident clarifies and resubmits. The resident chooses the municipality when it is ambiguous and reviews the final offer. The tools are read-only.

A temporary tool failure gets one retry. If a wider search remains unavailable, the app keeps the verified starting price and marks the comparison incomplete. If model selection fails, the standard workflow finishes from the verified results already gathered. [Technical walkthrough](SOLUTION.md)

## Evaluation and demo

**10 of 10 golden cases passed** with the local Qwen ReAct setup and **10 of 10** with the public standard workflow. Two cases stop for clarification before any pricing or model call. **21 release checks passed**, including tool failure and recovery. The two-minute resident target still needs a timed usability test. [Cases and results](evals/README.md) · [Release checks](../../backend/tests/test_release_assistant.py)

I asked Copilot to sketch the flow, then asked Codex to reuse the Week 2 tools, test failures, and make the agent’s choices visible. I moved the trace behind **How this comparison was made** so the result leads with premiums and care rules.

Choose **Use Zürich example** and **Compare plans**. Try with permission on and off. The ReAct demo runs locally and shows the actions the model selected. Vercel account verification is pending, so the public demo shows standard workflow outcomes. [Local setup](../../README.md#run-the-react-agent-locally) · [Public demo](https://insurance-week-3.vercel.app/assistant)

[Week 3 course brief](https://docs.google.com/document/d/1ixizY2Bd-FUkT6nhYPNRVbtP-LFGqUWHP9tB9HgcH6Q/edit) · [Submission form](https://forms.gle/waBYFkkf5xxmcouV9)
