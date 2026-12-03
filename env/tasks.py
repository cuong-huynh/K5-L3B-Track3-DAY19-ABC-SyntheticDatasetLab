"""Task bank: each task has a prompt for the model and hidden pytest source."""

from __future__ import annotations

from typing import TypedDict


class Task(TypedDict):
    id: str
    prompt: str
    test_code: str


TASKS: list[Task] = [
    {
        "id": "is_palindrome",
        "prompt": (
            "Write a Python function `is_palindrome(s: str) -> bool` that returns True "
            "if `s` reads the same forwards and backwards (case-sensitive, all characters). "
            "Only define that function."
        ),
        "test_code": """
from solution import is_palindrome

def test_empty():
    assert is_palindrome("") is True

def test_single():
    assert is_palindrome("a") is True

def test_true():
    assert is_palindrome("aba") is True
    assert is_palindrome("abba") is True

def test_false():
    assert is_palindrome("abc") is False
    assert is_palindrome("ab") is False
""",
    },
    {
        "id": "fizzbuzz_n",
        "prompt": (
            "Write a Python function `fizzbuzz_n(n: int) -> list[str]` that returns a list "
            "of length n for numbers 1..n: 'Fizz' if divisible by 3, 'Buzz' if by 5, "
            "'FizzBuzz' if by both, else the number as a string. Only define that function."
        ),
        "test_code": """
from solution import fizzbuzz_n

def test_fifteen():
    out = fizzbuzz_n(15)
    assert out[0] == "1"
    assert out[2] == "Fizz"
    assert out[4] == "Buzz"
    assert out[14] == "FizzBuzz"
    assert len(out) == 15
""",
    },
    {
        "id": "sum_even",
        "prompt": (
            "Write a Python function `sum_even(nums: list[int]) -> int` that returns the "
            "sum of even integers in `nums`. Only define that function."
        ),
        "test_code": """
from solution import sum_even

def test_mixed():
    assert sum_even([1, 2, 3, 4]) == 6

def test_none():
    assert sum_even([1, 3, 5]) == 0

def test_empty():
    assert sum_even([]) == 0
""",
    },
    {
        "id": "reverse_words",
        "prompt": (
            "Write a Python function `reverse_words(s: str) -> str` that reverses the order "
            "of words separated by single spaces (no leading/trailing extra spaces in output). "
            "Only define that function."
        ),
        "test_code": """
from solution import reverse_words

def test_basic():
    assert reverse_words("hello world") == "world hello"

def test_three():
    assert reverse_words("a b c") == "c b a"

def test_single():
    assert reverse_words("only") == "only"
""",
    },
    {
        "id": "count_vowels",
        "prompt": (
            "Write a Python function `count_vowels(s: str) -> int` that counts vowels "
            "a,e,i,o,u (case-insensitive) in `s`. Only define that function."
        ),
        "test_code": """
from solution import count_vowels

def test_basic():
    assert count_vowels("hello") == 2

def test_upper():
    assert count_vowels("AEIOU") == 5

def test_none():
    assert count_vowels("why") == 0
""",
    },
    {
        "id": "clamp",
        "prompt": (
            "Write a Python function `clamp(x: float, lo: float, hi: float) -> float` that "
            "returns x limited to the inclusive range [lo, hi]. Assume lo <= hi. "
            "Only define that function."
        ),
        "test_code": """
from solution import clamp

def test_inside():
    assert clamp(5, 0, 10) == 5

def test_below():
    assert clamp(-1, 0, 10) == 0

def test_above():
    assert clamp(99, 0, 10) == 10
""",
    },
    {
        "id": "unique_sorted",
        "prompt": (
            "Write a Python function `unique_sorted(nums: list[int]) -> list[int]` that "
            "returns sorted unique values ascending. Only define that function."
        ),
        "test_code": """
from solution import unique_sorted

def test_dupes():
    assert unique_sorted([3, 1, 2, 1, 3]) == [1, 2, 3]

def test_empty():
    assert unique_sorted([]) == []

def test_sorted():
    assert unique_sorted([1, 2, 2]) == [1, 2]
""",
    },
    {
        "id": "title_case_words",
        "prompt": (
            "Write a Python function `title_case_words(s: str) -> str` that capitalizes the "
            "first letter of each space-separated word and lowercases the rest. "
            "Only define that function."
        ),
        "test_code": """
from solution import title_case_words

def test_basic():
    assert title_case_words("hello world") == "Hello World"

def test_mixed():
    assert title_case_words("hELLo") == "Hello"
""",
    },
    {
        "id": "fibonacci_n",
        "prompt": (
            "Write a Python function `fibonacci_n(n: int) -> int` that returns the n-th "
            "Fibonacci number with fib(0)=0, fib(1)=1. Only define that function."
        ),
        "test_code": """
from solution import fibonacci_n

def test_base():
    assert fibonacci_n(0) == 0
    assert fibonacci_n(1) == 1

def test_values():
    assert fibonacci_n(5) == 5
    assert fibonacci_n(10) == 55
""",
    },
    {
        "id": "two_sum_indices",
        "prompt": (
            "Write a Python function `two_sum_indices(nums: list[int], target: int) -> list[int]` "
            "that returns two distinct indices i, j such that nums[i] + nums[j] == target. "
            "Return them as [i, j] with i < j. A valid pair is guaranteed. "
            "Only define that function."
        ),
        "test_code": """
from solution import two_sum_indices

def test_basic():
    assert two_sum_indices([2, 7, 11, 15], 9) == [0, 1]

def test_later():
    assert two_sum_indices([3, 2, 4], 6) == [1, 2]
""",
    },
]


def get_task(seed: int) -> Task:
    return TASKS[seed % len(TASKS)]
