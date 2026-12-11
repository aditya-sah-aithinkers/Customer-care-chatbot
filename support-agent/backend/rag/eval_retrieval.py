"""
Measure how good the search is, and pick a sensible confidence threshold.

    python rag/eval_retrieval.py
    python rag/eval_retrieval.py --top-k 4 --min-hit 0.85 --verbose

For each question in rag/eval_questions.json we know which passage SHOULD come back.
  hit@1   the right passage was ranked first
  hit@k   the right passage was somewhere in the top k
  MRR     average of 1/rank of the right passage (1.0 is perfect)
Out-of-scope questions (pasta recipes...) should come back NOT confident, so the agent
says "I'm not sure" instead of making something up.

Run this after every change to the documents, the chunking or the embedding model.
Exits with an error code if hit@k is below --min-hit, so you can use it as a check.
"""

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp_server"))

import retriever  # noqa: E402
from embedder import get_embedder  # noqa: E402


def matches(result, expected):
    return any(
        result["source"] == src and needle.lower() in result["heading"].lower()
        for src, needle in expected
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--min-hit", type=float, default=0.85)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    data = json.loads((Path(__file__).parent / "eval_questions.json").read_text(encoding="utf-8"))
    embedder = get_embedder()
    threshold = retriever.min_similarity(embedder.name)

    hit1 = hitk = 0
    reciprocal = []
    in_best, misses = [], []
    for item in data["in_scope"]:
        found = retriever.search(item["q"], top_k=args.top_k)
        rank = next((r["rank"] for r in found["results"] if matches(r, item["expected"])), None)
        hit1 += rank == 1
        hitk += rank is not None
        reciprocal.append(1 / rank if rank else 0.0)
        in_best.append(found["best_similarity"] or 0.0)
        if rank is None:
            misses.append((item["q"], found["results"][:2]))
        if args.verbose:
            print(f"  rank={rank}  sim={found['best_similarity']}  {item['q']}")

    out_best, out_confident = [], 0
    for question in data["out_of_scope"]:
        found = retriever.search(question, top_k=args.top_k)
        out_best.append(found["best_similarity"] or 0.0)
        out_confident += found["confident"]
        if args.verbose:
            print(
                f"  out-of-scope sim={found['best_similarity']} "
                f"confident={found['confident']}  {question}"
            )

    n = len(data["in_scope"])
    in_ok = sum(s >= threshold for s in in_best)
    print(f"Embedder: {embedder.name}   confidence threshold: {threshold}")
    print(f"In-scope questions: {n}")
    print(
        f"  hit@1: {hit1 / n:.0%}   hit@{args.top_k}: {hitk / n:.0%}   "
        f"MRR: {statistics.mean(reciprocal):.2f}"
    )
    print(f"  marked confident: {in_ok}/{n}")
    print(f"Out-of-scope questions: {len(out_best)}")
    print(f"  wrongly marked confident: {out_confident}/{len(out_best)}")

    p10 = sorted(in_best)[max(0, int(0.1 * n) - 1)]
    print(
        f"\nBest-similarity ranges: in-scope low end {p10:.2f}, "
        f"out-of-scope highest {max(out_best):.2f}"
    )
    if max(out_best) < p10:
        print(f"Suggested RAG_MIN_SIMILARITY: {(max(out_best) + p10) / 2:.2f}")
    else:
        print("The ranges overlap: no clean threshold exists. Improve the documents or the model.")

    if misses:
        print("\nMissed questions (right passage not in the top results):")
        for question, top in misses:
            print(f"  - {question}")
            for r in top:
                print(f"      got: {r['source']} | {r['heading']}")

    if hitk / n < args.min_hit:
        print(f"\nFAILED: hit@{args.top_k} {hitk / n:.0%} is below {args.min_hit:.0%}")
        sys.exit(1)


if __name__ == "__main__":
    main()
