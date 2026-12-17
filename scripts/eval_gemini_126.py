"""Evaluate Gemini category and reason_code on 126 complaints. Resume by default."""
import argparse
import csv
import hashlib
import inspect
import json
import os
import sys
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from src.config import get_settings
from src.services.assistant_service import STANDARD_CATEGORIES, _call_llm
from src.services.intake_schema_service import _category_entry
from src.services.llm_provider import invoke_chat

CORPUS = ROOT / "data/corpus/r1_nlu_corpus.json"
FIELDS = ["case_id", "model", "text", "expected", "predicted", "correct",
          "expected_reason_code", "predicted_reason_code", "reason_correct"]


def codebook():
    lines = ["Với mỗi category sau, chỉ chọn một reason_code tương ứng trong danh sách:"]
    for group in sorted(STANDARD_CATEGORIES):
        codes = _category_entry(group)["reason_codes"]
        lines.append(group + ": " + ", ".join(f"{c['value']} ({c['label']})" for c in codes))
    return "\n".join(lines) + "\n\n"


def summary(cases, done):
    scored = [c for c in cases if c["case_id"] in done]
    if not scored:
        return
    if len(scored) < len(cases):
        print(f"Partial results only: {len(scored)}/{len(cases)}")
    for index, field, title in [(0, "expected_category", "Category"), (1, "expected_reason_code", "Reason Code")]:
        hits = [c for c in scored if done[c["case_id"]][index] == c[field]]
        print(f"{title} Accuracy: {len(hits)}/{len(scored)} ({len(hits) / len(scored):.2%})")
        for group in dict.fromkeys(c["expected_category"] for c in scored):
            n = sum(c["expected_category"] == group for c in scored)
            k = sum(c["expected_category"] == group for c in hits)
            print(f"  {group}: {k}/{n} ({k/n:.2%})")


def evaluate(cases, predict, model, output):
    ids = [c["case_id"] for c in cases]
    if len(ids) != 126 or len(set(ids)) != 126:
        raise ValueError("Expected 126 unique case IDs")
    done = {}
    by_id = {c["case_id"]: c for c in cases}
    if output.exists():
        with output.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != FIELDS:
                raise ValueError("Incompatible checkpoint. Use --fresh")
            for row in reader:
                key = row["case_id"]
                if (row["model"] != model or key not in by_id or key in done
                        or not row["predicted"] or not row["predicted_reason_code"]
                        or row["text"] != by_id[key]["text"]):
                    raise ValueError("Invalid checkpoint. Use --fresh")
                done[key] = (row["predicted"], row["predicted_reason_code"])
    print(f"Model: {model} | CSV: {output} | Cached: {len(done)}")
    failures = 0
    for i, case in enumerate(cases, 1):
        key = case["case_id"]
        if key in done:
            continue
        try:
            response = predict(case["text"])
            label, reason = response["category"], response["reason_code"]
            if not all(isinstance(x, str) and x.strip() for x in (label, reason)):
                raise ValueError("Missing category or reason_code")
            label, reason = label.strip(), reason.strip()
        except Exception as exc:
            cause = exc.__cause__ or exc
            print(key, type(cause).__name__, getattr(cause, "code", ""), getattr(cause, "errno", ""))
            failures += 1
            if failures >= 3 or getattr(cause, "errno", None) == 11001:
                break
            continue
        failures = 0
        gold = case["expected_category"]
        expected_reason = case["expected_reason_code"]
        with output.open("a", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)
            if not f.tell():
                writer.writerow(FIELDS)
            writer.writerow([key, model, case["text"], gold, label, int(gold == label),
                             expected_reason, reason, int(reason == expected_reason)])
        done[key] = (label, reason)
        print(f"{i}/126 {key} category={label} expected={gold} "
              f"reason={reason} expected_reason={expected_reason}", flush=True)
    summary(cases, done)
    if len(done) != len(cases):
        raise SystemExit(f"Incomplete: {len(done)}/126. Run again to resume. No full accuracy yet.")
    return sum(done[c["case_id"]][0] == c["expected_category"] for c in cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-codebook", action="store_true", help="Add allowed reason codes to the evaluation prompt")
    parser.add_argument("--fresh", action="store_true", help="Archive prior results and start again")
    args = parser.parse_args()
    settings = get_settings()
    if not settings.gemini_api_key:
        raise SystemExit("Missing GEMINI_API_KEY")
    model = settings.gemini_model
    data = CORPUS.read_bytes()
    prefix = codebook() if args.with_codebook else ""
    tag = hashlib.sha256(data + model.encode() + inspect.getsource(_call_llm).encode() + prefix.encode()).hexdigest()[:12]
    mode = "codebook" if prefix else "raw"
    path = ROOT / f"gemini_126_reason_{mode}_{tag}.csv"
    if args.fresh and path.exists():
        import time
        path.rename(path.with_suffix(f".{time.time_ns()}.csv"))
    only_gemini = settings.model_copy(update={"mistral_api_key": "", "openai_api_key": ""})
    def send_prompt(prompt, *, temperature):
        return invoke_chat(prefix + prompt, temperature=temperature)

    with patch("src.services.llm_provider.get_settings", return_value=only_gemini), patch(
        "src.services.assistant_service.invoke_chat", new=send_prompt
    ):
        evaluate(json.loads(data)["cases"], _call_llm, model, path)
