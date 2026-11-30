# Week 2 PRD — Insurance Evidence Explorer

**Project:** Insurance Decision Assistant
**Assignment:** The Gen Academy, Week 2 — Build Your RAG Application
**Status:** Requirements draft; ready for a requirements grill, not implementation
**Product foundation:** Existing Compare Insurance app and public product
requirements
**Working language:** English
**Indexed source languages:** English, German, French, and Italian where
relevant sources are available
**Premium year:** 2027 for assignment examples where the source data supports it

## 1. One-liner

Insurance Evidence Explorer helps Swiss residents understand compulsory
health-insurance choices using cited official and insurer documents, alongside
exact 2027 premiums returned by the existing comparison capability; it abstains
when the evidence does not support an answer.

## 2. Problem and opportunity

The existing Compare Insurance app can compare official premiums and already
offers basic explanations. Residents may still need help understanding
deductibles, accident coverage, insurance models, switching rules, and the
trade-offs behind a lower premium. A document-grounded answer can make those
explanations verifiable without replacing the existing comparison engine or
duplicating Priminfo's official calculation.

The assignment MVP is an educational and evaluation deliverable, not a claim
that it is better than Priminfo or a substitute for an insurer's confirmation.

## 3. Users and use cases

### Primary user

A person living in Switzerland who is comparing compulsory basic health
insurance and wants to understand what the displayed options mean.

### Core use cases

1. Ask what an insurance model or deductible means and receive a concise,
   cited explanation.
2. Ask how accident coverage affects a comparison and receive a source-backed
   explanation without the system deciding legal eligibility for the user.
3. Ask about a switching rule or deadline and see its source and applicable
   date.
4. Ask how a displayed premium comparison was formed; receive the structured
   comparison result from the deterministic comparison capability, not a
   generated calculation.
5. Ask a question the corpus cannot answer and receive a clear abstention.
6. Ask a question where sources conflict or may be stale and receive a
   limitation notice rather than an invented reconciliation.

## 4. Scope

### In scope

- A separate assignment V2 experience; the existing Compare Insurance
  production site remains unchanged.
- RAG Q&A over a documented corpus of primary sources relevant to Swiss
  compulsory basic insurance and the comparison's supported 2027 plans.
- Plain-language answers with source title, publisher, publication/effective
  date when available, retrieval date, and passage-level citation.
- A visible insufficient-evidence path and a source-conflict path.
- Integration with a read-only, typed premium-comparison capability where
  access is available.
- The separate assignment V2 may call the existing Compare Insurance
  production API for location and premium results using validated, minimal
  inputs; it must not change the production deployment or database.
- Inputs sent to the owned production API are limited to the fields needed for
  the requested comparison. The assignment must not create durable profile
  storage or send full comparison profiles to analytics.
- A controlled comparison of fixed-size and semantic chunking using the same
  corpus, embeddings, questions, and retrieval settings.
- Measurement of baseline retrieval and reranked retrieval.
- A 15-question evaluation report covering answerable, ambiguous,
  multi-document, out-of-scope, stale/conflicting, and unanswerable cases.
- Documentation, code, evaluation report, and a demo of five minutes or less.

### Out of scope

- Replacing or modifying the existing Compare Insurance live product.
- Reimplementing premium calculation, eligibility, ranking, or savings logic in
  an LLM or RAG pipeline.
- Supplementary insurance, medical advice, subsidy eligibility, underwriting,
  or a total-healthcare-cost recommendation.
- Policy purchase, cancellation, insurer contact, or application submission.
- A public insurer quality ranking or a generated satisfaction score.
- A claim that the corpus includes every insurer document or is always current.
- n8n.

## 5. Corpus requirements

The initial corpus is bounded to documents directly relevant to 2027 Swiss
basic-insurance comparisons, not by an unprovable promise of including every
page:

- BAG/FOPH and Priminfo primary material on basic-insurance premiums, models,
  deductibles, accident cover, and switching rules.
- Relevant ch.ch public guidance.
- Official insurer documents that explain the basic-insurance products/models
  represented in the existing 2027 premium dataset, where publication terms
  permit use.
- Existing project source data may support structured comparisons, but it is
  not treated as prose evidence for policy explanations.

Index relevant primary sources in their original English, German, French, or
Italian language where available; answer in English for the MVP and cite the
original source. Do not silently translate source quotations as if they were
the original.

Each ingested document must retain publisher, canonical URL, title, source
language, document type, publication/effective date if known, fetch date,
checksum, licence/terms status, and premium year or validity period when
applicable. Raw downloaded files are immutable. Unknown dates and unresolved
reuse rights are marked explicitly and excluded from public-facing claims.

The collection must not claim completeness. The source manifest defines what
was actually included and the limits of coverage.

When sources differ, prefer current BAG/Priminfo or applicable legal text for
general rules, use ch.ch as supporting explanation, and use insurer documents
for that insurer's product specifics. Surface unresolved conflicts and dates;
do not silently select a preferred answer.

## 6. Functional requirements

### FR-1 — Ingestion and provenance

The system can ingest supported HTML, PDF, and text sources, clean navigation
and boilerplate without removing meaningful headings, and retain citation
metadata through chunking and retrieval.

### FR-2 — Retrieval

