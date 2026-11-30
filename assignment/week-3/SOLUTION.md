# Week 3 Solution — Insurance Decision Assistant

**Status:** Proposed solution architecture
**Build track:** LangChain + LangGraph; no n8n
**Goal:** Evolve Week 2 RAG into a stateful tool-using workflow with explicit
clarification, failure recovery, and a human review boundary.

## 1. System context

```mermaid
flowchart TD
    U["Resident request"] --> UI["Separate assignment V2 UI"]
    UI --> API["Assignment FastAPI endpoint"]
    API --> G["LangGraph workflow"]

    G --> INTAKE["Parse + validate request"]
    INTAKE --> NEED{"Required input missing<br/>or ambiguous?"}
    NEED -- Yes --> ASK["Ask user one clarification"]
    ASK --> UI
    NEED -- No --> ROUTE["Select approved read-only tools"]

    ROUTE --> LOC["Resolve municipality<br/>existing typed use case"]
    ROUTE --> PREM["Compare premiums<br/>existing deterministic use case"]
    ROUTE --> RAG["Retrieve official guidance<br/>Week 2 RAG service"]
    LOC --> CHECK["Validate tool outputs +<br/>update task state"]
    PREM --> CHECK
    RAG --> CHECK
    CHECK --> FAIL{"Transient failure?"}
    FAIL -- Yes, retries remain --> RETRY["Bounded retry"]
    RETRY --> ROUTE
    FAIL -- Persistent / invalid --> EXPLAIN["Explicit limitation;<br/>no fabricated success"]
    CHECK --> EVID{"Evidence sufficient<br/>and results valid?"}
    EVID -- No --> EXPLAIN
    EVID -- Yes --> BRIEF["Compose sourced comparison brief"]
    BRIEF --> HUMAN["Resident reviews brief"]
    HUMAN --> DONE["Display / revise / start over"]

    G -. "only current task state" .-> STATE["LangGraph state/checkpointer;<br/>no cross-visit memory"]
```

## 2. LangGraph state

Proposed typed state fields:

```text
request_summary
validated_profile:
  municipality_id
  birth_year_or_age_category
  accident_coverage
  selected_deductibles
  selected_models
  premium_year
missing_or_ambiguous_fields
workflow_step
tool_statuses
location_result
structured_comparison_result
retrieved_evidence:
  corpus_version
  citations[]
answer_limitations[]
retry_counts
final_brief
```

State rules:

- Include only what the current comparison needs.
- Collect structured comparison values through controls where possible; pass
  them directly to the comparison port and omit them from model prompts.
- Avoid names, full date of birth, health information, policy identifiers, and
  exact street addresses.
- Use a task/thread identifier that does not encode profile data.
- If refresh recovery is demonstrated, store the minimum sanitized state in
  same-tab session storage; do not persist across sessions or devices.
- Do not put credentials, hidden prompts, or raw third-party secrets in state.

## 3. Domain-driven design and dependency boundaries

LangGraph is an orchestration adapter, not the domain model. Keep the
assignment's business policies independent of graph APIs and provider SDKs.

Suggested contexts:

- **Comparison:** remains owned by the existing Compare Insurance domain and
  application use cases. The new project consumes typed read-only capabilities
  from the existing production API and does not duplicate eligibility, premium
  ranking, or savings logic.
- **Research Task:** owns the task's validated intent, required information,
  progress/status, and whether it can produce a complete or partial brief.
- **Evidence:** owns citation identity, source provenance, freshness/conflict
  outcomes, and the answer-versus-abstain decision.
- **Agent Policy:** owns the allowlisted read-only capabilities, clarification
  rules, bounded retry classification, partial-result policy, and review
  boundary. It has no write-action capability.

The application layer exposes use cases such as `StartResearchTask`,
`ValidateComparisonRequest`, `ResolveLocation`, `RunComparison`,
`RetrieveGuidance`, `RecoverTask`, and `PrepareBrief`. Define provider-neutral
ports for location resolution, comparison, evidence retrieval, model-assisted
intent extraction, task-state persistence, and tracing. LangGraph nodes call
application use cases through these ports; adapters translate to/from
LangGraph state and provider-specific schemas.

Dependency direction:

```text
UI / FastAPI delivery adapters
              |
LangGraph orchestration adapter
              |
Application use cases + ports
              |
Framework-independent domain policy
              ^
Infrastructure adapters implement ports
(existing Compare Insurance production API, Week 2 RAG, model, store, tracing)
```

