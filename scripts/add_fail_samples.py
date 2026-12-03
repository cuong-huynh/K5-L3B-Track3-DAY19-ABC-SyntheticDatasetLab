"""Append deliberate wrong/empty attempts through the real verifier (honest FAIL samples)."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import importlib.util

from env.environment import reset, step
from verifier.verify import verify

_spec = importlib.util.spec_from_file_location(
    "summarize_dataset", ROOT / "scripts" / "summarize_dataset.py"
)
_sum = importlib.util.module_from_spec(_spec)
assert _spec.loader is not None
_spec.loader.exec_module(_sum)
categorize_reason = _sum.categorize_reason

ALL = ROOT / "dataset" / "all_rollouts.jsonl"
ACC = ROOT / "dataset" / "accepted.jsonl"
REJ = ROOT / "dataset" / "rejected.jsonl"

CASES = [
    (0, 90, "def is_palindrome(s: str) -> bool:\n    return False\n"),
    (1, 90, "def fizzbuzz_n(n: int) -> list[str]:\n    return [str(i) for i in range(1, n+1)]\n"),
    (2, 90, "def sum_even(nums: list[int]) -> int:\n    return sum(nums)\n"),
    (3, 90, "def reverse_words(s: str) -> str:\n    return s\n"),
    (4, 90, "def count_vowels(s: str) -> int:\n    return len(s)\n"),
    (8, 90, "def fibonacci_n(n: int) -> int:\n    return n\n"),
    (9, 90, "def two_sum_indices(nums: list[int], target: int) -> list[int]:\n    return [0, 0]\n"),
    (0, 91, ""),
]


def load_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    if not path.exists():
        return rows
    with path.open(encoding="utf-8") as f:
        for line in f:
            stripped = line.strip()
            if stripped:
                rows.append(json.loads(stripped))
    return rows


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> int:
    existing = load_jsonl(ALL)
    seen = {r["run_id"] for r in existing}
    new_rows: list[dict] = []

    for seed, rollout, code in CASES:
        state = reset(seed)
        state = step(state, code)
        result = verify(state)
        run_id = f"{state['task_id']}_s{seed}_r{rollout}"
        if run_id in seen:
            print(f"skip existing {run_id}")
            continue
        passed = bool(result["pass"])
        row = {
            "run_id": run_id,
            "seed": seed,
            "task_id": state["task_id"],
            "rollout": rollout,
            "provider": "manual",
            "model": "wrong_attempt_seed",
            "temperature": None,
            "prompt": state["prompt"],
            "raw_response": code,
            "pass": passed,
            "reason": result["reason"],
            "error_category": None if passed else categorize_reason(result["reason"]),
            "latency_sec": 0.0,
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "note": "manual wrong/empty attempt run through real verifier to illustrate FAIL reasons",
        }
        new_rows.append(row)
        print(f"{run_id}: {'PASS' if passed else 'FAIL'} ({row['error_category']})")

    all_rows = existing + new_rows
    accepted = [r for r in all_rows if r.get("pass") is True]
    rejected = [r for r in all_rows if r.get("pass") is False]
    write_jsonl(ALL, all_rows)
    write_jsonl(ACC, accepted)
    write_jsonl(REJ, rejected)
    print(f"total={len(all_rows)} pass={len(accepted)} fail={len(rejected)} added={len(new_rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
