# Week 2 Evaluation

The frozen set contains 15 questions in `questions.jsonl`.

## Local smoke baseline

The provider-free BM25 baseline uses 11 authored summaries that cite current
BAG/Priminfo pages. Source reuse terms are marked `not_checked`; the corpus
does not copy full page text.

| Chunking | Chunks | HitRate@5 | Correct outcomes |
|---|---:|---:|---:|
| Fixed | 11 | 11/11 (100%) | 15/15 status + retrieval proxy |
| Semantic | 11 | 11/11 (100%) | 15/15 status + retrieval proxy |

This is not a quality claim: there are only 11 short documents, and HitRate@5
counts a hit if any expected document appears in the top five. The four
unsupported questions are abstained because the local generator returns no
cited draft; the status proxy does not assess the refusal reason or answer
correctness. OpenAI-backed evaluation, review of citation support, and further
failure analysis remain necessary. Unsupported advice and unsupported
2028-premium questions must remain abstentions.