The system retrieves relevant passages using a declared vector retrieval
configuration. Exact terms such as model names, deductible amounts, and
official terms must remain retrievable. Retrieval settings and corpus version
are recorded for evaluation reproducibility.

### FR-3 — Grounded answer

Answers must use retrieved evidence, cite the supporting sources, distinguish
source facts from user assumptions, and avoid unsupported legal conclusions.
The model must not introduce a factual assertion without evidence or a clear
qualification.

### FR-4 — Abstention and conflict

When retrieved evidence is missing, below the configured evidence threshold,
out of scope, stale, or contradictory, the system must state the limitation,
show available relevant sources if useful, and avoid a success-shaped answer.

### FR-5 — Premium boundary

Exact premium figures, eligibility, ranking, and savings are displayed from
typed responses supplied by the existing deterministic comparison use case.
The assignment calls the existing production API read-only for those results.
The model cannot perform premium arithmetic, create database queries, or
rewrite structured comparison values. If the production endpoint cannot be
used safely, pause integration and return for a decision rather than silently
substituting mock or generated prices.

### FR-6 — Evaluation

Provide a 15-question test set with expected answerability, gold source/passages,
expected key facts, and expected abstention behavior. Report retrieval metrics
and answer-grounding results separately. Compare fixed-size and semantic
chunking, then compare the selected configuration before and after reranking.

### FR-7 — Rating research gate

Satisfaction information is not part of the initial Week 2 acceptance scope.
Research may identify candidate public surveys. No score may be displayed until
the source's methodology, sample, coverage, recency, insurer identity mapping,
reuse terms, and presentation risks are reviewed and approved.

## 7. Non-functional requirements

- **Architecture:** Keep domain policy independent of FastAPI, LangChain,
  Pinecone, and model-provider SDKs. Application use cases depend on ports;
  infrastructure adapters implement those ports.
- **Development method:** Use test-driven development for parsing,
  chunk/provenance behavior, retrieval, citation validation, abstention,
  evaluation metrics, and comparison integration.
- **Traceability:** Every user-facing factual explanation has at least one
  inspectable source citation.
- **Privacy:** Do not require a name, account, health history, policy number, or
  exact street address. Avoid sending raw profile details to third-party
  analytics. Collect comparison fields through structured controls where
  possible and pass them directly to the owned comparison API; keep comparison
  profile data out of model prompts and traces unless strictly required.
- **Security:** Provider credentials remain server-side. Validate uploads and
  source URLs; defend against prompt injection in source documents by treating
  retrieved text as untrusted evidence, not instructions.
- **Reliability:** Model, vector-store, and comparison-service failures are
  surfaced clearly; no silent or fabricated fallback.
- **Freshness:** Show source date and retrieval/index date. Do not present
  previous-year data as current.
- **Accessibility:** Keyboard-operable interface, readable citations, and
  error states not communicated by colour alone.
- **Cost:** Use activated academy credits/free tiers where available. Confirm
  quotas and expiration before use; obtain approval before out-of-pocket spend.

## 8. Success measures

The assignment requires evaluation, not only a live demo. Report:

- Recall@k and reciprocal rank for the gold passages.
- HitRate@5: proportion of test questions with at least one gold passage in
  the top five results.
- Precision@k or another declared measure of irrelevant retrieval.
- Citation support rate and key-fact correctness for generated answers.
- Correct abstention rate on questions the corpus cannot answer.
- Chunking and reranking comparison on identical questions and settings.
- Failure analysis by cause: source coverage, extraction, chunk boundary,
  retrieval, reranking, model grounding, freshness, or integration.

Initial retrieval target: HitRate@5 of at least 12 of 15 questions (80%).
Report standard Recall@k (fraction of gold passages retrieved) separately from
HitRate@5 (questions with any gold passage retrieved). Report answer
correctness, citation support, and abstention separately; this target does not
replace those measures. Record the actual result even if the target is missed.

Declare all other thresholds in the evaluation report before final scoring. Do
not tune the test set after seeing final results without recording the change.

## 9. Assignment acceptance criteria

1. A user can ask questions against the documented corpus and receive grounded,
   cited answers.
2. An unanswerable question triggers explicit abstention rather than a guess.
3. Exact prices and rankings, when shown, are sourced from the deterministic
   comparison capability and are not generated by the model.
4. The source manifest and corpus version are inspectable.
5. Fixed-size and semantic chunking are evaluated on the same 15 questions.
6. Reranking impact is measured against a stated baseline.
7. The report includes scores, failure analysis, and limitations.
8. The submission includes a working app, code, project documentation, and a
   demo of five minutes or less.

## 10. Risks and open decisions for the requirements grill

| Topic | Current position | Evidence or decision needed |
|---|---|---|
| Source rights | No insurer document is ingested until reuse terms are checked | Review terms per source and keep source links/provenance |
| Complete source coverage | No completeness claim | Approve the bounded source manifest and document gaps |
| Satisfaction data | Not accepted as a Week 2 score | Validate a candidate survey independently before any display |
| Comparison API access | Existing production API, read-only | Verify endpoint, permitted inputs, rate limits, and safe access before build |
| Model provider | Cohort credits intended; only Pinecone activation confirmed | Choose/activate model service and verify quotas |
| Success thresholds | Metrics specified; thresholds not yet fixed | Set target values before scoring the final test set |
| Supported languages | English MVP | Confirm language of source documents and handling of non-English sources |
