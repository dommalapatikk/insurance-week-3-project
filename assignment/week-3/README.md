# Week 3 Insurance Decision Assistant

This is one original use case for the Gen Academy code track. It extends Week 2’s cited insurance Q&A into a guided comparison that checks whether a resident’s preferred plan type fits their budget, searches other models with permission, and prepares a brief for human review.

| Document | What it covers |
| --- | --- |
| [Assignment handout](HANDOUT.md) | One-liner, Zürich walkthrough, diagram, design choices, and results |
| [Product requirements](PRD.md) | User, acceptance criteria, and open validation work |
| [Technical walkthrough](SOLUTION.md) | LangGraph control flow, ReAct decisions, state and recovery |
| [Golden evaluation](evals/README.md) | Ten cases, rerun commands, and local and public result files |

## Try the comparison

1. Open the [public comparison](https://insurance-week-3.vercel.app/assistant) or [start the local ReAct demo](../../README.md#run-the-react-agent-locally).
2. Choose **Use Zürich example** and **Compare plans**. At CHF 600, the preferred model starts at CHF 633.00. With permission, the wider lookup finds a CHF 535.10 Atupri HMO offer with the same CHF 300 deductible and accident cover.
3. Clear **Check other insurance models if needed** and compare again. The result shows the CHF 633.00 starting price and the budget miss. To see the human handoff, enter **80** in the municipality field and compare. The app asks you to choose a municipality before checking prices.
4. Open **How this comparison was made**. The public demo shows the workflow tool outcomes. The local ReAct demo also shows the actions the model selected. Hosted model access is pending Vercel account verification.

## How the course sessions shaped the design

Session 1’s separation of autonomy and control led to one agent choosing its next tool while the server enforces the allowed actions, the budget and the resident’s permission. The resident provides missing details and reviews the result.

Session 2’s tool and failure examples led to direct, typed tool calls and a visible trace. All three tools already belong to the same service, so direct calls cover this use case. Each comparison uses working state for the current request.
