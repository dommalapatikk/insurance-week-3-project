# Week 3 Assignment Handout

[Open the live evaluator site](https://insurance-week-3-project.vercel.app/) · [Start a guided comparison](https://insurance-week-3-project.vercel.app/assistant) · [View the GitHub repository](https://github.com/dommalapatikk/insurance-week-3-project)

## One line description

My agent helps Swiss residents prepare a cited review of their 2027 basic-insurance options using three read-only tools in a guided web app, with a goal of passing at least eight of ten end-to-end evaluation cases.

## Why this project makes sense

Someone comparing a renewal has to enter the right details, resolve their location, compare published prices, and interpret the options. Missing or ambiguous details can change which premiums are relevant. Week 3 brings these steps into one workflow. It asks the resident to fill a gap when needed and brings ranked prices, assumptions, and source-backed guidance together for the resident to review. [Original project brief](PRD.md)

## Use cases

| Situation | What the workflow does |
| --- | --- |
| Accident cover is missing | Asks whether to include it before querying premiums. |
| A postcode matches multiple municipalities | Shows the candidates and asks the resident to select the correct one. |
| All details are present | Returns ranked published premiums and a cited explanation in one brief. |
| A tool is temporarily unavailable | Retries once when the error is transient. If the problem persists, the brief identifies which part is unavailable and shows any verified results it can retain. |

If the workflow cannot resolve a location, it stops the comparison and reports the problem.

## Implementation

![Week 3 flowchart showing input checks, municipality resolution, official premium lookup, guidance retrieval, human review, and the clarification and tool-failure paths](assets/week-3-flow.png)

[Open the flowchart image](assets/week-3-flow.png)

The Next.js form sends the current comparison details to FastAPI. A LangGraph workflow validates the request, resolves the municipality, loads the premiums, retrieves relevant guidance, and prepares the brief. When the workflow needs clarification it pauses that run. The form keeps the fields in memory for the next submission. **Start over** clears them. [Guided form](../../frontend/features/comparison/components/guided-review.tsx) · [LangGraph workflow](../../backend/src/insurance_agent/orchestration/graph.py)

The three read-only tools resolve the location and premium region, rank matching prices from the same [BAG 2027 snapshot](https://opendata.swiss/de/dataset/health-insurance-premiums) as Week 2, and retrieve explanations from the same BAG and Priminfo summaries. The workflow keeps the returned prices and citations together in the brief. The resident reviews the result and makes any insurance decision themselves. [Tool implementation](../../backend/src/insurance_agent/adapters/assignment_tools.py)

## Evaluation and what changed

All ten local release tests passed. They cover pricing parity, missing details, ambiguous location, cited guidance, abstention, an empty result, transient and persistent failures, the published-year boundary, and human review. The two failure cases inject a tool error locally. I also verified the clarification and completed-review paths on the live site. [Release tests](../../backend/tests/test_release_assistant.py)

I reused the Week 2 comparison and guidance code, then used Codex to integrate the guided form and LangGraph workflow, test the recovery paths, and publish a separate evaluator site. The failure tests show why the brief needs to identify unavailable results. A temporary pricing failure can leave the guidance usable, and the resident needs to know which part of the review is missing.

## What reviewers can try

1. Open [Start a guided comparison](https://insurance-week-3-project.vercel.app/assistant). Choose **Use Zürich example**, then **Prepare my review**. The brief shows published premiums and a source for the default question.
2. Choose **Start over** and submit the incomplete form. The workflow asks for the municipality before continuing.
3. To try an ambiguous location, load **Use Zürich example**, change the postcode to **80**, and submit. Select a municipality from the list to continue.

## Submission materials

The submission form asks for a GitHub repository link, a project documentation Drive link, and a demo recording Drive link. The Week 3 brief asks for a live demo of five minutes or less and emphasizes error recovery and a human handoff. [Week 3 course brief](https://docs.google.com/document/d/1ixizY2Bd-FUkT6nhYPNRVbtP-LFGqUWHP9tB9HgcH6Q/edit) · [Submission form](https://forms.gle/waBYFkkf5xxmcouV9)
