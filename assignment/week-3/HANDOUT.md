# Week 3 Assignment Handout

[Open the live evaluator site](https://insurance-week-3-project.vercel.app/) · [Start a guided comparison](https://insurance-week-3-project.vercel.app/assistant) · [View the GitHub repository](https://github.com/dommalapatikk/insurance-week-3-project)

## One line description

My agent helps Swiss residents prepare a cited review of their 2027 basic-insurance options using three read-only tools in a guided web app, with a goal of passing at least eight of ten end-to-end evaluation cases.

## Why it matters

A resident can work through a renewal comparison step by step and get one brief with the prices, assumptions and guidance they need to review their options. [Project brief](PRD.md)

## Architecture

![Week 3 flow diagram showing the guided comparison, clarification, tool recovery and human review](assets/week-3-flow.png)

**Guided workflow.** LangGraph checks the details. If something is missing, such as accident cover, it asks the resident to fill it in before pricing. When it has enough information, it uses three read-only tools. [Workflow code](../../backend/src/insurance_agent/orchestration/graph.py)

1. **Resolve location.** Find the municipality and premium region. If there are several matches, ask the resident to choose.
2. **Compare premiums.** Reuse Week 2’s pricing rules to rank official 2027 offers.
3. **Retrieve guidance.** Reuse Week 2’s RAG pipeline and its 11 chunks to answer the resident’s question with source links. [Week 2 chunk list and retrieval flow](https://github.com/dommalapatikk/insurance-week-2-project/blob/main/assignment/week-2/HANDOUT.md#how-ask-uses-rag)

The workflow retries a temporary tool failure once. If pricing or guidance is still unavailable, the brief flags what’s missing and shows whatever results are available. The resident reviews the brief and decides what to do. [Tool and recovery code](../../backend/src/insurance_agent/application/workflow.py)

## Evaluation

**10 of 10 release scenarios passed.** They included matching the original premium rankings, asking for missing inputs, clarifying an ambiguous location and recovering from simulated tool failures. In one test, a failed pricing lookup returned a partial brief with cited guidance and no prices. [Release tests](../../backend/tests/test_release_assistant.py)

**Try it.** Use the Zürich example to see a completed review. Change the postcode to **80** and submit again to see the location choices. Both paths were checked on the live demo. [Open the guided demo](https://insurance-week-3-project.vercel.app/assistant)

[Week 3 course brief](https://docs.google.com/document/d/1ixizY2Bd-FUkT6nhYPNRVbtP-LFGqUWHP9tB9HgcH6Q/edit) · [Submission form](https://forms.gle/waBYFkkf5xxmcouV9)
