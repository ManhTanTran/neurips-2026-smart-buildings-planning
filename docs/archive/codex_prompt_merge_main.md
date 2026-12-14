# Prompt cho Codex: hoàn tất refactor `hvac/` và gộp vào `main`

> Dán toàn bộ phần dưới đường kẻ vào Codex. Làm việc trong `.` (Windows, PowerShell). Trả lời bằng tiếng Việt.

---

## Vai trò

Bạn là kỹ sư Python cấp cao, cẩn thận với Git. Bạn dọn và đóng gói một dự án nghiên cứu thành repo gọn để giảng viên xem tiến độ.

## Bối cảnh

- **Repo:** `origin` = `https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning.git`.
  - Nhánh mặc định là `main`, hiện chỉ có commit đầu `0b2e2e1`.
  - Mọi việc đang nằm trên `codex/phase4-project-state`.
- **Nhánh đang lệch.** Local `ac339b3` ("Modularize HBD HVAC controllers…") và `origin/codex/phase4-project-state` `8121c75` ("Publish HBD HVAC controllers, documentation and notebooks") cùng tách từ `5dde2f0`. Bản trên remote là gói rút gọn đã được duyệt đẩy trước đó; bản local đầy đủ hơn.
- **Working tree:** 7 tệp đã sửa (`.gitignore`, `README.md`, `docs/VERSIONS.md`, `docs/implementation_plan.md`, `docs/research_iteration_2_plan.md`, `hvac/versions.json`, `reports/versions/v3.md`) và khoảng 137 tệp chưa theo dõi.
- **Kết quả mới nhất:** v3 (`v3_cma`) đạt **0.00944** trên Kaggle, đã ghi vào `hvac/versions.json` và sinh lại `docs/VERSIONS.md`. v4 (`v4_last_step`) và v5 (`v5_tank_drain`) có thể chưa chấm xong.
- **Mục đích:** `main` là bản để giảng viên xem. Giảng viên sẽ được mời làm cộng tác viên (repo private). Người xem phải hiểu tiến độ chỉ qua `README.md` và `docs/VERSIONS.md`.
- **Môi trường:** `..\.venv-r2\Scripts\python.exe -X utf8 -m ...`, chạy từ thư mục gốc repo. Không có `gh` CLI, dùng `git` thuần.

## Mục tiêu

Đưa `main` lên trạng thái hoàn chỉnh: gói `hvac/` v0–v5, công cụ, test, tài liệu và lịch sử kết quả. Mọi test khớp lệnh đều phải qua, không có bí mật hay tệp không nên công bố. Lịch sử Git không bị viết lại trên remote.

## Các bước (đúng thứ tự, gặp điều kiện dừng thì dừng và báo)

**0. Kiểm tra quyền riêng tư của repo.**
- Chạy `git ls-remote origin` với thông tin đăng nhập hiện có.
- Gọi `https://api.github.com/repos/ManhTanTran/neurips-2026-smart-buildings-planning` **không kèm token**. Nếu nhận 404, repo đang private hoặc không đọc được công khai.
- **Dừng và hỏi chủ dự án** nếu API công khai trả 200 (repo đang public). Không push lên repo public.

**1. Hoàn tất refactor theo `docs/codex_prompt_hbd_structure.md`.**
- Đọc lại prompt đó và `docs/VERSIONS.md`.
- Hoàn tất phần còn thiếu của v0–v5, `tools/`, `tests/hvac/`, `docs/ARCHITECTURE.md`.
- Nếu v4/v5 chưa chấm xong, **không chạy lượt 14 cặp mới trong bước này**:
  - giữ code;
  - để kết quả `null`;
  - để `decision` trống hoặc ghi `chờ chấm` trong `versions.json`.
- `README.md` ở gốc có mục **Lịch sử phiên bản**: bảng rút gọn v0–v5 (thay đổi, 14 cặp, Kaggle), link tới `docs/VERSIONS.md` và bản tốt nhất hiện tại (v3, 0.00944). Viết cho người đọc lần đầu: bài toán, cách chấm, cách chạy một phiên bản, cách sinh notebook.

**2. Kiểm thử, tất cả phải qua.**
- `python -m pytest tests/hvac -q`.
- Khớp lệnh từng byte:
  - v1 với v0;
  - notebook v0 với `kaggle_submission/energy-hbd.ipynb`;
  - v2 với nhánh `hbd-hotguard`;
  - v3 với `kaggle_submission/energy-hbd-cma.ipynb`.
- `tools/update_versions.py` chạy không lỗi, và `docs/VERSIONS.md` không đổi sau khi sinh lại (idempotent).
- Mọi notebook trong `kaggle_submission/` thuộc chuỗi `energy-hbd*` chỉ import thư viện chuẩn, `numpy` và `kaggle_evaluation`, và có ghi nguồn cùng giấy phép Apache-2.0 của HBD.