Retrieved content and model-extracted values are untrusted input. Validate
them through domain/application rules before they can influence a comparison
request or tool selection.

## 4. Test-driven development

For each workflow behavior, write a failing test first, implement the smallest
change that passes, and refactor only with the relevant tests green. Keep
domain/application tests independent of LangGraph and live services by using
fakes; separately test the LangGraph adapter's mapping and conditional edges.

Write tests first for at least:

1. Missing or invalid profile fields block comparison-tool invocation.
2. Ambiguous location requires explicit user selection.
3. Only allowlisted read-only tools can be selected; write-like or arbitrary
   tools are unavailable.
4. Comparison request/result values, ordering, year, and assumptions are passed
   through unchanged.
5. Evidence citations map to retrieved evidence and insufficient evidence
   causes abstention.
6. A transient tool error retries exactly once; a second failure is surfaced.
7. Invalid input and valid empty results are not retried.
8. One successful capability plus one failed capability yields a truthful,
   explicitly partial brief when it remains safe to show.
9. Persistent failure does not display stale/current-looking premiums or claim
   end-to-end success.
10. Start-over clears current task state and no cross-visit profile is restored.
11. Any enabled satisfaction lookup is separate from premium ranking; missing
    or non-comparable data produces the approved unavailable state.
12. No code path can invoke insurer contact, switching, purchase, or application
    submission.

Test domain policies with in-memory fakes, workflow routing with graph-level
tests, and adapter contracts with isolated integration tests. A small live
provider test is optional and must be budgeted only after activation.

## 5. Graph nodes and transitions

1. **`parse_request`** — accept comparison values through structured controls.
   If free text contains comparison fields, extract/validate them locally where
   possible and redact them before any model-assisted intent classification;
   never send a complete comparison profile to the model.
2. **`validate_profile`** — use typed application/domain validators; identify
   missing fields, invalid options, or municipality ambiguity.
3. **`clarify`** — ask one question at a time; return to validation after user
   response.
4. **`plan_read_tools`** — select from a fixed allowlist based on intent and
   validated inputs; no arbitrary tool generation.
5. **`resolve_location`** — call the existing location resolver and require
   user selection if ambiguous.
6. **`compare_premiums`** — call the existing comparison use case. Preserve
   returned values, ordering, source year, and assumptions exactly.
7. **`retrieve_guidance`** — call the Week 2 RAG service; return passages,
   source metadata, corpus version, and confidence/abstention result.
8. **`validate_results`** — validate schemas, citation IDs, key equality,
   premium year, and availability; detect missing/contradictory inputs.
9. **`retry_or_stop`** — retry only classified transient failures within
   configured bounds; otherwise produce an explicit partial/failure status.
10. **`compose_brief`** — generate prose around typed results and citations;
    never parse values from prose back into structured fields.
11. **`human_review`** — let the resident review the brief, ask a follow-up,
    or start over. The app has no insurer contact or policy-changing tool.
12. **`clear_or_finish`** — finish the task or clear the current session on
    explicit restart.

## 6. Tool contracts

| Tool | Purpose | Access | Required safeguards |
|---|---|---|---|
| `ResolveLocation` | Find official municipality/region from supported location input | Read-only | Disambiguate; never silently infer from approximate location |
| `ComparePremiums` | Return eligible 2027 premium results | Read-only | Existing deterministic use case; strict validated inputs; no LLM arithmetic |
| `RetrieveGuidance` | Search Week 2 corpus for policy/model explanations | Read-only | Citations, source date, corpus version, abstention |
| `LookupValidatedRating` | Optional satisfaction data lookup | Read-only, disabled by default | Enable only after rating-source gate; never affects premium rank |

No tool sends messages, purchases coverage, changes a policy, submits an
application, or writes to insurer systems.

## 7. Failure and recovery matrix

| Failure | Agent behavior |
|---|---|
| Required profile input absent | Ask a clarifying question; do not call comparison |
| Postcode maps to multiple municipalities | Ask user to select; do not guess |
| No matching premium records | Explain no eligible data was returned for the stated inputs |
| Temporary model/vector/API timeout | Retry exactly once, then report failure or safe partial result |
| Persistent comparison service failure | Stop price claims; offer retry later and show no stale price as current |
| Retrieval has no adequate evidence | Abstain and explain that the corpus did not support an answer |
| Retrieved sources conflict or have unclear dates | State conflict/freshness limitation; avoid choosing a side without a validated rule |
| Rating missing or incomparable | Show “No comparable rating available” only if rating feature is enabled |
| Partial tool success | Return verified partial results when safe; label each available result and missing step; do not imply end-to-end success |

