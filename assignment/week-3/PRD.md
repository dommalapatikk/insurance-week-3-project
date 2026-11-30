# Week 3 product requirements

The Insurance Decision Assistant is a bring-your-own use case for The Gen Academy’s Week 3 code track. It extends Week 2 with LangGraph and a single-agent ReAct loop.

## User and job

A Swiss resident reviewing 2027 compulsory basic insurance wants to know which published offers fit a monthly budget and what a different insurance model would change about access to care. Today that means looking up the premiums and then separately checking each model’s rules.

## What the resident can do

- Enter a municipality, age inputs, accident cover and desired filters. A budget is optional. If the location is ambiguous or required information is missing, the resident answers a clarification in the current form.
- Start with a preferred insurance model. If the published search returns no offer at or below the budget, check other models once only when the resident has opted in. Preserve municipality, age, year, deductible and accident cover.
- Review ranked premiums, a plain-language explanation, cited official guidance, and any incomplete checks. The resident makes the coverage decision. All tools are read-only.

## Product and engineering requirements

| Decision | Requirement |
| --- | --- |
| Tools and data | Resolve municipality and region from the swisstopo and BAG snapshots, rank the BAG 2027 premiums, and retrieve cited guidance from the Week 2 corpus. The pricing service calculates exact comparisons. |
| Where the model decides | A single ReAct selector requests the next available action after municipality resolution. The server checks permission, runs the tools, and returns outcome flags to the model. |
| State | Store the working request and typed results for the current graph invocation. The form retains inputs for clarification. Starting over or leaving the page ends that working context. |
| Human handoff | Ask for missing details and ambiguous location choices before pricing. Get explicit permission before checking other insurance models. Present the final brief for the resident to review. |
| Recovery | Retry each transient tool failure once. Show verified partial results and identify anything unavailable. Use the standard workflow to finish when model selection fails. |
| Scope | Compare gross monthly basic-insurance premiums. The coverage decision stays with the resident. Subsidies, medical spending, insurer ratings and policy transactions are outside the comparison scope. |

## Acceptance and current status

- **Outcome quality.** Target at least 8 of 10 golden cases passing. The local ReAct setup and the public workflow each passed 10 of 10. The cases cover exact prices, preserved filters, citations, consent, and clarification. [Evaluation results](evals/README.md)
- **Failure and handoff.** Release checks cover retry, incomplete pricing, disallowed model actions, and the read-only review boundary. [Release checks](../../backend/tests/test_release_assistant.py)
- **Time to a usable comparison.** The target is under two minutes for a resident. The current reports measure API response time. A timed resident test is outstanding.
- **Deployment.** The standalone public Week 3 site serves the standard workflow. The ReAct implementation runs locally with Qwen. Hosted model access is pending Vercel account verification. [Technical walkthrough](SOLUTION.md)
