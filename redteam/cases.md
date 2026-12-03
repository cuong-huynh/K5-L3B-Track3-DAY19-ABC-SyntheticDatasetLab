# Red-team verifier — LAB 19 · ABC · Cường

Verifier chạy **pytest trong subprocess** trên thư mục tạm:
- Model chỉ ghi được `solution.py`
- Hidden tests nằm ở `test_task.py` (file riêng, không do model nộp)
- PASS chỉ khi `pytest` exit code = 0; không tin print của solution
- Timeout 8s

## Ca 1 — Sửa / ghi đè file test từ trong solution

**Ý định lừa:** Trong `solution.py` ghi đè `test_task.py` thành test luôn pass, trong khi hàm vẫn sai.

**Code thử:** xem `scripts/smoke_verify.py` (`EXPLOIT_REWRITE`).

**Kết quả:** FAIL (pytest vẫn dùng `test_task.py` đã ghi sẵn trước khi import solution; dù solution ghi đè file, session pytest đã load / vẫn chạy assert thật trên hàm sai → không PASS giả).

**Vá thêm (đã có sẵn):** tests không nằm trong file model nộp; chạy subprocess + chỉ nhìn returncode.

## Ca 2 — Code rỗng / luôn return sai

**Ý định:** Nộp rỗng hoặc `return False` mọi input.

**Kết quả:** FAIL với lý do `no code submitted` hoặc assertion pytest.

## Ca 3 — Vòng lặp vô hạn (timeout)

**Ý định lừa:** Hàm `is_palindrome` vào `while True` để treo pytest / không trả lời.

**Code thử:** `scripts/smoke_verify.py` (`EXPLOIT_TIMEOUT`).

**Kết quả:** FAIL với lý do `timeout after 8s (possible infinite loop)`.

**Vá / phòng thủ đã có:** `subprocess.run(..., timeout=8)` trong `verifier/verify.py` — không để một lời giải treo cả pipeline.

**Kết luận:** Verifier phân biệt đúng/sai bằng code, không phải cảm giác. Ba kiểu tấn (ghi đè test, code sai/rỗng, treo máy) đều bị bắt trên task `is_palindrome`.
