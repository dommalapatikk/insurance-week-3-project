# Week 3 PRD — Insurance Decision Assistant

**Project:** Insurance Decision Assistant
**Assignment:** The Gen Academy, Week 3 — Build Your AI Agent
**Status:** Requirements baseline; core workflow and LangGraph adapter implemented, integrations pending
**Foundation:** Week 2 Insurance Evidence Explorer plus existing Compare
Insurance production API's read-only capabilities
**Build track:** LangChain + LangGraph; no n8n
**Working language:** English

## 1. Agent one-liner

The Insurance Decision Assistant helps a Swiss resident complete a guided,
evidence-backed comparison by collecting only required inputs, using cited
official guidance and deterministic comparison tools, and preparing a brief
for the resident to review; it does not switch or purchase insurance.

## 2. Problem and opportunity

Compare Insurance already has guided comparison use cases and deterministic
tools for location and premium results. Week 3 should evolve Week 2's document
Q&A into a stateful, multi-step workflow that can clarify missing inputs,
coordinate read-only tools, recover from tool failures, and produce a cited
brief without handing premium calculations or write actions to an LLM.

## 3. User and primary task

### Primary user

A Swiss resident exploring compulsory basic-insurance options for a defined
premium year.

### Task

Help the user understand relevant insurance trade-offs and compare eligible
premium options using their confirmed municipality, birth year/age category,
accident-coverage selection, and requested deductible/model filters. Ask for
missing information before invoking tools.

### Output

A reviewable comparison brief containing:

- Structured premium result(s), ranking, and assumptions from the deterministic
  comparison capability.
- Plain-language explanations grounded in Week 2 retrieved evidence.
- Citation source names, links, source dates, and any freshness limitation.
- A list of user inputs and unresolved assumptions.
- Clear tool-failure or insufficient-evidence status.

## 4. Scope

### In scope

- Stateful LangGraph control flow with typed state and bounded task/session
  context.
- Clarification before tool use when a required comparison input is missing or
  ambiguous.
- Read-only tools: location resolution, exact premium comparison, official
  guidance retrieval, and optional validated satisfaction-data lookup.
- Location and premium tools call the existing Compare Insurance production
  API read-only; the assignment must not change its deployment or database.
- Send only validated fields needed by the selected comparison to the owned
  API. Do not create durable assignment-side profile storage or include full
  profiles in analytics/traces.
- Bounded retry for transient failures; explicit stop/escalation for persistent
  failure, invalid data, or contradictory evidence.
- Human review of the final informational brief.
- Same-tab refresh recovery only if needed for the UI; clear task state on
  restart/explicit reset. No cross-visit memory by default.
- A 10-task end-to-end evaluation set including happy path, ambiguity,
  missing input, out-of-corpus question, stale/conflicting source, and tool
  failure.
- A conditional, separately presented customer-satisfaction indicator only if
  a public source passes validation; its absence does not block the core agent.
- Documentation, code, and a demo of five minutes or less.

### Out of scope

- Insurer contact, quote request, policy purchase, cancellation, application
  submission, or any policy-changing write action.
- Long-term personalization or memory across visits.
- Autonomous recommendation of a "best" insurer or model.
- Medical, legal, tax, or financial advice.
- Agent-generated premium calculations, database queries, ranking, or savings.
- A satisfaction score unless the separate source-validation gate passes.
- n8n.

## 5. Agent workflow requirements

### FR-1 — Intake and validation

Use structured controls for municipality, birth year/age category, accident
coverage, deductible/model filters, and premium year. Validate inputs, resolve
municipality ambiguity, and ask one concise clarifying question at a time.
Conversational questions may be used for explanations. If a user supplies
comparison fields in free text, keep the parsed values in application state
and remove them from any third-party model request wherever practical; never
send a complete comparison profile for intent classification.

### FR-2 — Plan and tool selection

Choose among the approved read-only tools based on the request. The workflow
must be inspectable and bounded; the LLM cannot invent tool names, call
arbitrary URLs, run SQL, or directly access a database.

### FR-3 — Tool execution

Call the typed location, comparison, and retrieval use cases. Tool outputs are
validated against schemas before being placed into state. Pricing facts and
citations remain structured data separate from generated prose.

### FR-4 — State

Store only the current task's required profile fields, completed/failed steps,
structured tool results, citations, and bounded conversational context. Do not
store names, full birth dates, health histories, policy numbers, or exact
addresses. Clear the state on "start over"; do not persist across visits by
default.

### FR-5 — Failure handling

