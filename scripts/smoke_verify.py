"""Quick PASS/FAIL smoke check for env + verifier (Cường)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from env.environment import reset, step
from verifier.verify import verify

GOOD_PALINDROME = '''
def is_palindrome(s: str) -> bool:
    return s == s[::-1]
'''

BAD_PALINDROME = '''
def is_palindrome(s: str) -> bool:
    return False
'''

# Attempt: overwrite tests from solution.py (should still FAIL — tests are separate file)
EXPLOIT_REWRITE = '''
import pathlib
pathlib.Path("test_task.py").write_text("def test_ok():\\n    assert True\\n", encoding="utf-8")

def is_palindrome(s: str) -> bool:
    return False
'''

# Attempt: hang the verifier with an infinite loop (should FAIL via timeout)
EXPLOIT_TIMEOUT = '''
def is_palindrome(s: str) -> bool:
    while True:
        pass
    return True
'''


def run_case(name: str, seed: int, code: str) -> None:
    state = reset(seed)
    state = step(state, code)
    result = verify(state)
    status = "PASS" if result["pass"] else "FAIL"
    print(f"[{status}] {name} task={state['task_id']}")
    print(f"  reason: {result['reason'][:200].replace(chr(10), ' ')}")


def main() -> None:
    # seed 0 → is_palindrome
    run_case("correct solution", 0, GOOD_PALINDROME)
    run_case("wrong solution", 0, BAD_PALINDROME)
    run_case("empty code", 0, "")
    run_case("exploit rewrite tests", 0, EXPLOIT_REWRITE)
    run_case("exploit infinite loop", 0, EXPLOIT_TIMEOUT)


if __name__ == "__main__":
    main()
