"""Small coding environment: reset(seed) → prompt; step(code) → state for verifier."""

from __future__ import annotations

from typing import Any

from .tasks import TASKS, get_task


def reset(seed: int) -> dict[str, Any]:
    """Create a task from seed. Same seed → same task."""
    task = get_task(int(seed))
    return {
        "seed": int(seed),
        "task_id": task["id"],
        "prompt": task["prompt"],
        "test_code": task["test_code"],
        "code": None,
        "actions": ["submit_code"],
    }


def get_prompt(state: dict[str, Any]) -> str:
    return state["prompt"]


def step(state: dict[str, Any], code: str) -> dict[str, Any]:
    """Apply the only action: submit source code for the solution module."""
    if not isinstance(code, str):
        raise TypeError("code must be a string")
    next_state = dict(state)
    next_state["code"] = code
    return next_state


def list_task_ids() -> list[str]:
    return [t["id"] for t in TASKS]
