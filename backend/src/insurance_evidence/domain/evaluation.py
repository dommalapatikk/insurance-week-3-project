from collections.abc import Mapping, Sequence, Set


def recall_at_k(
    retrieved_by_query: Mapping[str, Sequence[str]],
    gold_by_query: Mapping[str, Set[str]],
    *,
    k: int,
) -> float:
    _validate_evaluation_set(retrieved_by_query, gold_by_query, k)

    query_recalls = [
        len(set(retrieved_by_query[query_id][:k]) & gold_by_query[query_id])
        / len(gold_by_query[query_id])
        for query_id in retrieved_by_query
    ]
    return sum(query_recalls) / len(query_recalls)


def hit_rate_at_k(
    retrieved_by_query: Mapping[str, Sequence[str]],
    gold_by_query: Mapping[str, Set[str]],
    *,
    k: int,
) -> float:
    _validate_evaluation_set(retrieved_by_query, gold_by_query, k)

    query_hits = [
        bool(set(retrieved_by_query[query_id][:k]) & gold_by_query[query_id])
        for query_id in retrieved_by_query
    ]
    return sum(query_hits) / len(query_hits)


def precision_at_k(
    retrieved_by_query: Mapping[str, Sequence[str]],
    gold_by_query: Mapping[str, Set[str]],
    *,
    k: int,
) -> float:
    _validate_evaluation_set(retrieved_by_query, gold_by_query, k)
    query_precisions = []
    for query_id, retrieved in retrieved_by_query.items():
        top_results = retrieved[:k]
        if not top_results:
            query_precisions.append(0.0)
            continue
        relevant_count = len(set(top_results) & gold_by_query[query_id])
        query_precisions.append(relevant_count / len(top_results))
    return sum(query_precisions) / len(query_precisions)


def reciprocal_rank(
    retrieved: Sequence[str], gold_passage_ids: Set[str]
) -> float:
    if not gold_passage_ids:
        raise ValueError("gold_passage_ids must not be empty")
    for rank, passage_id in enumerate(retrieved, start=1):
        if passage_id in gold_passage_ids:
            return 1 / rank
    return 0.0


def mean_reciprocal_rank(
    retrieved_by_query: Mapping[str, Sequence[str]],
    gold_by_query: Mapping[str, Set[str]],
) -> float:
    _validate_evaluation_set(retrieved_by_query, gold_by_query)

    ranks = [
        reciprocal_rank(retrieved, gold_by_query[query_id])
        for query_id, retrieved in retrieved_by_query.items()
    ]
    return sum(ranks) / len(ranks)


def _validate_evaluation_set(
    retrieved_by_query: Mapping[str, Sequence[str]],
    gold_by_query: Mapping[str, Set[str]],
    k: int | None = None,
) -> None:
    if k is not None and k <= 0:
        raise ValueError("k must be greater than zero")
    if not retrieved_by_query:
        raise ValueError("evaluation set must not be empty")
    if set(retrieved_by_query) != set(gold_by_query):
        raise ValueError("retrieved and gold query IDs must match")
    if any(not passages for passages in gold_by_query.values()):
        raise ValueError("each query must have at least one gold passage")