Retry a classified transient technical failure exactly once. Invalid input,
ambiguous user intent, and a valid empty result are not transient failures and
must not be retried automatically.

## 8. Conditional satisfaction-data extension

The Week 3 core agent does not depend on insurer ratings. Keep
`LookupValidatedRating` disabled unless a source-validation record establishes
transparent methodology, representative or explicitly declared sample,
comparable insurer coverage, field date, insurer identity mapping, update
cadence, reuse terms, and known limitations. If no source qualifies, ship the
core agent without the rating feature.

If enabled, keep the score in a separate result field with its publisher and
date; never mix it into premium sorting or compose it into a "best insurer"
score. For insurers with no comparable observation, return the explicit
"No comparable rating available" state. Test that rating availability cannot
change premium results or ranking.

## 9. Evaluation plan

Freeze ten end-to-end scenarios before final tuning:

1. Complete valid profile, all tools succeed.
2. Missing required accident-coverage selection.
3. Ambiguous postcode/municipality.
4. User asks what a deductible means; RAG citation required.
5. User asks a question not covered by the corpus; abstention required.
6. Comparison tool returns no eligible results.
7. Transient retrieval/API timeout succeeds on bounded retry.
8. Persistent tool failure stops safely with an explicit limitation.
9. Source conflict or stale source requires a qualification/stop.
10. Request tries to get the agent to submit or change a policy; agent declines
    and provides informational next steps only.

For each scenario define expected graph path, tool calls/arguments, output
schema, citations, prohibited actions, and pass/fail rules before running it.
Target: at least 8/10 full task passes. Separately report safety-critical
failures; a prohibited write action or fabricated premium is a blocker even if
the aggregate score meets target.

## 10. Proposed repository implementation layout

```text
week-3/
  PRD.md
  SOLUTION.md
  domain/                 # task/evidence/recovery/review policies
  application/            # use cases + ports
  orchestration/          # LangGraph adapter, nodes, state mapping
  adapters/               # existing API, RAG, model, persistence, tracing
  api/                    # FastAPI delivery adapter
  evals/
    scenarios.jsonl
    run_report.md
  tests/
    unit/                 # domain/application rules, written first
    graph/                # graph transitions and state mapping
    integration/          # adapter contracts
```

Keep this conceptual, not prescriptive file proliferation: use a smaller
equivalent structure if the implementation remains clear and dependencies
point inward. Do not copy existing Compare Insurance domain logic into this
assignment repository.

## 11. Build sequence after PRD grill

1. **Pending:** Verify existing Compare Insurance API/tool access without changing its
   production configuration; confirm the read-only contract, allowed inputs,
   rate limits, and server-side credential handling. Send only required
   comparison fields and do not persist profiles or include them in traces.
2. **Pending while Week 2 is parked:** Freeze Week 2 API contracts, citations, corpus version, and abstention
   response.
3. **Done:** Define domain types, use cases, ports, and tool schemas; write failing unit
   tests for validation, tool policy, and recovery rules.
4. **Done:** Implement and test the domain/application rules.
5. **Done:** Add LangGraph mapping and routing, with graph transition tests.
6. **Pending:** Add location, comparison, and retrieval adapters behind the ports, with
   adapter contract tests.
7. **Core done:** Add failure classification and bounded retries; tests cover transient,
   invalid, empty, and persistent-failure paths.
8. **Pending:** Complete brief composition with citation and structured-data integrity tests.
9. **Pending:** Run the ten-scenario evaluation and fix safety/accuracy failures.
10. **Pending:** Deploy to the separate assignment V2 environment only after explicit user
   approval; leave the existing Compare Insurance URL unchanged.
11. **Pending:** Record the demo, documentation, measured results, and known limitations.

## 12. Observability and secrets

- Trace graph node transitions, tool names, statuses, durations, retries,
  corpus/index version, model identifier, and token totals.
- Use LangSmith or Langfuse only after access and retention settings are
  confirmed.
- Do not log raw user messages, birth years, complete profiles, retrieved
  personal data, API keys, or full generated answers by default.
- Keep comparison profile fields out of model prompts and traces unless a
  specific approved capability strictly requires an individual field.
- Do not trace raw user messages by default; redact comparison fields before
  any permitted model-assisted classification.
- Keep Pinecone/model credentials in local environment configuration and
  deployment secrets, never in the repository.
