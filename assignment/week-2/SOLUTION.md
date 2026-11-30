# Week 2 Solution — Insurance Evidence Explorer

**Status:** Proposed solution architecture
**Build track:** Code; no n8n
**Goal:** Deliver the RAG foundation, demonstrate retrieval experiments, and
produce the Week 2 submission package.

## 1. System context

The assignment is a separate V2 experience. The existing Compare Insurance
application remains the source of deterministic premium comparisons and is not
modified by this repository's deployment.

```mermaid
flowchart LR
    U["Swiss resident"] --> UI["Assignment V2 web UI"]
    UI --> API["Assignment API"]
    API --> RAG["RAG answer service"]
    RAG --> RET["Retriever"]
    RET --> VDB["Pinecone vector index"]
    RAG --> LLM["Activated cohort model provider"]
    API --> CI["Existing Compare Insurance<br/>typed read-only comparison capability"]
    API --> RESP["Typed answer + citations +<br/>comparison payload + limitations"]
    RAG --> RESP
    CI --> RESP
    RESP --> UI

    subgraph Offline["Offline source ingestion and evaluation"]
        SRC["BAG / Priminfo / ch.ch /<br/>eligible insurer documents"]
        MAN["Source manifest + rights +<br/>date + checksum"]
        CLEAN["Parse, clean, normalize"]
        CHUNK["Fixed and semantic chunk branches"]
        EMB["Embeddings"]
        GOLD["15-question gold evaluation set"]
        SRC --> MAN --> CLEAN --> CHUNK --> EMB --> VDB
        GOLD --> EVAL["Retrieval, grounding,<br/>abstention, and reranking report"]
        RET --> EVAL
    end
```

## 2. Components and responsibilities

### Domain-driven design boundaries

Keep assignment logic aligned with the existing Compare Insurance
domain-driven-design and ports-and-adapters architecture. The Week 2 domain
must not import FastAPI, LangChain, Pinecone, embedding-provider, or model-SDK
types.

Suggested cohesive contexts and responsibilities:

- **Source Catalog:** source identity, publisher, dates, reuse status,
  provenance, and corpus-version rules.
- **Knowledge Retrieval:** document sections/chunks, retrieval request/result,
  evidence relevance, and citation identity.
- **Answering Policy:** evidence sufficiency, source conflict/freshness
  decisions, and the abstain/answer outcome. The LLM generates wording only
  after this policy approves the evidence.
- **Evaluation:** gold passages, chunking-strategy runs, ranking metrics,
  citation support, and failure categories.
- **Premium Comparison:** remains owned by the existing Compare Insurance
  domain/application use case. Week 2 calls a typed read-only port; it does not
  copy comparison rules or introduce a second premium domain model.

The application layer coordinates use cases such as `IngestSource`,
`BuildCorpusVersion`, `AnswerQuestion`, `GetComparison`, and
`EvaluateRetrieval`. Ports describe capabilities such as source storage,
document parsing, embedding, vector retrieval, reranking, answer generation,
and read-only comparison. Infrastructure adapters implement those ports using
LangChain, Pinecone, the chosen model provider, and the existing comparison
API. FastAPI and the UI are outer delivery adapters.

Domain objects and typed application results should own source provenance and
citation identity. Provider-specific objects are mapped at the adapter
boundary; they must not leak into domain rules or public API contracts.

### Web UI

- Separate assignment site, preferably on an independently configured Vercel
  project.
- Question input, answer, citation links, source dates, and explicit abstention
  presentation.
- Premium results are rendered from a typed API payload; generated prose never
  supplies premium labels or values.

### Assignment API

- Python/FastAPI boundary for validated request and response schemas.
- Routes questions to RAG and, only when needed, the existing comparison
  capability.
- Keeps model and Pinecone credentials server-side.
- Returns separate fields for answer text, citations, confidence/abstention
  status, corpus version, and structured comparison data.
