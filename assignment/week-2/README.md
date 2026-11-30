# Week 2 — Insurance Evidence Explorer

The implementation is a local RAG application with provider adapters. It
contains:

- validated source/document/chunk/evidence/answer domain models;
- fixed-size and heading/paragraph-based semantic chunkers;
- a corpus-building use case that embeds chunks through a typed port;
- an OpenAI embeddings adapter and persistent local SQLite cosine index;
- an OpenAI answer-generation adapter with retrieved-citation validation;
- a question-answer use case that abstains on missing/weak evidence and rejects
  citations that were not retrieved;
- standard Recall@k, HitRate@k, Precision@k, and reciprocal-rank evaluation
  metrics.
- an official-source corpus fetcher with canonical metadata and SHA-256 checksums;
- a provider-free BM25 + lexical reranking smoke pipeline;
- a 15-question frozen evaluation set;
- a FastAPI endpoint and browser UI for grounded questions and abstention.

Simple greetings receive a local reply without using OpenAI. Insurance
questions still require retrieved evidence and verified citations.

## Local development

Without `WEEK2_VECTOR_BACKEND` set to a hosted provider, the local app uses the
provider-free BM25 demo path and does not send requests to OpenAI:

```sh
PYTHONPATH=week-2/src uvicorn index:app --env-file .env
```

## Vercel deployment with Pinecone

The root `index.py` is the Vercel FastAPI entrypoint. Import this repository
into a **new Vercel project** so the existing Compare Insurance deployment is
not changed. Set these environment variables in the new Vercel project's
Settings:

The current production demo is
https://insurance-evidence-explorer.vercel.app.
It was deployed from the public repository with the Vercel CLI. GitHub
auto-deploy is not connected yet.

| Variable | Value |
|---|---|
| `WEEK2_VECTOR_BACKEND` | `pinecone` |
| `OPENAI_API_KEY` | Your secret OpenAI API key |
| `OPENAI_MODEL` | `gpt-4o-mini` |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` |
| `PINECONE_API_KEY` | Your secret Pinecone API key |
| `PINECONE_INDEX_HOST` | Host URL shown for the Pinecone index |
| `PINECONE_NAMESPACE` | `week2-text-embedding-3-small` |
| `DEMO_ACCESS_CODE` | A random secret with at least 32 characters |

The deployed question endpoint requires the demo access code in the
`X-Demo-Access-Code` request header. The browser UI prompts for it and does not
save it. This app-level gate protects OpenAI-backed requests but does not make
the deployment URL private or impose a hard billing cap; share the code only
with intended demo users. Each generated answer is capped at 256 completion
tokens to keep individual responses concise.

Create a Pinecone dense index configured for **1536 dimensions** and **cosine**
similarity. Add the same OpenAI and Pinecone settings to local `.env` only if
you want to run the one-time indexing command locally. Do not commit `.env` or
paste credentials into chat.

The index must be populated before the public app starts. The corpus stores
original, concise English summaries linked to official BAG/Priminfo pages; it
does not copy the full page text. Source reuse terms remain marked
`not_checked`. Recheck facts and source links before each release; do not add
full source text without verifying its reuse terms. To populate the index,
run this explicitly from the repository root:

```sh
PYTHONPATH=week-2/src python week-2/scripts/index_pinecone_corpus.py
```

This command sends the corpus text to OpenAI for embeddings and writes vectors
and source metadata to Pinecone; provider charges may apply. The deployed app
uses the Pinecone namespace for retrieval and OpenAI for answer generation.
Vercel's environment variables are separate from GitHub Actions Secrets; a
GitHub secret alone is not available to the running app.

The 15-question evaluation runs locally by default and makes no provider
requests:

```sh
PYTHONPATH=week-2/src python week-2/scripts/build_smoke_corpus.py
```

To explicitly run it against OpenAI, use `--provider openai`. This may make up
to 30 answer-generation requests (15 questions for each chunking strategy),
plus embedding requests, and may incur API charges:

```sh
PYTHONPATH=week-2/src python week-2/scripts/build_smoke_corpus.py --provider openai
```

## Evaluation status

The gold set now uses corpus document IDs, and retrieval hit rate is calculated
only over the 11 answerable questions. The corrected provider-free baseline is:

| Chunking | Chunks | Retrieval HitRate@5 | Status + retrieval proxy |
|---|---:|---:|---:|
| Fixed | 11 | 11/11 (100%) | 15/15 |
| Semantic | 11 | 11/11 (100%) | 15/15 |

This result is a smoke baseline, not evidence of production-quality retrieval:
the corpus has only 11 short documents, and the metric accepts any gold
document in the top five. The status column is also only a proxy, not a
judgment of answer correctness; the four unsupported questions abstain because
the local generator produces no cited draft. OpenAI-backed evaluation and
human review of answer/citation support are still required. Do not present this
baseline as submission-ready.

The RAG workflow sends only the question and retrieved evidence to OpenAI;
comparison profile data is not included. Live OpenAI embeddings, one generated
answer, and Pinecone retrieval have been verified. The full OpenAI-backed
evaluation and human answer/citation review remain pending.

From the repository root:

```sh
make check-week-2 PYTHON=/path/to/your/python
```
