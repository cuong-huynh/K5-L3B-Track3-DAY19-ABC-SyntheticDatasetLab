"""Generate, verify, and filter a synthetic coding dataset for LAB 19."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from env.environment import get_prompt, reset, step
from env.tasks import TASKS
from scripts.summarize_dataset import categorize_reason, format_markdown_report, summarize
from verifier.verify import verify

SYSTEM_PROMPT = (
    "You are a Python coding assistant. Return ONLY valid Python source code "
    "defining the requested function. Do not include explanations, tests, or extra text."
)

PROVIDER_CONFIGS: dict[str, dict[str, str | None]] = {
    "gemini": {
        "env_var": "GEMINI_API_KEY",
        "default_model": "gemini-3.5-flash-lite",
        "base_url": None,
    },
    "groq": {
        "env_var": "GROQ_API_KEY",
        "default_model": "llama-3.1-8b-instant",
        "base_url": "https://api.groq.com/openai/v1",
    },
    "openrouter": {
        "env_var": "OPENROUTER_API_KEY",
        "default_model": "meta-llama/llama-3.2-3b-instruct:free",
        "base_url": "https://openrouter.ai/api/v1",
    },
    "openai": {
        "env_var": "OPENAI_API_KEY",
        "default_model": "gpt-4o-mini",
        "base_url": "https://api.openai.com/v1",
    },
    "openai-compatible": {
        "env_var": "OPENAI_API_KEY",
        "default_model": None,
        "base_url": None,
    },
}

AUTO_DETECT_ORDER = ("gemini", "groq", "openrouter", "openai")


def load_dotenv(env_path: Path) -> None:
    """Load simple KEY=VALUE pairs from .env without overwriting existing os.environ."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def resolve_provider(requested: str | None) -> str:
    """Resolve provider from CLI argument or available API keys in environment."""
    if requested:
        return requested
    for candidate in AUTO_DETECT_ORDER:
        env_var = PROVIDER_CONFIGS[candidate]["env_var"]
        if env_var and os.environ.get(env_var):
            return candidate
    raise ValueError(
        "No --provider specified and none of GEMINI_API_KEY, GROQ_API_KEY, "
        "OPENROUTER_API_KEY, OPENAI_API_KEY are set."
    )


def _http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 60) -> dict[str, Any]:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _call_gemini(
    model: str,
    api_key: str,
    prompt: str,
    temperature: float,
    max_tokens: int,
) -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": max_tokens,
        },
    }
    data = _http_post_json(url, payload, {"Content-Type": "application/json"})
    candidates = data.get("candidates") or []
    if not candidates:
        raise RuntimeError(f"Gemini returned no candidates: {data}")
    parts = candidates[0].get("content", {}).get("parts") or []
    return "".join(str(part.get("text", "")) for part in parts)


def _call_openai_chat(
    base_url: str,
    model: str,
    api_key: str | None,
    prompt: str,
    temperature: float,
    max_tokens: int,
) -> str:
    clean_base = base_url.rstrip("/")
    url = clean_base if clean_base.endswith("/chat/completions") else f"{clean_base}/chat/completions"
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    data = _http_post_json(url, payload, headers)
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"Chat completions returned no choices: {data}")
    content = choices[0].get("message", {}).get("content")
    return "" if content is None else str(content)


