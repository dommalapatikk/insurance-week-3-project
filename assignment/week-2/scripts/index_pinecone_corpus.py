from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from insurance_evidence.adapters.openai import OpenAIEmbedder
from insurance_evidence.adapters.pinecone_vector_store import PineconeVectorStore
from insurance_evidence.adapters.source_corpus import CuratedGuidanceCorpus
from insurance_evidence.application.build_corpus import BuildCorpus
from insurance_evidence.domain.chunking import SemanticChunker


def main() -> int:
    project_root = Path(__file__).parents[2]
    load_dotenv(project_root / ".env")

    required = (
        "OPENAI_API_KEY",
        "PINECONE_API_KEY",
        "PINECONE_INDEX_HOST",
    )
    missing = [name for name in required if not os.getenv(name)]
    if missing:
        raise RuntimeError(
            "Missing required environment variables: " + ", ".join(missing)
        )

    embedding_model = os.getenv(
        "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
    )
    embedder = OpenAIEmbedder(model=embedding_model)
    vector_store = PineconeVectorStore(
        api_key=os.environ["PINECONE_API_KEY"],
        index_host=os.environ["PINECONE_INDEX_HOST"],
        namespace=os.getenv(
            "PINECONE_NAMESPACE", f"week2-{embedding_model}"
        ),
        embedder=embedder,
    )
    try:
        documents = CuratedGuidanceCorpus().documents()
        result = BuildCorpus(
            chunker=SemanticChunker(target_size=700),
            embedder=embedder,
            vector_index=vector_store,
        ).execute(documents)
        print(
            f"Indexed {result.chunk_count} chunks from "
            f"{result.document_count} documents in Pinecone."
        )
    finally:
        vector_store.close()
        embedder.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
