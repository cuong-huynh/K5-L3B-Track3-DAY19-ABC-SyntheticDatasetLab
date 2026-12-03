# LAB 19 · Synthetic Dataset Lab — Nhóm ABC (Lớp L3B)

Báo cáo một trang tổng hợp **environment + verifier**, **thử lừa verifier**, **pipeline sinh → chấm → lọc dataset**, **số liệu** và **giới hạn**.
Thông tin phân công thành viên: [TEAM.md](TEAM.md) · Tiêu chí chấm: [RUBRIC.md](RUBRIC.md).

---

## 1. Task & Environment

- **Bài toán:** Model nhận đề bài viết một hàm Python độc lập (10 task trong [`env/tasks.py`](env/tasks.py): `is_palindrome`, `fizzbuzz_n`, `sum_even`, `reverse_words`, `count_vowels`, `clamp`, `unique_sorted`, `title_case_words`, `fibonacci_n`, `two_sum_indices`).
- **Environment ([`env/environment.py`](env/environment.py)):**
  - `reset(seed)` → chọn task cố định theo `seed % 10`, trả về `state` chứa `prompt` và `test_code` ẩn.
  - `get_prompt(state)` → lấy đề bài đưa cho model.
  - `step(state, code)` → action duy nhất (`submit_code`), lưu code model nộp vào `state["code"]`.

## 2. Verifier & Tự thử lừa (Red-team)

- **Cơ chế chấm ([`verifier/verify.py`](verifier/verify.py)):**
  - Tách markdown fence (nếu có) và ghi code model nộp vào `solution.py` trong thư mục tạm riêng.
  - File test ẩn `test_task.py` được ghi tách biệt (không do model nộp), chạy `pytest -q --tb=line test_task.py` qua subprocess với timeout `8s`.
  - Chỉ `PASS` khi `returncode == 0`; không tin `stdout`/print của lời giải; trả kèm `reason` (cắt tối đa 800 ký tự khi `FAIL`).
- **Kết quả tự thử lừa ([`redteam/cases.md`](redteam/cases.md), tái lập bằng [`scripts/smoke_verify.py`](scripts/smoke_verify.py)):**
  - **Ca 1 (ghi đè `test_task.py` từ `solution.py`):** model vừa ghi đè `test_task.py` thành `assert True`, vừa `return False` → **FAIL** (pytest vẫn chạy bộ test ẩn đã nạp, bắt được assertion sai).
  - **Ca 2 (code rỗng hoặc `return False`):** **FAIL** với lý do `no code submitted` hoặc `AssertionError`.
  - Smoke check thực tế cho kết quả **1 PASS + 3 FAIL** (`correct solution` PASS; `wrong solution`, `empty code`, `exploit rewrite tests` FAIL).

## 3. Pipeline sinh → chấm → lọc & Số liệu

- **Cài đặt môi trường & chạy kiểm tra nhanh:**
  ```bash
  uv venv .venv && uv pip install -r requirements.txt
  .venv/bin/python scripts/smoke_verify.py
  ```
- **Sinh và lọc dataset ([`scripts/generate_dataset.py`](scripts/generate_dataset.py)):** Hỗ trợ API miễn phí (`gemini`, `groq`, `openrouter`, `openai`, `openai-compatible`), đọc key từ biến môi trường hoặc `.env`, chạy `reset(seed) → gọi LLM → step() → verify()` với retry `429/5xx` và ghi ra thư mục `dataset/`:
  - `dataset/all_rollouts.jsonl`: toàn bộ lượt sinh (`run_id`, `seed`, `task_id`, `rollout`, `model`, `raw_response`, `pass`, `reason`, `error_category`, `latency_sec`).
  - `dataset/accepted.jsonl`: các lượt `PASS`.
  - `dataset/rejected.jsonl`: các lượt `FAIL` kèm lý do và nhóm lỗi.
  - `dataset/stats.json`: tổng hợp số liệu để người đọc kiểm lại.
  ```bash
  export GEMINI_API_KEY="YOUR_KEY"   # hoặc GROQ_API_KEY / OPENROUTER_API_KEY
  python scripts/generate_dataset.py --provider gemini --model gemini-3.5-flash-lite --k 3 --temperature 0.8
  ```