def generate_with_retries(
    provider: str,
    model: str,
    base_url: str | None,
    api_key: str | None,
    prompt: str,
    temperature: float,
    max_tokens: int,
    max_retries: int,
) -> tuple[str, str | None]:
    """Call the configured LLM endpoint with exponential backoff on transient errors."""
    last_error = "unknown error"
    for attempt in range(max_retries + 1):
        try:
            if provider == "gemini":
                if not api_key:
                    return "", "missing GEMINI_API_KEY"
                return _call_gemini(model, api_key, prompt, temperature, max_tokens), None

            if not base_url:
                return "", f"missing base_url for provider={provider}"
            return (
                _call_openai_chat(base_url, model, api_key, prompt, temperature, max_tokens),
                None,
            )
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
            last_error = f"HTTP {exc.code}: {err_body}"
            if exc.code in (429, 500, 502, 503, 504) and attempt < max_retries:
                time.sleep(min(2.0**attempt, 16.0))
                continue
            return "", last_error
        except (urllib.error.URLError, TimeoutError, RuntimeError, json.JSONDecodeError) as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            if attempt < max_retries:
                time.sleep(min(2.0**attempt, 16.0))
                continue
            return "", last_error
    return "", last_error


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    """Write a list of dictionaries as UTF-8 JSONL."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Run LAB 19 dataset generation -> verification -> filtering pipeline."
    )
    parser.add_argument(
        "--provider",
        choices=list(PROVIDER_CONFIGS.keys()),
        default=None,
        help="LLM provider (auto-detected from env if omitted)",
    )
    parser.add_argument("--model", default=None, help="Model name override")
    parser.add_argument(
        "--base-url",
        default=None,
        help="Base URL (required for openai-compatible, optional override otherwise)",
    )
    parser.add_argument("--k", type=int, default=5, help="Rollouts per task (default: 5)")
    parser.add_argument("--temperature", type=float, default=0.8, help="Sampling temperature")
    parser.add_argument("--max-tokens", type=int, default=512, help="Max output tokens")
    parser.add_argument("--delay", type=float, default=1.0, help="Seconds to sleep between calls")
    parser.add_argument("--max-retries", type=int, default=3, help="Max retries on 429/5xx")
    parser.add_argument("--seed-offset", type=int, default=0, help="Starting seed index")
    parser.add_argument(
        "--num-tasks",
        type=int,
        default=len(TASKS),
        help=f"Number of tasks to run (default: {len(TASKS)})",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=ROOT / "dataset",
        help="Output directory for JSONL and stats files",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate tasks and config and print planned rollouts without calling API",
    )
    return parser.parse_args()


def main() -> int:
    load_dotenv(ROOT / ".env")
    args = parse_args()

    if args.k <= 0:
        print("--k must be >= 1", file=sys.stderr)
        return 1
    if args.num_tasks <= 0:
        print("--num-tasks must be >= 1", file=sys.stderr)
        return 1

    try:
        provider = resolve_provider(args.provider)
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 1

    cfg = PROVIDER_CONFIGS[provider]
    model = args.model or cfg["default_model"]
    base_url = args.base_url or cfg["base_url"]
    env_var = cfg["env_var"]
    api_key = os.environ.get(env_var) if env_var else None

    if not model:
        print(f"Configuration error: --model is required for provider={provider}", file=sys.stderr)
        return 1
    if provider == "openai-compatible" and not base_url:
        print("Configuration error: --base-url is required for provider=openai-compatible", file=sys.stderr)
        return 1

    planned_total = args.num_tasks * args.k
    if args.dry_run:
        key_status = "present" if api_key else ("optional/unset" if provider == "openai-compatible" else "MISSING")
        print("Dry-run configuration valid:")
        print(f"  provider: {provider}")
        print(f"  model: {model}")
        if base_url:
            print(f"  base_url: {base_url}")
        print(f"  api_key ({env_var}): {key_status}")
        print(f"  tasks: {args.num_tasks} (seed {args.seed_offset}..{args.seed_offset + args.num_tasks - 1})")
        print(f"  k_per_task: {args.k}")
        print(f"  planned_total_rollouts: {planned_total}")
        print(f"  out_dir: {args.out_dir}")
        for i in range(args.num_tasks):
            st = reset(args.seed_offset + i)
            print(f"  - seed={st['seed']} task_id={st['task_id']}")
        return 0

    if provider != "openai-compatible" and not api_key:
        print(f"Missing API key: please set {env_var} in environment or .env", file=sys.stderr)
        return 1

    all_rows: list[dict[str, Any]] = []
    accepted_rows: list[dict[str, Any]] = []
    rejected_rows: list[dict[str, Any]] = []

    print(f"Starting generation: provider={provider}, model={model}, tasks={args.num_tasks}, k={args.k}")
    call_idx = 0
    for i in range(args.num_tasks):
        seed = args.seed_offset + i
        state = reset(seed)
        prompt = get_prompt(state)
        task_id = state["task_id"]

        for rollout in range(args.k):
            if call_idx > 0 and args.delay > 0:
                time.sleep(args.delay)
            call_idx += 1

            t0 = time.monotonic()
            raw_response, api_err = generate_with_retries(
                provider=provider,
                model=model,
                base_url=base_url,
                api_key=api_key,
                prompt=prompt,
                temperature=args.temperature,
                max_tokens=args.max_tokens,
                max_retries=args.max_retries,
            )
            latency_sec = round(time.monotonic() - t0, 3)

            next_state = step(state, raw_response)
            if api_err is not None:
                passed = False
                reason = f"api_error: {api_err}"
            else:
                verdict = verify(next_state)
                passed = bool(verdict["pass"])
                reason = str(verdict["reason"])

            error_category = None if passed else categorize_reason(reason)
            run_id = f"{task_id}_s{seed}_r{rollout}"
            record: dict[str, Any] = {
                "run_id": run_id,
                "seed": seed,
                "task_id": task_id,
                "rollout": rollout,
                "provider": provider,
                "model": model,
                "temperature": args.temperature,
                "prompt": prompt,
                "raw_response": raw_response,
                "pass": passed,
                "reason": reason,
                "error_category": error_category,
                "latency_sec": latency_sec,
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            }

            all_rows.append(record)
            if passed:
                accepted_rows.append(record)
            else:
                rejected_rows.append(record)

            status_tag = "PASS" if passed else f"FAIL({error_category})"
            print(f"[{call_idx}/{planned_total}] {run_id}: {status_tag} ({latency_sec:.2f}s)")

    all_path = args.out_dir / "all_rollouts.jsonl"
    acc_path = args.out_dir / "accepted.jsonl"
    rej_path = args.out_dir / "rejected.jsonl"
    stats_path = args.out_dir / "stats.json"

    write_jsonl(all_path, all_rows)
    write_jsonl(acc_path, accepted_rows)
    write_jsonl(rej_path, rejected_rows)

    stats = summarize(all_path, stats_path, reverify=False)
    print()
    print(format_markdown_report(stats))
    print(f"\nSaved dataset artifacts to {args.out_dir}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