**3. Chọn tệp đưa vào Git theo danh sách cho phép, không `git add -A`.**

Được thêm:
- `hvac/`, `tools/`, `tests/`;
- `research/` (mã nguồn `.py`);
- `docs/*.md`, `reports/**/*.md`, `README.md`, `.gitignore`;
- `configs/*.yaml` nếu nhỏ;
- các notebook `kaggle_submission/energy-hbd*.ipynb` cùng `kaggle_submission/README.md`, kèm các notebook đã nộp trước đây nếu chúng được tham chiếu trong `reports/`.

Không thêm:
- `kaggle_api.txt`, `.env*`, mọi tệp chứa token;
- `experiments/**`, trừ manifest nhỏ mà `.gitignore` đã cho phép;
- `Tham_khao/`: notebook và tài liệu của người khác, có thể vướng bản quyền;
- `.agents/`: cấu hình công cụ cá nhân;
- `starter-kit/`, `__pycache__/`, tệp nhị phân hoặc tệp lớn hơn 5 MB.

Cập nhật `.gitignore` để các thư mục loại trừ không xuất hiện lại trong `git status`.

Trước khi commit:
- **Quét bí mật** trong các tệp sắp commit. Tìm `KGAT_`, `ghp_`, `github_pat_`, `api_key`, `token`, `password`, `Authorization`, chuỗi base64 dài trong notebook. Tìm thấy thì dừng và báo, không tự xóa lịch sử.
- Ghi danh sách tệp kèm kích thước vào `reports/repo/publish_manifest.md`.

**4. Đồng bộ với remote, không viết lại lịch sử remote.**
- `git fetch origin`.
- Đưa commit local `ac339b3` cùng các commit mới lên trên `origin/codex/phase4-project-state` (`8121c75`). Ưu tiên `git rebase origin/codex/phase4-project-state`. Nếu xung đột, giữ phiên bản đầy đủ hơn của local, trừ khi remote có nội dung mới hơn. Ghi lại cách giải từng tệp xung đột.
- Commit theo nhóm logic, message tiếng Anh ngắn:
  1. gói `hvac/` và `tools/`;
  2. test;
  3. tài liệu và báo cáo;
  4. notebook.
- Push nhánh: `git push origin codex/phase4-project-state`. **Không `--force`.** Nếu bị từ chối vì lệch, fetch và rebase lại.
- Nếu hệ thống duyệt tự động chặn push, **dừng và báo** kèm lý do của hệ thống. Không tìm cách vượt qua.

**5. Gộp vào `main`.**
- `git fetch origin`, rồi `git switch -c main origin/main` (hoặc `git switch main` nếu đã có).
- `git merge --no-ff codex/phase4-project-state -m "Merge HBD versioned controllers (v0–v5) into main"`.
- Chạy lại bước 2 trên `main`. Phải qua hết.
- `git push origin main`. **Không `--force`.**
- Giữ nguyên nhánh `codex/phase4-project-state` trên remote, không xóa.

## Ràng buộc

- **Không `--force`, không `reset --hard` trên nhánh đã push, không xóa nhánh remote.**
- **Không đọc hay in nội dung `kaggle_api.txt`.** Không nộp Kaggle.
- **Không sửa `starter-kit/`.** Không di chuyển hay đổi tên tệp trong `research/`, `reports/`, `kaggle_submission/`.
- **Không chạy lượt mô phỏng dài trong prompt này.** Chỉ chạy test khớp lệnh (2.016 bước) và test đơn vị.
- **Giữ ghi nguồn và giấy phép Apache-2.0 của HBD** trong mã và notebook.

## Kết quả cần trả về

1. Kết quả bước 0 (repo private hay public).
2. Kết quả test và khớp lệnh: số bước, tòa, SHA-256 notebook.
3. Đường dẫn `reports/repo/publish_manifest.md`, số tệp và tổng dung lượng đã commit, các tệp bị loại và lý do.
4. Cách giải xung đột khi rebase, nếu có.
5. Mã commit trên `codex/phase4-project-state` và commit merge trên `main`, cùng xác nhận đã push.

## Tự kiểm tra trước khi báo xong

- [ ] Repo không public khi push.
- [ ] Không có `kaggle_api.txt`, `Tham_khao/`, `.agents/`, `experiments/**` (ngoài manifest cho phép) trong commit.
- [ ] Quét bí mật sạch.
- [ ] Test và khớp lệnh v0–v3 qua trên `main`.
- [ ] `README.md` trên `main` có bảng lịch sử phiên bản và bản tốt nhất 0.00944.
- [ ] Không có lệnh force push nào được chạy.