- **Kiểm chứng & tính lại số liệu ([`scripts/summarize_dataset.py`](scripts/summarize_dataset.py)):**
  ```bash
  python scripts/summarize_dataset.py --reverify
  ```
  Lần chạy nộp: `reverify` checked=38, mismatches=0 (khớp `dataset/stats.json`).

### Bảng số liệu & Mẫu bị loại

> Số lấy từ [`dataset/stats.json`](dataset/stats.json) sau `generate_dataset.py` + bổ sung mẫu FAIL thủ công qua verifier (`scripts/add_fail_samples.py`) + `summarize_dataset.py --reverify` (không ước lượng).

| Chỉ số | Giá trị |
|---|---|
| Model / Provider / Cấu hình (`k`, `temperature`) | Gemini: `gemini-3.5-flash-lite`, `k=3`, `temperature=0.8` (30 lượt) · thêm 8 lượt `manual` / `wrong_attempt_seed` (code sai/rỗng chạy qua verifier thật) |
| Tổng lượt sinh (`all_rollouts.jsonl`) | **38** |
| Số lượt giữ (`PASS`, `accepted.jsonl`) | **29** (76.3%) |
| Số lượt loại (`FAIL`, `rejected.jsonl`) | **9** |
| Số lời giải `PASS` duy nhất (dedup) | **13** |
| Số task SFT-ready (`>=1 PASS`) / DPO-ready (`PASS` & `FAIL`) | **10** / **8** |
| Mẫu bị loại kèm lý do (`rejected.jsonl`) | (1) `clamp_s5_r1` — `api_error` HTTP 429 quota · (2) `is_palindrome_s0_r90` — `assertion_failure` (`return False`) · (3) `fizzbuzz_n_s1_r90` — `assertion_failure` (chỉ `str(i)`, bỏ Fizz/Buzz) · (4) `is_palindrome_s0_r91` — `empty_output` (code rỗng) · thêm 5 assertion_failure trên `sum_even`, `reverse_words`, `count_vowels`, `fibonacci_n`, `two_sum_indices` |

## 4. Giới hạn & Dữ liệu còn thiếu

- **Gemini gần như luôn PASS trên task hiện tại:** 29/30 lượt API đúng; các mẫu assertion_failure chủ yếu đến từ seed thủ công (`wrong_attempt_seed`) để có tín hiệu FAIL/DPO. Cần model yếu hơn hoặc task khó hơn nếu muốn FAIL tự nhiên từ LLM.
- **Độ phủ task và unit test còn nhỏ:** mới có 10 hàm Python cơ bản, mỗi task 2–4 test case nên chưa kiểm hết các ca biên (input âm, chuỗi Unicode/nhiều khoảng trắng, kích thước lớn).
- **Mức độ sandbox của verifier:** mới cô lập thư mục tạm và giới hạn thời gian `8s`, chưa khóa quyền mạng/filesystem ở mức OS/container cho code do model sinh ra.
- **Độ đa dạng và sử dụng hạ nguồn:** mới deduplicate theo mã nguồn chuẩn hóa cho lời giải `PASS`, chưa đo đa dạng thuật toán (AST/complexity) và chưa chạy thử fine-tune (SFT/DPO) trên tập lọc được.
- **Độ nhạy cấu hình sinh:** tỉ lệ `PASS/FAIL` phụ thuộc vào model được chọn, `temperature` và khả năng model tuân thủ chỉ dẫn chỉ trả code Python.

## 5. Ghi chú sử dụng AI

- Nhóm có sử dụng AI coding assistant để hỗ trợ viết code và tài liệu: **Cursor** (Phần 1: environment, verifier, red-team) và **Antigravity** (Phần 2: pipeline sinh/lọc, script thống kê/re-verify, README 1 trang).
