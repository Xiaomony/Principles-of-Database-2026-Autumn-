"""Evaluate recommendation scores with Pairwise Accuracy on test_set.csv."""

import csv
import math
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

import psycopg
from core import config
from recommend_movies import recommend_movies

FACTORS = ((1.0, 0.5), (0.75, 0.5), (1.0, 1.0))
ALL_CANDIDATES_LIMIT = 100_000
TEST_SET_PATH = Path(__file__).resolve().parent / "sql" / "test_set.csv"


def load_test_set() -> dict[int, dict[bool, list[int]]]:
    grouped: dict[int, dict[bool, list[int]]] = defaultdict(
        lambda: {True: [], False: []}
    )
    with TEST_SET_PATH.open(newline="", encoding="utf-8") as test_file:
        for row in csv.DictReader(test_file):
            user_id = int(row["user_id"])
            value = row["relevant"].strip().lower()
            if value not in {"0", "1", "false", "true"}:
                raise ValueError(f"Invalid relevant value {value!r} in test set")
            relevant = value in {"1", "true"}
            grouped[user_id][relevant].append(int(row["movie_id"]))

    if not grouped:
        raise ValueError(f"No test rows found in {TEST_SET_PATH}")

    for user_id, labels in grouped.items():
        if len(labels[True]) != 20 or len(labels[False]) != 20:
            raise ValueError(
                f"User {user_id} needs exactly 20 relevant and 20 irrelevant "
                f"items; found {len(labels[True])} and {len(labels[False])}"
            )
        if set(labels[True]) & set(labels[False]):
            raise ValueError(f"User {user_id} has items in both test labels")

    return dict(grouped)


def pairwise_counts(
    relevant_scores: list[float], irrelevant_scores: list[float]
) -> tuple[int, int, int]:
    wins = ties = losses = 0
    for relevant_score in relevant_scores:
        for irrelevant_score in irrelevant_scores:
            if math.isclose(
                relevant_score, irrelevant_score, rel_tol=1e-12, abs_tol=1e-12
            ):
                ties += 1
            elif relevant_score > irrelevant_score:
                wins += 1
            else:
                losses += 1
    return wins, ties, losses


def main() -> None:
    test_set = load_test_set()

    with psycopg.connect(config.PSYCOPG_CONNECTION_INFO) as con, con.cursor() as cur:
        for pos_factor, neg_factor in FACTORS:
            print(f"Factors (pos_factor={pos_factor}, neg_factor={neg_factor})")
            accuracies: list[Decimal] = []

            for user_id, labels in sorted(test_set.items()):
                recommendations = recommend_movies(
                    cur,
                    user_id,
                    pos_weight=pos_factor,
                    neg_weight=neg_factor,
                    limit=ALL_CANDIDATES_LIMIT,
                )
                scores = {int(row[0]): float(row[6]) for row in recommendations}

                test_ids = labels[True] + labels[False]
                missing = sorted(set(test_ids) - scores.keys())
                if missing:
                    raise ValueError(
                        f"User {user_id} has test movies that are not eligible "
                        f"recommendation candidates: {missing[:10]}"
                    )

                wins, ties, losses = pairwise_counts(
                    [scores[mid] for mid in labels[True]],
                    [scores[mid] for mid in labels[False]],
                )
                pair_count = len(labels[True]) * len(labels[False])
                accuracy = Decimal(2 * wins + ties) / Decimal(2 * pair_count)
                accuracies.append(accuracy)
                print(
                    f"  user {user_id}: PA={accuracy:.4f} "
                    f"(W/T/L={wins}/{ties}/{losses}, pairs={pair_count})"
                )

            macro_pa = sum(accuracies, Decimal(0)) / len(accuracies)
            print(f"  macro PA={macro_pa:.4f}\n")


if __name__ == "__main__":
    main()
