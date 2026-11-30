from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from insurance_evidence.adapters.local_answer import ExtractiveAnswerGenerator
from insurance_evidence.adapters.local_retriever import BM25Retriever
from insurance_evidence.adapters.openai import (
    OpenAIAnswerGenerator,
    OpenAIEmbedder,
)
from insurance_evidence.adapters.reranker import LexicalReranker
from insurance_evidence.adapters.sqlite_vector_store import SQLiteVectorStore
from insurance_evidence.adapters.source_corpus import CuratedGuidanceCorpus
from insurance_evidence.application.answer_question import AnswerQuestion
from insurance_evidence.application.build_corpus import VectorRecord
from insurance_evidence.domain.chunking import FixedSizeChunker, SemanticChunker
from insurance_evidence.domain.models import RetrievedPassage
from dotenv import load_dotenv


class RerankedRetriever:
    def __init__(self, base, reranker: LexicalReranker) -> None:
        self.base = base
        self.reranker = reranker
        self.last_passages: list[RetrievedPassage] = []

    def retrieve(
        self, question: str, limit: int
    ) -> list[RetrievedPassage]:
        initial = self.base.retrieve(question, limit=limit * 2)
        self.last_passages = self.reranker.rerank(question, initial, limit)
        return self.last_passages


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--provider",
        choices=("local", "openai"),
        default="local",
        help="Use OpenAI only when explicitly selected.",
    )
    args = parser.parse_args()
    openai_enabled = args.provider == "openai"
    if openai_enabled:
        load_dotenv(Path(__file__).parents[2] / ".env")
        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError(
                "OPENAI_API_KEY is required for the OpenAI evaluation"
            )
    provider = "openai" if openai_enabled else "local"
    documents = CuratedGuidanceCorpus().documents()
    fixed_documents = documents
    semantic_documents = documents

    fixed_chunker = FixedSizeChunker(chunk_size=700, overlap=100)
    semantic_chunker = SemanticChunker(target_size=700)
    fixed_chunks = [
        chunk
        for document in fixed_documents
        for chunk in fixed_chunker.split(document)
    ]
    semantic_chunks = [
        chunk
        for document in semantic_documents
        for chunk in semantic_chunker.split(document)
    ]

    questions_path = Path(__file__).parents[1] / "evals" / "questions.jsonl"
    questions = [
        json.loads(line)
        for line in questions_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    reports = {}
    with TemporaryDirectory(prefix="week2-eval-") as temp_dir:
        for strategy, chunks in (
            ("fixed", fixed_chunks),
            ("semantic", semantic_chunks),
        ):
            if openai_enabled:
                embedding_model = os.getenv(
                    "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
                )
                embedder = OpenAIEmbedder(model=embedding_model)
                store = SQLiteVectorStore(
                    Path(temp_dir) / f"{strategy}.sqlite3",
                    embedder=embedder,
                )
                vectors = embedder.embed_documents(
                    [chunk.text for chunk in chunks]
                )
                store.upsert(
                    [
                        VectorRecord(chunk=chunk, vector=tuple(vector))
                        for chunk, vector in zip(chunks, vectors, strict=True)
                    ]
                )
                base_retriever = store
                answer_generator = OpenAIAnswerGenerator(
                    model=os.getenv("OPENAI_MODEL", "gpt-4o-mini")
                )
            else:
                passages = [
                    RetrievedPassage(chunk=chunk, score=1.0)
                    for chunk in chunks
                ]
                base_retriever = BM25Retriever(passages)
                answer_generator = ExtractiveAnswerGenerator()

            retriever = RerankedRetriever(
                base_retriever,
                LexicalReranker(),
            )
            answered = AnswerQuestion(
                retriever=retriever,
                answer_generator=answer_generator,
                minimum_score=0.12,
                result_limit=5,
            )
            outcomes = []
            hit_count = 0
            answerable_count = 0
            try:
                for item in questions:
                    result = answered.execute(item["question"])
                    retrieved_ids = tuple(
                        dict.fromkeys(
                            passage.chunk.document_id
                            for passage in retriever.last_passages
                        )
                    )
                    is_answerable = item["expected"] == "answered"
                    hit = (
                        bool(
                            set(retrieved_ids)
                            & set(item["gold_document_ids"])
                        )
                        if is_answerable
                        else None
                    )
                    if item["expected"] == "abstained":
                        correct = result.status.value == "abstained"
                    else:
                        correct = (
                            result.status.value == "answered" and hit is True
                        )
                    if is_answerable:
                        answerable_count += 1
                        hit_count += int(hit is True)
                    outcomes.append(
                        {
                            "id": item["id"],
                            "status": result.status.value,
                            "reason": result.reason,
                            "hit": hit,
                            "status_and_retrieval_match": correct,
                            "retrieved_document_ids": retrieved_ids,
                        }
                    )
            finally:
                for resource in (answer_generator,):
                    close = getattr(resource, "close", None)
                    if close is not None:
                        close()
                if openai_enabled:
                    store.close()
                    embedder.close()
            reports[strategy] = {
                "provider": provider,
                "embedding_model": (
                    os.getenv(
                        "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
                    )
                    if openai_enabled
                    else None
                ),
                "answer_model": (
                    os.getenv("OPENAI_MODEL", "gpt-4o-mini")
                    if openai_enabled
                    else None
                ),
                "chunk_count": len(chunks),
                "retrieval_hit_rate_at_5_answerable_only": (
                    hit_count / answerable_count if answerable_count else 0.0
                ),
                "answerable_question_count": answerable_count,
                "question_count": len(questions),
                "status_and_retrieval_match_count": sum(
                    item["status_and_retrieval_match"] for item in outcomes
                ),
                "outcomes": outcomes,
            }

    report_path = Path(__file__).parents[1] / "evals" / "smoke_report.json"
    report_path.write_text(
        json.dumps(reports, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(json.dumps(reports, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
