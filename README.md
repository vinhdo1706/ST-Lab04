# ST-Lab04 — EduCanteen API Testing
**Đỗ Thành Vinh — 20110112**

Bài thực hành kiểm thử REST API qua HTTP thật bằng FastAPI, Uvicorn và pytest, theo 12 yêu cầu của EduCanteen. API dùng dữ liệu trong bộ nhớ và tài khoản test do đề cung cấp; không dùng thông tin đăng nhập thật.

## Chạy trên Google Colab
Mở `20110112_DoThanhVinh_STLab04.ipynb`, chọn Runtime → Run all. Notebook tạo API v1, sinh báo cáo v1, tái hiện defect, lưu bản v1 rồi sửa v2 và chạy regression, mutation, kiểm chứng chọn lọc Problem Solving. Không chạy v2 trước v1. Kết quả của lần chạy ngày 22/12/2026 được lưu cùng notebook.

## Chạy trên máy (VS Code)
Python 3, chạy từ thư mục này; dùng môi trường ảo nếu phù hợp:
```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements.txt
python -c "from configure_lab import configure; from run_reports import report; configure(); report('v1','canteen_api_v1')"
python -m reproduce
python -c "from configure_lab import configure; from run_reports import report; configure(); report('v2','canteen_api')"
python -m mutation
python -m verify_scenarios
```
Mỗi lần build_report khởi động server mới, chạy test qua HTTP, tắt server. `API_BASE` được cấu hình theo cổng test. Server reset dữ liệu gốc và khóa tài khoản SV3. Dùng báo cáo v1/v2 ở thư mục khác nếu muốn bảo toàn kết quả đã lưu.

## Thành phần
- `canteen_api_v1.py`: API gốc; `canteen_api.py`: v2 với DEF-01–07.
- `schemas.py`, `conftest.py`, `checks.py`: schema, fixture, assertion; `test_dishes.py`, `test_staff.py`, `test_orders.py`: 12 REQ.
- `api_server.py`, `test_report.py`: công cụ nguyên bản đề, `run_reports.py`: chạy và thống kê loại test bổ sung.
- `design/`: dữ liệu kiểm thử, defect, diff, câu hỏi Problem Solving và Interview.
- `reports/v1`, `reports/v2`: JUnit XML, CSV, Excel, HTML, chart, log và hash; `reports/mutation`: kết quả từng mutant; `reports/problem_solving.json`: tình huống kiểm chứng.
- Ảnh minh chứng được lưu riêng để trình bày trong báo cáo PDF.

## Kết quả thực nghiệm
| Version | Executed | PASS | FAIL | BLOCKED | Requirement coverage | PASS rate |
|---|---:|---:|---:|---:|---|---:|
| v1 | 136 | 121 | 15 | 0 | 12/12 | 89.0% |
| v2 | 136 | 136 | 0 | 0 | 12/12 | 100% |

22 positive, 80 negative, 13 edge, 21 authorization. `test_report.py` nguyên bản phân loại test_auth_* là other; `test_types.csv` ghi phân loại riêng, không thay script đề. 7 defect gốc, 15 FAIL tái hiện độc lập. Mutation score 5/5; M03 có 2 FAIL và 2 BLOCKED khi teardown do mutant làm hỏng dữ liệu. Bảng mutation_detecting_tests.csv ánh xạ tên test về ID chuẩn v1/v2; ID trong mutation_summary.csv là thứ tự JUnit riêng từng lượt và có thể lệch nếu xuất thêm testcase do teardown lỗi.

Chỉ số avg_ms trong JUnit bao gồm thời gian testcase/fixture, không phải SLA một HTTP request. Mỗi assertion check() dùng response.elapsed <500 ms. API v2 không triển khai tính năng giả định như Idempotency-Key, giảm giá hay cơ chế transaction DB phân tán; các đề xuất nằm trong Problem Solving.

### Bảo toàn baseline
Hash SHA256 của canteen_api_v1.py gốc: ae91e249440b7d6d0d08820736b07075e620a2946238a9e7d855f78012508861. Colab %%writefile tự thêm một LF cuối file đối với 3 file gốc không có newline cuối; kiểm chứng hash với đúng một LF bổ sung khớp với manifest runtime. Không đổi nội dung logic của v1/api_server.py/test_report.py.
