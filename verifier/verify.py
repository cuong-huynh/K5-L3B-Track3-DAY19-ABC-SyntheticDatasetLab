"""Verifier: run hidden pytest against submitted code in a temp dir subprocess."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


TIMEOUT_SEC = 8
MAX_REASON_CHARS = 800


def _strip_markdown_fences(code: str) -> str:
    """If the model wraps code in ```python ... ```, keep the inner source only."""
    text = code.strip()
    fence = re.match(r"^```(?:python|py)?\s*\n([\s\S]*?)\n```\s*$", text, re.IGNORECASE)
    if fence:
        return fence.group(1).strip() + "\n"
    return code if code.endswith("\n") else code + "\n"


def _reason_from_output(stdout: str, stderr: str, returncode: int) -> str:
    blob = (stdout or "") + "\n" + (stderr or "")
    blob = blob.strip()
    if not blob:
        return f"pytest exited with code {returncode} and no output"
    if len(blob) > MAX_REASON_CHARS:
        return blob[: MAX_REASON_CHARS - 20] + "\n...[truncated]"
    return blob


def verify(state: dict[str, Any]) -> dict[str, Any]:
    """
    Return {"pass": bool, "reason": str}.

    Hidden tests live in test_task.py (not writable by the model).
    Submitted code is written only to solution.py.
    """
    code = state.get("code")
    test_code = state.get("test_code")
    task_id = state.get("task_id", "unknown")

    if code is None or (isinstance(code, str) and not code.strip()):
        return {"pass": False, "reason": "no code submitted"}
    if not isinstance(code, str):
        return {"pass": False, "reason": "code must be a string"}
    if not test_code:
        return {"pass": False, "reason": "missing hidden tests in state"}

    source = _strip_markdown_fences(code)

    with tempfile.TemporaryDirectory(prefix=f"lab19_{task_id}_") as tmp:
        root = Path(tmp)
        (root / "solution.py").write_text(source, encoding="utf-8")
        (root / "test_task.py").write_text(test_code, encoding="utf-8")

        try:
            proc = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "--tb=line", "test_task.py"],
                cwd=root,
                capture_output=True,
                text=True,
                timeout=TIMEOUT_SEC,
            )
        except subprocess.TimeoutExpired:
            return {
                "pass": False,
                "reason": f"timeout after {TIMEOUT_SEC}s (possible infinite loop)",
            }

        # Do not trust anything the solution prints; only pytest exit code.
        ok = proc.returncode == 0
        reason = (
            f"pytest PASS for task={task_id}"
            if ok
            else _reason_from_output(proc.stdout, proc.stderr, proc.returncode)
        )
        return {"pass": ok, "reason": reason}
