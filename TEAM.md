# Team

LAB 19 · Dataset từ environment của bạn. Nhóm 1–3 người · 105 phút trong buổi · nộp 12:45–13:00.

Hai phần: **environment** (task + verifier) và **dataset** (sinh → chấm → lọc). Nộp ba thứ: code, dataset, README một trang. Cách chấm: [RUBRIC.md](RUBRIC.md).

## Thông tin nhóm

- Tên nhóm (`TenNhom`, không dấu, không khoảng trắng): `ABC`
- Lớp: `L3B`
- Nơi nộp (repo, notebook hoặc thư mục; hình thức tự do, miễn người khác mở ra và hiểu được): https://github.com/cuong-huynh/K5-L3B-Track3-DAY19-ABC-SyntheticDatasetLab
- Task nhóm chọn: Model nhận đề bài nhỏ (viết hàm Python), trả code; verifier chạy unit test (pytest) → PASS/FAIL kèm lý do.

## Thành viên

Họ tên đầy đủ và MSSV của mọi thành viên. Nhóm một người chỉ điền dòng 1; nhóm hai người để trống dòng 3.

Vai do nhóm tự chia theo hai phần của lab:

- **Environment:** task, `reset` / action / `step`, chỗ model làm việc.
- **Verifier:** code trả PASS hoặc FAIL kèm lý do, và một ca đã thử lừa verifier (kết quả, và cách vá nếu lách được).
- **Dataset và README:** số lượt sinh, số giữ, vài mẫu bị loại kèm lý do, giới hạn còn thiếu.

| STT | Họ và tên | MSSV | Vai |
| --: | --------- | ---- | --- |
|   1 | Huỳnh Văn Cường | 2A202603866 | Environment + Verifier (task, reset/step, verify, thử lừa) |
|   2 | Nguyễn Phan Tuấn Đức | 2A202603818 | Dataset + README (sinh, lọc, số liệu, README 1 trang) |
|   3 |           |      |     |

## Cá nhân

Mỗi thành viên tự viết một mục bên dưới (chép mẫu, đổi tiêu đề thành họ tên không dấu và MSSV, ví dụ `## NguyenVanAn-20241234`).

## HuynhVanCuong-2A202603866

### Phần việc phụ trách

Phần 1 — environment và verifier: `env/environment.py`, `env/tasks.py` (10 task), `verifier/verify.py`, `redteam/cases.md`, `scripts/smoke_verify.py`.

### Đóng góp cụ thể

Task: model nộp hàm Python; verifier chạy pytest trên file test ẩn (không do model nộp), PASS chỉ khi exit code 0. Đã thử lừa ghi đè `test_task.py` từ trong solution → vẫn FAIL. Dùng AI coding assistant (Cursor) hỗ trợ scaffold.

### Bằng chứng

- Files: `env/`, `verifier/`, `redteam/cases.md`
- Lệnh: `pip install -r requirements.txt` rồi `python scripts/smoke_verify.py` (expect: 1 PASS + 3 FAIL)

## NguyenPhanTuanDuc-2A202603818

### Phần việc phụ trách

Phần 2 — sinh, chấm, lọc dataset và README một trang: `scripts/generate_dataset.py`, `scripts/summarize_dataset.py`, `dataset/`, và `README.md`.

### Đóng góp cụ thể

Xây dựng pipeline sinh → chấm → lọc qua LLM API (`gemini`, `groq`, `openrouter`, `openai`, `openai-compatible`), script `scripts/summarize_dataset.py` tự động tính lại số liệu / `--reverify`; viết `README.md` một trang. Đã chạy thật: `gemini-3.5-flash-lite`, `k=3` → 30 lượt API; bổ sung 8 mẫu FAIL thủ công qua verifier (`scripts/add_fail_samples.py`) → tổng **38** lượt (29 PASS / 9 FAIL). Dùng AI coding assistant (Antigravity) hỗ trợ viết code và tài liệu; Cursor hỗ trợ chạy API, thêm mẫu FAIL và điền số liệu nộp.

### Bằng chứng

- Files: `scripts/generate_dataset.py`, `scripts/summarize_dataset.py`, `scripts/add_fail_samples.py`, `dataset/all_rollouts.jsonl`, `dataset/accepted.jsonl`, `dataset/rejected.jsonl`, `dataset/stats.json`, `README.md`
- Lệnh kiểm tra: `python scripts/smoke_verify.py`
- Lệnh sinh & kiểm chứng: `python scripts/generate_dataset.py --provider gemini --model gemini-3.5-flash-lite --k 3 --temperature 0.8` · `python scripts/add_fail_samples.py` · `python scripts/summarize_dataset.py --reverify` (checked=38, mismatches=0)
