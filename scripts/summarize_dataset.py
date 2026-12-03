"""Summarize, audit, and optionally re-verify LAB 19 synthetic dataset rollouts."""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from env.environment import reset, step
from env.tasks import TASKS
from verifier.verify import _strip_markdown_fences, verify

FAILURE_CATEGORIES = (
    "api_error",
    "empty_output",
    "timeout",
    "syntax_or_format_error",
    "import_or_name_error",
    "assertion_failure",
    "runtime_error",
    "other",
)


def categorize_reason(reason: str) -> str:
    """Map a failure reason string into a deterministic failure bucket."""
    text = (reason or "").strip()
    lower = text.lower()
    if lower.startswith("api_error:") or "api_error" in lower:
        return "api_error"
    if "no code submitted" in lower or "code must be a string" in lower:
        return "empty_output"
    if "timeout after" in lower:
        return "timeout"
    if any(tok in lower for tok in ("syntaxerror", "indentationerror", "taberror")):
        return "syntax_or_format_error"
    if any(tok in lower for tok in ("importerror", "modulenotfounderror", "nameerror")):
        return "import_or_name_error"
    if "assertionerror" in lower or ("assert " in lower and "failed" in lower):
        return "assertion_failure"
    if any(
        tok in lower
        for tok in (
            "typeerror",
            "valueerror",
            "indexerror",
            "keyerror",
            "attributeerror",
            "zerodivisionerror",
            "recursionerror",
            "runtimeerror",
            "overflowerror",
            "stopiteration",
        )
    ):
        return "runtime_error"
    return "other"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    """Load records from a JSONL file, skipping blank lines."""
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                rows.append(json.loads(stripped))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON at {path}:{line_no}: {exc}") from exc
    return rows


def _check_split_consistency(
    rows: list[dict[str, Any]],
    accepted_path: Path,
    rejected_path: Path,
) -> dict[str, Any]:
    """Verify accepted.jsonl and rejected.jsonl partition all_rollouts.jsonl cleanly."""
    if not accepted_path.exists() and not rejected_path.exists():
        return {"checked": False, "consistent": None, "details": "split files not present"}

    if not accepted_path.exists() or not rejected_path.exists():
        return {
            "checked": True,
            "consistent": False,
            "details": "only one of accepted.jsonl / rejected.jsonl exists",
        }

    accepted = load_jsonl(accepted_path)
    rejected = load_jsonl(rejected_path)

    all_ids = [r.get("run_id") for r in rows]
    acc_ids = [r.get("run_id") for r in accepted]
    rej_ids = [r.get("run_id") for r in rejected]

    expected_acc_ids = [r.get("run_id") for r in rows if r.get("pass") is True]
    expected_rej_ids = [r.get("run_id") for r in rows if r.get("pass") is False]

    length_ok = len(accepted) + len(rejected) == len(rows)
    ids_ok = (
        set(acc_ids) == set(expected_acc_ids)
        and set(rej_ids) == set(expected_rej_ids)
        and len(acc_ids) + len(rej_ids) == len(all_ids)
        and set(acc_ids).isdisjoint(set(rej_ids))
    )
    consistent = bool(length_ok and ids_ok)
    return {
        "checked": True,
        "consistent": consistent,
        "accepted_count": len(accepted),
        "rejected_count": len(rejected),
        "details": "ok" if consistent else "split files do not match all_rollouts.jsonl",
    }


