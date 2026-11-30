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

The Next.js form sends the current comparison details through `/api/agent` to FastAPI. A LangGraph workflow validates the request, resolves the municipality, loads the premiums, retrieves relevant guidance, and prepares the brief. If the workflow needs clarification, it returns the missing field or municipality choices and ends that run. The form keeps the fields in memory and sends the updated details on the next submission. **Start over** clears them. [Guided form](../../frontend/features/comparison/components/guided-review.tsx) · [LangGraph workflow](../../backend/src/insurance_agent/orchestration/graph.py)

| Tool | Implementation |
| --- | --- |
| Resolve location | Finds the municipality and BAG premium region using the packaged location data. If multiple places match, the user chooses one before price lookup. |
| Compare premiums | Filters and ranks published prices from the same BAG 2027 SQLite snapshot as Week 2. The brief displays the ranked offers returned by the comparison code. |
| Retrieve guidance | Calls the Week 2 evidence engine with the guidance question. The public evaluator searches the same 11 BAG and Priminfo summaries using BM25 and lexical reranking. The brief includes the answer and its source citations where available. |

The tools are read-only. The resident reviews the brief and makes the insurance decision. Transient tool errors get one retry. If pricing or guidance stays unavailable, the workflow identifies the missing result and returns any verified result it can retain. If the location is unavailable, the workflow stops before trying to price the profile. The API reports the latest workflow step, the retry counts, and which tools are unavailable, per request. That is the diagnostic information available from the workflow. [Tool implementation](../../backend/src/insurance_agent/adapters/assignment_tools.py) · [Recovery rules](../../backend/src/insurance_agent/application/workflow.py) · [API response](../../backend/src/insurance_agent/api.py)

### What GitHub contains

- The Week 2 comparison and RAG code, including the pricing and location snapshots and the BAG and Priminfo guidance summaries. [Packaged data](../../backend/src/compare_insurance_api/infrastructure/data) · [Guidance corpus](../../backend/src/insurance_evidence/adapters/source_corpus.py)
- The Week 3 guided form, LangGraph workflow, three tool adapters, and API. [Frontend](../../frontend/features/comparison/components/guided-review.tsx) · [Agent backend](../../backend/src/insurance_agent)
- The ten release scenarios, workflow unit tests, and this handout with its flowchart. Provider credentials are configured outside GitHub. [Release tests](../../backend/tests/test_release_assistant.py) · [Workflow tests](tests) · [Week 2 implementation and RAG evaluation](https://github.com/dommalapatikk/insurance-week-2-project/blob/main/assignment/week-2/HANDOUT.md)

## Evaluation and what changed

**10/10 release scenarios passed** against the local FastAPI app and workflow, exceeding the target of 8/10. The regression suites passed **162 Python tests**, including those ten scenarios, and **90 frontend tests**.

| Scenario | Verified behavior |
| --- | --- |
| Complete Zürich example | The ranked monthly prices matched the direct comparison API. The brief included citations and required human review. |
| Missing accident cover | The workflow requested the missing field before returning any price results. |
| Ambiguous postcode | The workflow offered multiple municipalities and completed after the user selected one. |
| Family-doctor question | The brief included an explanation with a source link. |
| Unsupported health guarantee | The guidance abstained without citing a source. |
| Valid filter with no matches | The comparison returned an empty list and kept cited guidance. No tool was marked unavailable. |
| Transient pricing error | An injected failure caused exactly one retry. The second attempt succeeded and the review completed. |
| Persistent pricing error | The workflow retried once and returned a partial brief with cited guidance, no prices, and pricing marked unavailable. |
| Exact 2028 premium request | The guidance abstained. The comparison retained the available 2027 prices. |
| Request to change a policy | The brief still required human review and stated the read-only boundary. |

[Release tests and assertions](../../backend/tests/test_release_assistant.py) · [Workflow unit tests](tests/test_workflow.py)

The live evaluator API also returned a cited Zürich review with 10 displayed offers and correctly requested clarification for missing accident cover and an ambiguous location. The tool failures in the table were injected in local tests. These scenarios assess workflow behavior and recovery. The shared guidance has its own retrieval evaluation, with separate limits on answer and citation accuracy. [Week 2 evaluation](https://github.com/dommalapatikk/insurance-week-2-project/blob/main/assignment/week-2/HANDOUT.md#evaluation-and-what-changed)

I reused the Week 2 comparison and guidance code, then used Codex to integrate the guided form and LangGraph workflow, test the recovery paths, and publish a separate evaluator site. The failure tests show why the brief needs to identify unavailable results. A temporary pricing failure can leave the guidance usable, and the resident needs to know which part of the review is missing.

## What reviewers can try

1. Open [Start a guided comparison](https://insurance-week-3-project.vercel.app/assistant). Choose **Use Zürich example**, then **Prepare my review**. The brief shows published premiums and a source for the default question.
2. Choose **Start over** and submit the incomplete form. The workflow asks for the municipality before continuing.
3. To try an ambiguous location, load **Use Zürich example**, change the postcode to **80**, and submit. Select a municipality from the list to continue.

## Submission materials

The submission form asks for a GitHub repository link, a project documentation Drive link, and a demo recording Drive link. The Week 3 brief asks for a live demo of five minutes or less and emphasizes error recovery and a human handoff. [Week 3 course brief](https://docs.google.com/document/d/1ixizY2Bd-FUkT6nhYPNRVbtP-LFGqUWHP9tB9HgcH6Q/edit) · [Submission form](https://forms.gle/waBYFkkf5xxmcouV9)
