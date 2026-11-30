from __future__ import annotations

import hmac
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from insurance_evidence.adapters.local_answer import ExtractiveAnswerGenerator
from insurance_evidence.adapters.local_retriever import BM25Retriever
from insurance_evidence.adapters.openai import (
    OpenAIAnswerGenerator,
    OpenAIEmbedder,
)
from insurance_evidence.adapters.pinecone_vector_store import PineconeVectorStore
from insurance_evidence.adapters.reranker import LexicalReranker
from insurance_evidence.adapters.sqlite_vector_store import SQLiteVectorStore
from insurance_evidence.adapters.source_corpus import (
    CuratedGuidanceCorpus,
)
from insurance_evidence.application.answer_question import AnswerQuestion
from insurance_evidence.domain.chunking import SemanticChunker
from insurance_evidence.domain.models import RetrievedPassage


class Week2Question(BaseModel):
    question: str = Field(min_length=1, max_length=500)


def create_app() -> FastAPI:
    public_demo = os.getenv("ASSIGNMENT_PUBLIC_DEMO") == "1"
    demo_access_code = None if public_demo else os.getenv("DEMO_ACCESS_CODE")
    if os.getenv("VERCEL") == "1" and not public_demo and (
        demo_access_code is None or len(demo_access_code) < 32
    ):
        raise RuntimeError(
            "Vercel requires a DEMO_ACCESS_CODE of at least 32 characters"
        )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        answer_use_case, provider, resources = _create_answer_use_case(force_local=public_demo)
        app.state.answer_use_case = answer_use_case
        app.state.provider = provider
        try:
            yield
        finally:
            for resource in reversed(resources):
                resource.close()

    app = FastAPI(
        title="Insurance Evidence Explorer",
        version="0.2.0",
        description="Separate Week 2 cited insurance RAG application.",
        lifespan=lifespan,
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {
            "status": "ok",
            "provider": getattr(app.state, "provider", "not-started"),
        }

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        template = Path(__file__).with_name("week2_ui.html")
        if template.exists():
            return template.read_text(encoding="utf-8")
        return "<html><body><h1>Insurance Evidence Explorer</h1></body></html>"

    @app.post("/v1/questions")
    def answer(
        payload: Week2Question,
        access_code: str | None = Header(
            default=None,
            alias="X-Demo-Access-Code",
        ),
    ) -> dict[str, Any]:
        if demo_access_code is not None and (
            access_code is None
            or not hmac.compare_digest(access_code, demo_access_code)
        ):
            raise HTTPException(
                status_code=401,
                detail="A valid demo access code is required",
            )
        try:
            result = app.state.answer_use_case.execute(payload.question)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        evidence = [
            {
                "chunk_id": passage.chunk.chunk_id,
                "source": {
                    "title": passage.chunk.source.title,
                    "publisher": passage.chunk.source.publisher,
                    "url": passage.chunk.source.canonical_url,
                    "published_at": passage.chunk.source.published_at,
                    "fetched_at": passage.chunk.source.fetched_at,
                },
                "text": passage.chunk.text[:600],
                "score": passage.score,
            }
            for passage in result.evidence
        ]
        return {
            "status": result.status.value,
            "answer": result.answer,
            "reason": result.reason,
            "citation_ids": list(result.citation_ids),
            "evidence": evidence,
        }

    return app


def _create_answer_use_case(*, force_local: bool = False):
    backend = "local" if force_local else os.getenv(
        "WEEK2_VECTOR_BACKEND",
        "pinecone" if os.getenv("VERCEL") == "1" else "local",
    ).casefold()
    if os.getenv("VERCEL") == "1" and not force_local and backend != "pinecone":
        raise RuntimeError(
            "Vercel deployment requires WEEK2_VECTOR_BACKEND=pinecone"
        )

    resources = []
    reranker = LexicalReranker()
    if backend == "local":
        documents = CuratedGuidanceCorpus().documents()
        chunks = [
            chunk
            for document in documents
            for chunk in SemanticChunker(target_size=700).split(document)
        ]
        passages = [
            RetrievedPassage(chunk=chunk, score=1.0)
            for chunk in chunks
        ]
        retriever = RerankedRetriever(BM25Retriever(passages), reranker)
        answer_generator = ExtractiveAnswerGenerator()
        provider = "local"
    elif backend in {"pinecone", "sqlite"}:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY is required for vector retrieval")
        embedding_model = os.getenv(
            "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
        )
        embedder = OpenAIEmbedder(api_key=api_key, model=embedding_model)
        resources.append(embedder)
        if backend == "pinecone":
            pinecone_api_key = os.getenv("PINECONE_API_KEY")
            index_host = os.getenv("PINECONE_INDEX_HOST")
            if not pinecone_api_key or not index_host:
                raise RuntimeError(
                    "PINECONE_API_KEY and PINECONE_INDEX_HOST are required"
                )
            vector_store = PineconeVectorStore(
                api_key=pinecone_api_key,
                index_host=index_host,
                namespace=os.getenv(
                    "PINECONE_NAMESPACE", f"week2-{embedding_model}"
                ),
                embedder=embedder,
            )
            provider = "openai+pinecone"
        else:
            vector_store = SQLiteVectorStore(
                os.getenv(
                    "WEEK2_VECTOR_DB",
                    str(
                        Path(__file__).parents[2]
                        / ".data"
                        / f"vectors-{embedding_model}.sqlite3"
                    ),
                ),
                embedder=embedder,
            )
            provider = "openai+sqlite"
        resources.append(vector_store)
        if vector_store.count() == 0:
            raise RuntimeError(
                f"The {backend} vector index is empty; build the corpus first"
            )
        retriever = RerankedRetriever(vector_store, reranker)
        answer_generator = OpenAIAnswerGenerator(
            api_key=api_key,
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        )
        resources.append(answer_generator)
    else:
        raise RuntimeError(
            "WEEK2_VECTOR_BACKEND must be local, sqlite, or pinecone"
        )

    answer_use_case = AnswerQuestion(
        retriever=retriever,
        answer_generator=answer_generator,
        minimum_score=0.12,
        result_limit=5,
    )
    return answer_use_case, provider, resources


class RerankedRetriever:
    def __init__(self, base, reranker: LexicalReranker) -> None:
        self.base = base
        self.reranker = reranker

    def retrieve(
        self, question: str, limit: int
    ) -> list[RetrievedPassage]:
        initial = self.base.retrieve(question, limit=limit * 2)
        return self.reranker.rerank(question, initial, limit)


app = create_app()