def _reverify_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Re-run env + verifier on every row and count mismatches against recorded pass."""
    mismatches: list[dict[str, Any]] = []
    for row in rows:
        seed = int(row["seed"])
        raw_response = row.get("raw_response") or ""
        state = reset(seed)
        next_state = step(state, raw_response)
        verdict = verify(next_state)
        fresh_pass = bool(verdict["pass"])
        recorded_pass = bool(row.get("pass"))
        if fresh_pass != recorded_pass:
            mismatches.append(
                {
                    "run_id": row.get("run_id"),
                    "task_id": row.get("task_id"),
                    "recorded_pass": recorded_pass,
                    "fresh_pass": fresh_pass,
                    "fresh_reason": verdict.get("reason", ""),
                }
            )
    return {
        "reverified": True,
        "checked_count": len(rows),
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
    }


def compute_stats(
    rows: list[dict[str, Any]],
    accepted_path: Path | None = None,
    rejected_path: Path | None = None,
    reverify: bool = False,
) -> dict[str, Any]:
    """Compute dataset metrics, per-task breakdowns, failure counts, and audit info."""
    total_rollouts = len(rows)
    total_pass = sum(1 for r in rows if r.get("pass") is True)
    total_fail = total_rollouts - total_pass
    overall_pass_rate = round(total_pass / total_rollouts, 4) if total_rollouts else 0.0

    by_task: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        by_task[str(row.get("task_id", "unknown"))].append(row)

    known_task_ids = [t["id"] for t in TASKS]
    extra_task_ids = [tid for tid in by_task if tid not in known_task_ids]
    ordered_task_ids = known_task_ids + sorted(extra_task_ids)

    task_breakdown: list[dict[str, Any]] = []
    unique_pass_total = 0
    tasks_sft_ready = 0
    tasks_dpo_ready = 0
    tasks_all_pass = 0
    tasks_all_fail = 0

    for tid in ordered_task_ids:
        t_rows = by_task.get(tid, [])
        t_total = len(t_rows)
        t_pass = sum(1 for r in t_rows if r.get("pass") is True)
        t_fail = t_total - t_pass
        t_rate = round(t_pass / t_total, 4) if t_total else 0.0

        unique_codes = {
            _strip_markdown_fences(str(r.get("raw_response") or "")).strip()
            for r in t_rows
            if r.get("pass") is True and str(r.get("raw_response") or "").strip()
        }
        t_unique = len(unique_codes)
        unique_pass_total += t_unique

        if t_total > 0:
            if t_pass >= 1:
                tasks_sft_ready += 1
            if t_pass >= 1 and t_fail >= 1:
                tasks_dpo_ready += 1
            if t_pass == t_total:
                tasks_all_pass += 1
            if t_pass == 0:
                tasks_all_fail += 1

        task_breakdown.append(
            {
                "task_id": tid,
                "pass_count": t_pass,
                "total_count": t_total,
                "pass_rate": t_rate,
                "unique_pass_count": t_unique,
            }
        )

    failure_counter: Counter[str] = Counter()
    rejected_samples: list[dict[str, Any]] = []
    for row in rows:
        if row.get("pass") is True:
            continue
        reason = str(row.get("reason") or "")
        category = str(row.get("error_category") or categorize_reason(reason))
        failure_counter[category] += 1
        if len(rejected_samples) < 5:
            truncated_reason = reason.replace("\n", " ").strip()
            if len(truncated_reason) > 200:
                truncated_reason = truncated_reason[:197] + "..."
            rejected_samples.append(
                {
                    "run_id": row.get("run_id"),
                    "task_id": row.get("task_id"),
                    "error_category": category,
                    "reason": truncated_reason,
                }
            )

    failure_categories = {cat: failure_counter.get(cat, 0) for cat in FAILURE_CATEGORIES}
    for cat, count in failure_counter.items():
        if cat not in failure_categories:
            failure_categories[cat] = count

    models = sorted({str(r.get("model")) for r in rows if r.get("model")})
    providers = sorted({str(r.get("provider")) for r in rows if r.get("provider")})

    split_check = (
        _check_split_consistency(rows, accepted_path, rejected_path)
        if accepted_path is not None and rejected_path is not None
        else {"checked": False, "consistent": None}
    )
    reverify_result = _reverify_rows(rows) if reverify else {"reverified": False}

    return {
        "providers": providers,
        "models": models,
        "total_rollouts": total_rollouts,
        "total_pass": total_pass,
        "total_fail": total_fail,
        "overall_pass_rate": overall_pass_rate,
        "unique_pass_solutions": unique_pass_total,
        "tasks_evaluated": sum(1 for t in task_breakdown if t["total_count"] > 0),
        "tasks_sft_ready": tasks_sft_ready,
        "tasks_dpo_ready": tasks_dpo_ready,
        "tasks_all_pass": tasks_all_pass,
        "tasks_all_fail": tasks_all_fail,
        "task_breakdown": task_breakdown,
        "failure_categories": failure_categories,
        "rejected_samples": rejected_samples,
        "split_consistency": split_check,
        "reverify": reverify_result,
    }


def format_markdown_report(stats: dict[str, Any]) -> str:
    """Render computed dataset statistics as a clean Markdown summary."""
    lines: list[str] = []
    lines.append("## Dataset Summary")
    lines.append("")
    lines.append(f"- **Provider / Model**: {', '.join(stats['providers']) or 'N/A'} / {', '.join(stats['models']) or 'N/A'}")
    lines.append(f"- **Tổng lượt sinh (rollouts)**: {stats['total_rollouts']}")
    lines.append(
        f"- **Giữ (PASS)**: {stats['total_pass']} ({stats['overall_pass_rate'] * 100:.1f}%) · "
        f"**Loại (FAIL)**: {stats['total_fail']}"
    )
    lines.append(f"- **Số lời giải PASS duy nhất (dedup)**: {stats['unique_pass_solutions']}")
    lines.append(
        f"- **Phân loại task ({stats['tasks_evaluated']} task có chạy)**: "
        f"SFT-ready (>=1 PASS) = {stats['tasks_sft_ready']}, "
        f"DPO-ready (có cả PASS & FAIL) = {stats['tasks_dpo_ready']}, "
        f"Toàn PASS = {stats['tasks_all_pass']}, "
        f"Toàn FAIL = {stats['tasks_all_fail']}"
    )

    split_info = stats.get("split_consistency", {})
    if split_info.get("checked"):
        lines.append(
            f"- **Kiểm tra khớp file accepted/rejected**: "
            f"{'OK' if split_info.get('consistent') else 'MISMATCH'} ({split_info.get('details')})"
        )

    reverify_info = stats.get("reverify", {})
    if reverify_info.get("reverified"):
        lines.append(
            f"- **Re-verify độc lập**: checked={reverify_info['checked_count']}, "
            f"mismatches={reverify_info['mismatch_count']}"
        )

    lines.append("")
    lines.append("### Kết quả theo từng task")
    lines.append("")
    lines.append("| Task ID | PASS | Tổng lượt | Pass rate | Unique PASS |")
    lines.append("|---|---:|---:|---:|---:|")
    for item in stats["task_breakdown"]:
        if item["total_count"] == 0:
            continue
        lines.append(
            f"| `{item['task_id']}` | {item['pass_count']} | {item['total_count']} | "
            f"{item['pass_rate'] * 100:.1f}% | {item['unique_pass_count']} |"
        )

    lines.append("")
    lines.append("### Lý do bị loại (FAIL)")
    lines.append("")
    lines.append("| Nhóm lỗi | Số lượt |")
    lines.append("|---|---:|")
    for cat, cnt in stats["failure_categories"].items():
        if cnt > 0:
            lines.append(f"| `{cat}` | {cnt} |")
    if all(cnt == 0 for cnt in stats["failure_categories"].values()):
        lines.append("| _(không có mẫu FAIL)_ | 0 |")

    lines.append("")
    lines.append("### Vài mẫu bị loại (tối đa 5)")
    lines.append("")
    if stats["rejected_samples"]:
        for sample in stats["rejected_samples"]:
            lines.append(
                f"- `{sample['run_id']}` (`{sample['task_id']}`, `{sample['error_category']}`): "
                f"{sample['reason']}"
            )
    else:
        lines.append("- _(không có mẫu bị loại)_")

    return "\n".join(lines)


def summarize(
    input_path: Path,
    stats_out: Path,
    reverify: bool = False,
) -> dict[str, Any]:
    """Load dataset, compute stats, write stats JSON, and return stats dict."""
    rows = load_jsonl(input_path)
    accepted_path = input_path.parent / "accepted.jsonl"
    rejected_path = input_path.parent / "rejected.jsonl"
    stats = compute_stats(
        rows,
        accepted_path=accepted_path,
        rejected_path=rejected_path,
        reverify=reverify,
    )
    stats_out.parent.mkdir(parents=True, exist_ok=True)
    stats_out.write_text(json.dumps(stats, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return stats


def main() -> int:
    parser = argparse.ArgumentParser(description="Summarize and audit LAB 19 dataset rollouts.")
    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "dataset" / "all_rollouts.jsonl",
        help="Path to all_rollouts.jsonl",
    )
    parser.add_argument(
        "--stats-out",
        type=Path,
        default=ROOT / "dataset" / "stats.json",
        help="Path to write JSON summary stats",
    )
    parser.add_argument(
        "--reverify",
        action="store_true",
        help="Re-run env + verifier on every row and assert pass matches recorded value",
    )
    args = parser.parse_args()

    if not args.input.exists():
        print(f"Input file not found: {args.input}", file=sys.stderr)
        return 1

    stats = summarize(args.input, args.stats_out, reverify=args.reverify)
    print(format_markdown_report(stats))

    split_info = stats.get("split_consistency", {})
    if split_info.get("checked") and not split_info.get("consistent"):
        print(f"ERROR: Split consistency check failed: {split_info.get('details')}", file=sys.stderr)
        return 1

    reverify_info = stats.get("reverify", {})
    if reverify_info.get("reverified") and reverify_info.get("mismatch_count", 0) > 0:
        print(
            f"ERROR: Re-verification found {reverify_info['mismatch_count']} mismatch(es).",
            file=sys.stderr,
        )
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
