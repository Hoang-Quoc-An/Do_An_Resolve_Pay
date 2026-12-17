"""Resolve Pay policy benchmark. Run from the repository root.

Default: run the customer policy service, saving each result. --retrieval-only
runs the same scope checks and search without generation. --report reads the CSV
without calling the service. Mark answer_ok and (for policy questions) citation_ok
with 1 or 0 after reading the answer. Blank means pending, never a partial credit.
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path
from statistics import mean
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.services import llm_provider, rag_service  # noqa: E402

CORPUS = ROOT / "data/corpus/rag_eval_40.json"
FIELDS = ["id", "group", "question", "expected_clause", "expected_answer",
          "top1", "top2", "top3", "hit_at_3", "citations", "answer", "source", "seconds",
          "error", "answer_ok", "citation_ok", "notes"]


def load_cases():
    cases = json.loads(CORPUS.read_text(encoding="utf-8"))
    if (len(cases) != 40 or len({c["id"] for c in cases}) != 40
            or len({c["question"] for c in cases}) != 40
            or sum(bool(c["expected_clause"]) for c in cases) != 30):
        raise ValueError("Invalid benchmark corpus")
    return cases


def measure(case, retrieval_only):
    row = dict.fromkeys(FIELDS, "")
    row.update(case)
    row["expected_clause"] = case["expected_clause"] or ""
    search = rag_service.hybrid_search_policy_chunks
    generate = llm_provider.invoke_chat
    chunks = []
    row["source"] = "guardrail"

    def capture(*args, **kwargs):
        results = search(*args, **kwargs)
        chunks.extend(results[:3])
        return results

    def invoke(*args, **kwargs):
        if retrieval_only:
            return "retrieval-only"
        row["source"] = "fallback"
        try:
            text = generate(*args, **kwargs)
        except Exception as exc:
            row["error"] = type(exc.__cause__ or exc).__name__
            raise
        row["source"] = "llm"
        return text

    with patch.object(rag_service, "hybrid_search_policy_chunks", capture), patch.object(
        llm_provider, "invoke_chat", invoke
    ):
        start = perf_counter()
        try:
            result = rag_service.query_policy_chat(case["question"], audience="customer",
                                                   allow_ticket_lookup=False)
            if not retrieval_only:
                row["answer"] = result["answer"]
                row["citations"] = json.dumps(result.get("citations", []), ensure_ascii=False)
        except Exception as exc:
            row.update(source="error", error=type(exc).__name__)
        elapsed = perf_counter() - start
    if retrieval_only and not row["error"]:
        row["source"] = "retrieval_only"
    if not retrieval_only:
        row["seconds"] = f"{elapsed:.6f}"
    codes = [c.get("clause_code") or "" for c in chunks]
    for i, code in enumerate(codes, 1):
        row[f"top{i}"] = code
    if row["expected_clause"]:
        row["hit_at_3"] = str(int(row["expected_clause"] in codes))
    return row


def report(rows, retrieval_only):
    policy = [r for r in rows if r["expected_clause"]]
    print(f"Recorded: {len(rows)}/40")

    def score(name, subset, field, total):
        values = [r[field].strip() for r in subset if r[field].strip()]
        if any(v not in ("0", "1") for v in values):
            raise ValueError(f"{field} must be 0, 1 or blank")
        hits = values.count("1")
        if len(values) == total:
            print(f"{name}: {hits}/{total} ({hits / total:.2%})")
        else:
            print(f"{name}: {len(values)}/{total} scored, pending {total-len(values)}")

    score("Hit@3", policy, "hit_at_3", 30)
    if retrieval_only:
        return
    score("Answer accuracy", policy, "answer_ok", 30)
    score("Citation accuracy", policy, "citation_ok", 30)
    for group in ("thieu_thong_tin", "ngoai_pham_vi"):
        score(group, [r for r in rows if r["group"] == group], "answer_ok", 5)
    score("Insufficient or out of scope", [r for r in rows if not r["expected_clause"]], "answer_ok", 10)
    for source in ("llm", "guardrail", "fallback", "error"):
        print(f"{source}: {sum(r['source'] == source for r in rows)}")
    times = sorted(float(r["seconds"].replace(",", ".")) for r in rows if r["source"] != "error")
    if times:
        print(f"Service responses including guardrail/fallback (n={len(times)}): "
              f"mean={mean(times):.3f}s, p95={times[math.ceil(.95*len(times))-1]:.3f}s")
    print("Review answer_ok and citation_ok in CSV (1=yes, 0=no, blank=pending), then use --report.")


def run_ragas_evaluation():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--retrieval-only", action="store_true")
    cli.add_argument("--report", action="store_true")
    cli.add_argument("--output", type=Path, help="Use a new CSV path for a separate run")
    args = cli.parse_args()
    cases = load_cases()
    name = "rag_40_retrieval.csv" if args.retrieval_only else "rag_40.csv"
    path = args.output or ROOT / "eval/results" / name
    print(f"CSV: {path}")
    rows = []
    if path.exists() and path.stat().st_size:
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        by_id = {c["id"]: c for c in cases}
        seen = set()
        for r in rows:
            c = by_id.get(r["id"])
            if (not c or r["id"] in seen or any(r[k] != (v or "") for k, v in c.items())
                    or (not r["seconds"]) != args.retrieval_only):
                cli.error("Incompatible CSV. Check mode or use --output with a new filename.")
            seen.add(r["id"])
    if not args.report:
        path.parent.mkdir(parents=True, exist_ok=True)
        done = {r["id"] for r in rows}
        with path.open("a", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=FIELDS)
            if not f.tell():
                writer.writeheader()
            for c in cases:
                if c["id"] in done:
                    continue
                row = measure(c, args.retrieval_only)
                writer.writerow(row)
                f.flush()
                rows.append(row)
                print(c["id"], row["source"], row["hit_at_3"], row["error"], flush=True)
    elif not rows:
        cli.error("No results to report")
    report(rows, args.retrieval_only)


if __name__ == "__main__":
    run_ragas_evaluation()