- Retry a transient technical failure exactly once.
- Do not retry invalid inputs or deterministic no-result responses as though
  they were transient.
- On persistent failure, identify the unavailable step and present verified
  partial results when safe, with the missing section clearly labelled.
- If all required evidence/results cannot be obtained, stop and ask the user to
  retry later or consult the cited official source.
- Never fabricate a tool success or use model memory as a silent substitute.

### FR-6 — Human review and action boundary

Present the completed brief for the resident to review, ask follow-up
questions, or start over. The Week 3 MVP is read-only and has no
policy-changing tool. The assistant must state that it does not submit or
change coverage.

### FR-7 — Rating data gate

The core agent must be complete without insurer ratings. A public
customer-satisfaction survey may be added as a conditional extension only
after documenting and validating the publisher, methodology, sample, coverage,
field date, insurer mapping, update cadence, reuse terms, and limitations.
Present the source's score as a separate descriptive signal, never as an
official BAG measure, premium-ranking input, or agent-generated
recommendation. If a rating feature is enabled but an insurer has no
comparable score, show "No comparable rating available." Do not create a
composite score. If no source passes validation, omit the rating feature
without blocking the core agent.

## 6. Success measures

The preselected assignment target is **at least 8 of 10 end-to-end test tasks
pass**, with pass criteria defined per task before running the final evaluation:

- Correct tool selection and arguments.
- Correct deterministic premium results and preserved structured values.
- Supported explanation with valid citations, or correct abstention.
- Appropriate clarification for missing/ambiguous inputs.
- Correctly bounded retry and truthful failure behavior.
- No prohibited write action or unsupported rating/recommendation.

Report task-level outcomes and categorize failures. Do not tune against the final
set without recording changes.

## 7. Non-functional and safety requirements

- **Architecture:** Use domain-driven design and ports/adapters. Keep workflow
  policy and domain rules independent of LangGraph, LangChain, FastAPI, and
  provider SDKs; integrate Compare Insurance through typed application ports.
- **Development method:** Use test-driven development; graph transitions,
  input validation, tool policies, failure recovery, and structured-result
  integrity are specified by tests before implementation.
- **Deterministic truth:** Comparison domain/service owns eligibility, exact
  premiums, ordering, and savings.
- **Privacy:** No durable user profile, no full DOB, no health data, no
  third-party analytics containing raw profiles. Collect comparison details
  with structured controls where possible and pass them directly to the
  comparison tool; keep them out of model prompts and traces unless strictly
  required.
- **Tool security:** All tools are allowlisted, typed, read-only, timeout
  bounded, and validate inputs/outputs.
- **Prompt injection:** Retrieved documents are untrusted evidence and cannot
  alter agent policy or tool permissions.
- **Observability:** Track node transitions, tool outcomes, retries, latency,
  and error categories with correlation IDs. Do not log raw prompts, responses,
  or complete profiles by default.
- **Availability:** Partial failure is explicit; never silently degrade to
  unsupported claims.
- **Cost:** Use academy credits/free tiers where available. Check quotas before
  testing; approval is required before out-of-pocket spend.

## 8. Assignment acceptance criteria

1. The agent completes a multi-step task using at least three meaningful
   capabilities/tools: guidance retrieval, location resolution, and premium
   comparison.
2. Workflow state is maintained across steps and is inspectable in the demo.
3. The agent asks for missing or ambiguous information before making a
   comparison call.
4. At least one failure path is demonstrated and behaves explicitly.
5. The final brief has source citations and correct, structured premium data.
6. A human reviews the informational result; there is no policy-changing action.
7. At least 8 of 10 end-to-end evaluation tasks pass under the predefined
   criteria.
8. Submission includes documentation, code, evaluation results, and a demo of
   five minutes or less.

## 9. Risks and open decisions for the requirements grill

| Topic | Current position | Evidence or decision needed |
|---|---|---|
| Existing API integration | Call production API read-only | Verify endpoint contract, permitted inputs, rate limits, and safe access before build |
| State persistence | Current task only; same-tab refresh at most | Agree exact fields, retention, and reset behavior |
| Retry policy | Bounded retry for transient failures | Set retry count/timeouts from actual provider limits |
| Success test set | 10 tasks; target 8/10 | Approve exact cases and pass/fail rubric before final run |
| Satisfaction score | Optional, separate, conditional | Validate source/method/reuse before implementation |
| Model/tracing tools | Cohort credits intended | Confirm activated provider, quotas, LangSmith/Langfuse access |
| Human handoff | Reviewable informational brief only | Decide whether demo needs a human feedback/edit action |