- Sends structured comparison inputs directly to the comparison adapter; do
  not include the full profile in model prompts, traces, or analytics.

### Ingestion pipeline

- Maintains a versioned source manifest before downloading/parsing.
- Checks reuse terms; records source URL, date, publisher, checksum, and parser
  version.
- Parses HTML/PDF/text, removes boilerplate, and preserves section context.
- Creates two comparable chunk sets: fixed-size and semantic.
- Embeds and indexes with explicit metadata filters including source, year,
  language, and corpus version.
- Does not silently replace a validated index; builds a new version and
  promotes it only after validation.

### Retrieval and generation

- Start with Pinecone dense retrieval (activated service); exact keyword/hybrid
  retrieval can be added if evaluation proves a material need.
- Use one activated model provider selected after access/quota verification.
- Rerank retrieved passages for the measured experiment; retain the reranker
  configuration and baseline.
- Prompt requires evidence-linked claims and abstention on missing/conflicting
  support.
- Retrieved source text is untrusted data and cannot override system
  instructions.

### Comparison integration

- Call the existing Compare Insurance production API through a controlled,
  read-only adapter, using validated minimal inputs. Do not change its
  deployment or database.
- Send only the fields required by the existing API for the requested
  comparison. Do not persist the profile in the assignment service or include
  it in analytics/traces.
- Keep any API credentials server-side. If the endpoint cannot be used safely
  or its contract is unclear, stop and ask for a decision; do not silently
  substitute mock or generated premiums.
- Never let the model query the premium database or calculate premiums.

## 3. Test-driven development

Use the red-green-refactor cycle for each behavior: add a focused failing test,
implement the smallest domain/application behavior that passes, then refactor
while keeping the full relevant suite green. Tests for domain and application
rules use in-memory fakes; provider, vector-store, and HTTP adapter tests are
separate and do not require live credentials by default.

Write tests first for at least:

1. Source metadata and corpus-version rules reject missing citation identity,
   unresolved reuse status, or invalid year metadata where required.
2. Parsing preserves headings and source locations and reports empty or
   malformed extraction explicitly.
3. Fixed-size and semantic chunk strategies preserve parent-document and
   citation metadata.
4. Retrieval results cannot cite a source/chunk outside the retrieved result
   set.
5. Insufficient, stale, or contradictory evidence produces an abstention or
   limitation result, not a generated answer.
6. Evaluation metrics produce hand-checked Recall@k, reciprocal rank, and
   citation-support values, including empty-result behavior.
7. Structured comparison data passes through unchanged; no language-model
   output can alter a premium, rank, source year, or assumption.
8. Adapter failures are surfaced using typed error outcomes and are not
   converted into success-shaped defaults.

Use integration tests with provider fakes or recorded fixtures for adapter
contracts, then run a small explicitly budgeted live smoke test only after
service activation and approval.

## 4. Ingestion flow

1. Curate the approved source manifest and validate each source's relevance and
   reuse terms.
2. Download immutable raw source copies and calculate checksums.
3. Parse content and retain heading hierarchy, URLs, source dates, and
   publisher metadata.
4. Clean navigation/boilerplate; manually inspect representative extracted
   pages and PDFs.
5. Create fixed-size and semantic chunks from the same cleaned document set.
6. Embed both branches with the same model and index them separately or with a
   required chunking-strategy metadata field.
7. Run ingestion validation: missing/duplicate documents, empty extraction,
   missing citation metadata, wrong year, malformed records.
8. Publish a corpus manifest and index version only after checks pass.

## 5. Query flow

1. Validate the user question and detect any request for exact comparison
   values.
2. If exact prices/rankings are requested, call the typed comparison service
   with validated inputs; do not ask the language model to calculate them.
3. Retrieve candidate evidence for explanation questions.
4. Apply the experiment's reranker configuration, if enabled.
5. Check evidence coverage, freshness, and conflict indicators.
6. Generate a concise answer using only the selected evidence.
7. Validate citation IDs against retrieved source IDs and ensure the structured
   premium payload is unchanged.
