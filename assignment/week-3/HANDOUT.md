# Week 3 Assignment Handout

[Open the live evaluator site](https://insurance-week-3.vercel.app/) · [Start a guided comparison](https://insurance-week-3.vercel.app/assistant) · [View the GitHub repository](https://github.com/dommalapatikk/insurance-week-3-project)

## One line description

My agent helps Swiss residents compare 2027 basic-insurance options in a web app by using three read-only tools to replace separate price and guidance lookups with one brief for human review, with a goal of preparing it in under two minutes and passing at least eight of ten evaluation cases.

## Why it matters

A resident can work through a renewal comparison step by step and get one brief with the prices, assumptions and guidance they need to review their options. [Project brief](PRD.md)

## Architecture

![Week 3 flow diagram showing the guided comparison, clarification, tool recovery and human review](assets/week-3-flow.png)

**Guided workflow.** LangGraph checks the details. If something is missing, such as accident cover, it asks the resident to fill it in before pricing. When it has enough information, it uses three read-only tools. [Workflow code](../../backend/src/insurance_agent/orchestration/graph.py)

1. **Resolve location.** Find the municipality and premium region. If there are several matches, ask the resident to choose.
2. **Compare premiums.** Reuse Week 2’s pricing rules to rank official 2027 offers.
3. **Retrieve guidance.** Use the selected accident cover or insurance model to choose a guidance topic. Reuse Week 2’s RAG pipeline and its 11 chunks to show what to check before choosing a plan. [Week 2 chunk list and retrieval flow](https://github.com/dommalapatikk/insurance-week-2-project/blob/main/assignment/week-2/HANDOUT.md#how-ask-uses-rag)

LangGraph keeps the inputs and tool results for the current run. The form keeps the resident’s choices while they clarify an input, and **Clear details** clears them. The workflow retries a temporary tool failure once. If pricing or guidance stays unavailable, it shows any verified results and names what’s missing. The resident reviews the lowest matching premium, the other offers, and the official guidance. **How this comparison was made** shows tool outcomes on demand. [Tool and recovery code](../../backend/src/insurance_agent/application/workflow.py)

I chose a fixed LangGraph workflow because the municipality and premium region must be resolved before pricing. That applies Session 1’s advice to use only as much autonomy as the task needs. Session 2 confirmed that Week 2 can be extended, and the three tools run directly in one app.

## Evaluation

**10 of 10 release scenarios passed.** They included matching the original rankings, clarifying inputs and recovering from simulated tool failures. A persistent pricing error preserved cited guidance in a partial brief. Two additional checks passed for an unmatched municipality and a failed run with no results. The two-minute target is for a resident using the site and still needs a timed user test. [Release tests](../../backend/tests/test_release_assistant.py)

**Try it.** Select **Use Zürich example** and then **Compare plans**. The lowest matching monthly premium appears beside a note on what to check before choosing. Change accident cover to **Exclude from my health insurance** and compare again to see guidance on accident cover through work. Enter **80** as the postcode to try the municipality clarification. [Open the guided demo](https://insurance-week-3.vercel.app/assistant)

[Week 3 course brief](https://docs.google.com/document/d/1ixizY2Bd-FUkT6nhYPNRVbtP-LFGqUWHP9tB9HgcH6Q/edit) · [Submission form](https://forms.gle/waBYFkkf5xxmcouV9)
