# Week 3 technical walkthrough

The Insurance Decision Assistant uses LangGraph to validate the request, resolve the municipality, and prepare a review. With a model configured, the graph runs a bounded single-agent ReAct loop after the municipality is confirmed. The public course deployment currently completes the same comparison using the standard workflow. [Assignment handout](HANDOUT.md)

![The Week 3 graph and its ReAct and standard paths](assets/week-3-flow.png)

## Control flow and data

1. The Next.js form sends the resident’s choices to the FastAPI endpoint. The graph checks required values and resolves the municipality to a premium region. A clarification ends the run before pricing and the form retains the other answers.
2. The ReAct selector receives the allowed actions and observations so far. The server verifies the selected action, runs the requested read, and sends back flags such as whether offers were found, whether the budget was met, whether wider search is allowed, and whether cited guidance was found.
3. The preferred-model search must produce a verified result before the agent can request a wider search. Widening is allowed once when the resident opted in and there is no offer at or below their budget. Only the model filter changes. If the agent read guidance earlier, a price lookup can trigger a guidance refresh to match the offer.
4. The model can select **finish review** after pricing and guidance have been attempted and any permitted wider search has run. The server builds the brief from structured results and citations. It supplies the prices, ranking and differences.

| Read-only tool | Data and role |
| --- | --- |
| Resolve municipality | swisstopo locality directory joined to BAG premium regions. Runs before the model loop. |
| Compare premiums | Packaged BAG 2027 snapshot and existing deterministic ranking. The preferred and wider search are actions on this same tool. |
| Retrieve official guidance | Uses the same 11-chunk BAG and Priminfo corpus as Ask. Ask receives a question the resident types. Guided comparison passes a predefined question based on factors such as accident cover and the lowest-priced model. |

[Source snapshots](../../data/SOURCES.md) · [Tool implementation](../../backend/src/insurance_agent/adapters/assignment_tools.py) · [Graph](../../backend/src/insurance_agent/orchestration/graph.py) · [ReAct loop](../../backend/src/insurance_agent/orchestration/react.py)

## What changes with permission

In the golden Zürich case, the local model selected `search_preferred_prices`, `search_other_models`, `retrieve_official_guidance`, then `finish_review`. The initial lookup found CHF 633.00 against a CHF 600.00 budget. The wider lookup found the CHF 535.10 HMO offer. The server selected the PRAXIS question and the result displayed the BAG explanation of the first point of contact. The resident needs the insurer’s own information to verify which practices are accepted and the product’s referral rules. With permission off, or when CHF 633.00 meets the budget, the recorded trace goes from the preferred search to guidance and finish. [Recorded local actions](evals/local-results.json)

## Working state and handoff

The graph holds the request, confirmed municipality, tool results, status and trace for one invocation. The browser form retains the current inputs for clarification and submits a new request after the resident answers. The model receives the allowed action names and outcome flags. The exact profile, budget, prices and guidance text stay in the comparison service. The resident decides whether to broaden the comparison and how to act on the displayed offers.

## Failure and completion

| Situation | How the system responds |
| --- | --- |
| Required detail is missing or location is ambiguous | Ask one question and end the run before pricing. |
| The completed search has no eligible offers | Show the empty result and any available guidance. If offers exist and all exceed the budget, show the lowest checked price with the budget miss. |
| A tool fails temporarily | Retry that call once. |
| Price or guidance stays unavailable | Show any verified information from the other tool and mark the brief incomplete. If both fail and no verified results remain, show a failure. |
| The wider search is unavailable | Keep the verified preferred price and show that the wider check is incomplete. |
| Model selection fails, requests a disallowed action, or hits the limit | Use the standard workflow to finish from completed tool results. The loop allows up to six selections within a ten-second selection window, checking the remaining time before each request. |

[Workflow rules](../../backend/src/insurance_agent/application/workflow.py) · [Release and failure tests](../../backend/tests/test_release_assistant.py)

## Evaluation and deployment

The golden set passed 10 of 10 on the local Qwen ReAct setup and 10 of 10 on the public standard workflow. Eight local cases recorded model actions. The other two stopped for clarification ahead of the model. The runner rejects a workflow fallback in any golden case expecting a ReAct trace. [Golden set and checked-in reports](evals/README.md)

The [public Week 3 page](https://insurance-week-3.vercel.app/assistant) uses the standard workflow. Two free Vercel AI Gateway model attempts returned HTTP 403. Vercel reported `customer_verification_required`, so the ReAct trace is demonstrated in the [local setup](../../README.md#run-the-react-agent-locally).
