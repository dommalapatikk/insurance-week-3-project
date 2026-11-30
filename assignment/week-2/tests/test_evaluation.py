import unittest

from insurance_evidence.domain.evaluation import (
    hit_rate_at_k,
    mean_reciprocal_rank,
    precision_at_k,
    recall_at_k,
    reciprocal_rank,
)


class EvaluationMetricTests(unittest.TestCase):
    def test_recall_at_k_counts_queries_with_any_gold_passage_in_top_k(self) -> None:
        actual = recall_at_k(
            retrieved_by_query={
                "q1": ["a", "b", "c"],
                "q2": ["x", "gold"],
                "q3": [],
            },
            gold_by_query={
                "q1": {"b"},
                "q2": {"gold"},
                "q3": {"missing"},
            },
            k=2,
        )

        self.assertEqual(actual, 2 / 3)

    def test_recall_at_k_measures_relevant_passages_retrieved(self) -> None:
        actual = recall_at_k(
            retrieved_by_query={"q1": ["a", "gold-1", "x"]},
            gold_by_query={"q1": {"gold-1", "gold-2"}},
            k=2,
        )
        self.assertEqual(actual, 0.5)

    def test_hit_rate_at_k_measures_queries_with_any_gold_passage(self) -> None:
        actual = hit_rate_at_k(
            retrieved_by_query={"q1": ["x", "gold"], "q2": ["x"]},
            gold_by_query={"q1": {"gold"}, "q2": {"gold-2"}},
            k=2,
        )
        self.assertEqual(actual, 0.5)

    def test_reciprocal_rank_uses_first_relevant_position(self) -> None:
        self.assertEqual(
            reciprocal_rank(["a", "b", "gold"], {"gold"}),
            1 / 3,
        )
        self.assertEqual(reciprocal_rank(["a", "b"], {"gold"}), 0.0)

    def test_precision_at_k_counts_relevant_retrieved_passages(self) -> None:
        actual = precision_at_k(
            retrieved_by_query={"q1": ["gold", "x", "gold-2"]},
            gold_by_query={"q1": {"gold", "gold-2"}},
            k=2,
        )
        self.assertEqual(actual, 0.5)

    def test_mean_reciprocal_rank_averages_query_ranks(self) -> None:
        actual = mean_reciprocal_rank(
            retrieved_by_query={"q1": ["gold", "x"], "q2": ["x", "gold"]},
            gold_by_query={"q1": {"gold"}, "q2": {"gold"}},
        )
        self.assertEqual(actual, 0.75)

    def test_rejects_invalid_k_and_empty_eval_set(self) -> None:
        with self.assertRaises(ValueError):
            recall_at_k({"q": ["a"]}, {"q": {"a"}}, k=0)
        with self.assertRaises(ValueError):
            recall_at_k({}, {}, k=5)


if __name__ == "__main__":
    unittest.main()