8. If evidence is inadequate, return a typed abstention/limitation response.
9. Log privacy-safe operational metadata only: correlation ID, latency,
   retrieval/index version, model identifier, error class, and token totals.
   Never log the comparison profile or include it in model prompts unless a
   specific user-approved capability strictly requires a field.

## 6. Evaluation design

Create a frozen 15-question set before final tuning:

- 4 direct single-source questions.
- 3 exact-term questions (model, deductible, accident cover, or terminology).
- 3 questions requiring multiple passages/documents.
- 2 ambiguous questions requiring clarification or qualification.
- 2 questions absent from the corpus, requiring abstention.
- 1 stale/conflicting-source case requiring a limitation.

For each question store expected answerability, gold source passages, expected
facts, required citations, and expected abstention/clarification behavior.

Run the same set across:

1. Fixed-size chunks, initial retrieval.
2. Semantic chunks, initial retrieval.
3. The selected chunk configuration with reranking.

Record standard Recall@k (gold passages retrieved / total gold passages),
HitRate@5 (questions with at least one gold passage in the top five),
Precision@k (or declared alternative), reciprocal rank, citation support
rate, factual correctness, and correct abstention rate. Report per-question
outcomes and failure categories, not only aggregate averages.

## 7. Proposed repository implementation layout

```text
week-2/
  PRD.md
  SOLUTION.md
  data/
    README.md
  src/insurance_evidence/
    domain/
      models.py
      chunking.py
      evaluation.py
    application/
      ports.py
      build_corpus.py
      answer_question.py
    adapters/            # provider integrations added after activation
  tests/
    test_build_corpus.py
    test_chunking.py
    test_answer_question.py
    test_evaluation.py
    test_domain_models.py
    unit/
    integration/
  evals/                # fixed 15-question set and measured report
api/                    # FastAPI delivery adapter, after model selection
```

The implemented Python core currently covers framework-independent domain
types, chunking, retrieval evaluation metrics, and application use cases with
ports. Its 23 unit tests run without live services. The LangChain/Pinecone/model
adapters and API are not implemented yet; they require a confirmed provider
choice and credentials. Keep dependency
direction inward: domain → no outer framework; application → domain and ports;
adapters → implement ports; API/UI → invoke application use cases.

## 8. Cohort tool selection and activation

| Need | Proposed tool | Status / gate |
|---|---|---|
| Vector index | Pinecone | `insurance-evidence-week2` is populated with 11 chunks; deployed retrieval verified |
| Embeddings + generation | OpenAI | Corpus embeddings and one deployed answer verified; full evaluation remains pending |
| Retrieval/reranking | LangChain components plus an evaluated reranker | Choose after checking provider availability and retrieval needs |
| Tracing/evaluation | LangSmith or Langfuse | Optional; verify activation and redact sensitive inputs |
| Web source discovery | Tavily | Optional for research only; not a substitute for a reviewed corpus |
| Persistent memory | None | Not needed for Week 2 |

Never paste a key or redemption code into chat or commit it. Store keys in
local/server environment configuration and deployment secrets.

## 9. Week 2 submission checklist

- [ ] Working assignment V2 Q&A experience.
- [ ] Source manifest with provenance and rights notes.
- [ ] Reproducible ingestion/indexing instructions.
- [ ] Fixed-size versus semantic chunking comparison.
- [ ] Reranking impact analysis.
- [ ] 15-question evaluation report with retrieval scores and failure analysis.
- [ ] Project documentation: corpus, prompts, iterations, learnings, limitations.
- [ ] Demo recording of five minutes or less.
- [x] Separate deployment at https://insurance-evidence-explorer.vercel.app; health and one cited question checked without changing existing production.
- [ ] No secrets, unsupported ratings, unverified claims, or sensitive profiles in
      public artifacts.
