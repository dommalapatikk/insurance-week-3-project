# Week 3 Insurance Decision Assistant

[Open the Week 3 demo](https://insurance-week-3.vercel.app/assistant) · [View the GitHub repository](https://github.com/dommalapatikk/insurance-week-3-project)

## One line description

My agent helps Swiss residents find 2027 basic health insurance within a monthly budget in one web app, replacing separate price and guidance searches with three read-only tools that bring together offers for the resident to review, aiming for a usable comparison in under two minutes and at least eight of ten end-to-end checks passing.

## Why it matters

When a resident compares renewal options, a lower monthly price can mean a different way of accessing care. I extended my Week 2 project to show the price and the practical trade-off together. The resident sets a budget, chooses the cover they want, and decides whether the app may check other insurance models.

### The Zürich budget example

The resident wants to spend **up to CHF 600 a month** and starts with free choice of doctor. The least expensive plan in that model is CHF 633.00. With the resident’s permission, the app checks other models and finds an **Atupri HMO plan at CHF 535.10 per month**.

That’s **CHF 97.90 less per month** than the lowest price in the preferred model, with the same CHF 300 deductible and accident cover. The app links to official guidance on checking the insurer’s designated practices and referral rules.

## Architecture

![ReAct comparison. The model requests an allowed tool, the server runs it and the result goes back to the model before the next decision. The server enforces permission for a wider price search.](assets/week-3-flow.png)

### The three tools

1. **Resolve the municipality.** Use swisstopo locality data and the Federal Office of Public Health (BAG) premium regions to find where the resident’s price applies.
2. **Compare premiums.** Filter and rank the official 2027 BAG prices. The app calculates any price difference from those published amounts.
3. **Retrieve guidance.** Reuse Week 2’s RAG search over 11 chunks from five official BAG and Priminfo pages. The guidance explains the plan found or what to verify when excluding accident cover.

[Premium and municipality data](../../data/SOURCES.md) · [Week 2 guidance and chunk list](https://github.com/dommalapatikk/insurance-week-2-project/blob/main/assignment/week-2/HANDOUT.md#how-ask-uses-rag)

### Why I chose this pattern

I chose a **single-agent ReAct loop** for the backend. LangGraph confirms the municipality first because it determines the price region. The model then requests a tool, observes what came back, and uses that result to choose the next action.

**Model selects tool → server checks permission → tool runs → result goes back to the model.** In Zürich, the model sees a budget miss and permission to search other models. The server allows that second search once and keeps the other filters. It sends only outcome flags to the model, keeping exact prices and profile details in the comparison service. [ReAct code](../../backend/src/insurance_agent/orchestration/react.py)

I verified the ReAct path with a local Qwen model. The public evaluator uses the standard workflow. [Run the ReAct version](../../README.md#run-the-react-agent-locally)

### When the resident steps in

The app asks for missing details or a municipality choice before pricing. LangGraph holds the inputs and results for the current run, and the form keeps the resident’s answers when they clarify and resubmit. The resident reviews the offers and decides whether to switch.

**If a tool fails.** The app retries a temporary failure once. If the wider search still fails, it keeps any verified starting price and marks the check incomplete. When a completed search misses the budget, it shows the lowest price it found. [Recovery and budget rules](../../backend/src/insurance_agent/application/workflow.py)

## Evaluation

**All 10 golden cases passed** with the local ReAct model and with the public standard workflow. The cases check tool choices, permission, published prices and citations. **21 release checks passed**, including recovery from a disallowed tool call. The two-minute goal still needs a timed resident test. [Golden set and results](evals/README.md) · [Release tests](../../backend/tests/test_release_assistant.py)

I used Copilot for the initial design and asked Codex to reuse the pricing and guidance tools, keep Week 3 on its own URL, and test failures. I moved the tool history behind **How this comparison was made** so the result leads with prices and care rules.

**Try it.** Choose **Use Zürich example**, then **Compare plans**. Clear **Check other insurance models if needed** and compare again to see the permission boundary. In a ReAct run, expand **How this comparison was made** to see the model’s tool calls. [Open the public comparison](https://insurance-week-3.vercel.app/assistant)

[Week 3 course brief](https://docs.google.com/document/d/1ixizY2Bd-FUkT6nhYPNRVbtP-LFGqUWHP9tB9HgcH6Q/edit) · [Submission form](https://forms.gle/waBYFkkf5xxmcouV9)
