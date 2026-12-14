# Kế hoạch hợp nhất Smart Buildings

**Bước 1 · Đã duyệt, thực hiện đợt 1 của bước 2** · 14/12/2026 · Nhánh `refactor/hop-nhat` từ `origin/main` ở `8d7e4fa`.
Kiểm kê chụp trước khi gom mã. Các bảng nhánh và worktree giữ nguyên mốc đó. Đợt 1 chỉ lưu nguồn dễ mất, tách v23 và T11, kiểm tra tương đương và cập nhật sổ. Các track còn lại chờ duyệt đợt 2.

[Kết quả T11](#ket-qua-t11) · [Kiểm kê Git](#kiem-ke) · [Chọn nguồn](#chon-nguon) · [Cây đích](#cay-dich) · [Tên phiên bản](#ten-phien-ban) · [Rủi ro](#rui-ro) · [Từng tệp](#tung-tep) · [SHA-256](#ma-bam)

<a id="ket-qua-t11"></a>

## v23d + T11 1,5 K đã hoàn tất 11 ca để dành

| Bản | Tập để dành K2 pha 2 | So với v6 | So với v23d (H2) | Thắng / hòa / thua so với H2 | Tiêu chí | Kaggle public |
|---|---:|---:|---:|---|---|---|
| **v23d + T11 1,5 K** | **0.01021239** | **−1.184%** | **−0.203%** | **8 thắng, 2 hòa, 1 thua** | **Đạt 5/5** | **Chưa có điểm** |

Điểm thấp hơn tốt hơn. Mỗi ca dài **7 ngày**, tương ứng 2.016 bước với seed 73001. Tính lại trung bình từ 11 ca được 0.0102123931, so với 0.0103347864 của v6 và 0.0102331786 của H2. Mức thay đổi bằng 100 × (điểm trung bình bản thử / điểm trung bình đối chứng − 1). Hai ca hòa có cùng SHA-256 chuỗi lệnh. Ca thua H2 là `building_1000/atlanta_1` (+0.226%).

Cả năm điều kiện đều đạt. Điểm giảm 1.184% so với v6 và 2.066% so với v23a, vượt hai ngưỡng 0.5% và 0.2%. So với v6, mức tăng lớn nhất mỗi ca là 0.775% (trần 1%), 10/11 ca tốt hơn (yêu cầu 8) và phạt tiện nghi tăng bằng 1.238% phần tiết kiệm (trần 35%).

**Giới hạn của kết quả.** Trong phép thử riêng **10 ngày** trên 8 ca với nền **v6**, lợi ích của T11 còn **−0.096%** (−0.0963% trước làm tròn, seed 74112). Cần đo riêng v23d + T11 mới biết hiệu quả sau 10 ngày. Hai tòa 1017 và 1011 từng được dùng để chọn bộ ấm của T6. Trong nhóm lạnh, chỉ `minneapolis_3` có dải thời tiết mới.

Nguồn của 11 ca là `origin/track/t10` ở `db53c1a` · [Báo cáo K2](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/db53c1aed8aa2c02c4d0f41f8cd1d9e1609fbe31/reports/tracks/t10_k2p2t11.md) · [Dữ liệu từng ca](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/db53c1aed8aa2c02c4d0f41f8cd1d9e1609fbe31/reports/tracks/t10_k2p2t11.json). Đối chiếu với [báo cáo hồi phục](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/05769d6e74a83c7a4d84070855175453db6e0ac6/reports/tracks/t11_recovery.md) và [bảng 10 ngày](https://github.com/ManhTanTran/neurips-2026-smart-buildings-planning/blob/05769d6e74a83c7a4d84070855175453db6e0ac6/reports/tracks/t11_recovery/tong_hop.csv) ở `05769d6`.

Ở mốc `8d7e4fa`, sổ hiện tại chưa có dòng riêng cho tổ hợp này. Khi sinh sổ, ghi kết quả trên vào tập để dành. Chỉ trường trạng thái Kaggle còn `PENDING`, điểm công khai để trống. Phiên chạy trên Kaggle CPU là phép đánh giá nội bộ.

## Những quyết định đã duyệt

1. Lấy bản đã công bố và khớp SHA trước. Bổ sung có chọn lọc bản chưa commit, nhất là v23a/b/c, T11 trên v23c, công cụ v23, T12 và T14. Băm lại các tệp đó trước khi sao chép vì worktree nguồn có thể thay đổi.
2. Giữ v23d theo H2 khóa trên T10. Tách T11 nhận biết phòng trống khỏi T11 tính trước. Giữ bộ đổi thời tiết riêng cho tới khi chứng minh khớp từng byte.
3. Chỉ lấy phần thí nghiệm và báo cáo của T15 theo phạm vi bên dưới. Tách nghiên cứu ML HBD cũ khỏi mã chính. Giữ T9 làm nguồn duy nhất cho bộ lập kế hoạch ban đêm.
4. Giữ lịch sử chấm điểm, giấy phép và mã kiểm chứng. Để gói mô phỏng, dữ liệu thô và bản sinh trùng ở nguồn, ghi vị trí và SHA-256. Chưa đề nghị xóa nhánh, worktree hoặc dữ liệu gốc.

<a id="kiem-ke"></a>

## Kiểm kê Git

Đã chạy `git fetch origin "+refs/heads/*:refs/remotes/origin/*"` và đối chiếu `git ls-remote --heads origin`. **42 nhánh cục bộ có sẵn, 1 nhánh mới, 24 nhánh trên GitHub, 42 worktree** kể cả một checkout tách HEAD. Số liệu dưới đây chụp trước commit kế hoạch, sau khi tạo nhánh mới.

- **5 nhánh có tổng cộng 10 commit khác nhau chưa có trên GitHub.** Đếm theo khả năng truy ngược từ toàn bộ `origin/*`. Hai commit của `research/v23c_dev14` cũng có ở `research/v23c_margin`. Nhiều tệp đã được đưa lên main qua commit khác.
- **T8, T10, T11 và T11-occupancy đã có trên GitHub** ở chính SHA cục bộ. `track/t12` chưa có nhánh cùng tên trên GitHub. Commit đầu nhánh đã có trong main. Còn 57 tệp chưa được lưu vào commit.
- **9 worktree có thay đổi**, tổng cộng 649 lượt tệp, 632 đường dẫn khác nhau. Checkout chính hiển thị 199 mục khi Git gộp thư mục, gồm 10 tệp sửa và 414 tệp mới khi mở hết. T12 có 56 tệp dưới `research/t12/` và `kaggle_submission/t12_p1_v23c.ipynb`.
- **9 đầu nhánh khác nhau có xung đột** với main theo `git merge-tree`. Phép thử chỉ tính kết quả hợp nhất, không thay đổi nhánh hay vùng làm việc. Tên tệp xung đột có ở bảng riêng.

### Các commit chưa có trên GitHub

| Nhánh cục bộ | Số commit | SHA từ mới về cũ |
|---|---|---|
| cleanup/repo | 1 | `588319c` |
| research/v23c_dev14 | 2 | `4ba2330` · `2b02fee` |
| research/v23c_margin | 3 | `18f9e21` · `4ba2330` · `2b02fee` |
| research/v23c_risk | 3 | `652ac2e` · `f08f9df` · `02bdacf` |
| research/v23c_rls | 3 | `42adcb4` · `8c15151` · `83bf5d2` |

Hai bảng nhánh dùng `origin/main` tại `8d7e4fa` làm mốc. Cột **Riêng / thiếu** là số commit chỉ nhánh có / chỉ main có. **A/M/D** đếm đường dẫn thêm, sửa, xóa từ tổ tiên chung đến đầu nhánh, tách đổi tên thành xóa và thêm. **XĐ** đếm tệp xung đột. Phụ lục A liệt kê từng đường dẫn và quyết định. Cột **WT** chỉ thay đổi chưa commit, mã W dẫn tới bảng worktree. Dấu — là không có worktree tương ứng.

**GitHub** ghi “khớp” nếu cùng tên và SHA, “đã có” nếu commit thuộc lịch sử của một nhánh khác trên GitHub, “riêng N” nếu còn N commit cục bộ. Nhánh cục bộ `main` chậm 6 commit. HEAD checkout chính `ac339b3` có trong lịch sử T15 dù khác nhánh cùng tên trên GitHub.

### Nhánh cục bộ

| Nhánh | HEAD | Riêng / thiếu | A/M/D | XĐ | GitHub | WT · tệp |
|---|---|---|---|---|---|---|
| `cleanup/repo` | `588319c` | 1 / 6 | 10/6/15 | 1 | riêng 1 | W41 · 0 |
| `codex/fan-pressure-pilot` | `539388b` | 0 / 31 | 0/0/0 | 0 | đã có | W02 · 0 |
| `codex/hws-coil-pilot` | `64ad54b` | 0 / 58 | 0/0/0 | 0 | đã có | W04 · 0 |
| `codex/phase4-project-state` | `ac339b3` | 1 / 82 | 76/1/0 | 12 | đã có | W01 · 424 |
| `codex/pw-pilot` | `faf6273` | 0 / 30 | 0/0/0 | 0 | đã có | W05 · 0 |
| `codex/v6-fan-pressure` | `fd415fd` | 0 / 26 | 0/0/0 | 0 | đã có | W33 · 0 |
| `codex/v6-geometry-pilot` | `8c2a2b1` | 0 / 33 | 0/0/0 | 0 | đã có | W34 · 0 |
| `codex/v6-preflush-duration` | `9634a12` | 0 / 10 | 0/0/0 | 0 | đã có | W35 · 0 |
| `codex/v6-preflush-rule` | `7dd910f` | 0 / 9 | 0/0/0 | 0 | đã có | W36 · 0 |
| `codex/v6-sat-midpoint` | `ed802c8` | 0 / 14 | 0/0/0 | 0 | đã có | W37 · 0 |
| `codex/world-model-preflush` | `ce23342` | 0 / 32 | 0/0/0 | 0 | đã có | W39 · 0 |
| `docs/experiment-flow` | `1bf88ac` | 0 / 5 | 0/0/0 | 0 | khớp | — |
| `docs/flow-diem-v23` | `ee9f179` | 0 / 3 | 0/0/0 | 0 | khớp | W42 · 0 |
| `docs/hvac-experiments` | `5b7e344` | 0 / 23 | 0/0/0 | 0 | đã có | W03 · 0 |
| `main` | `da778c9` | 0 / 6 | 0/0/0 | 0 | đã có | W38 · 17 |
| `refactor/hop-nhat` | `8d7e4fa` | 0 / 0 | 0/0/0 | 0 | đã có | W40 · 0 |
| `research/v23c-main-scores` | `8d7e4fa` | 0 / 0 | 0/0/0 | 0 | đã có | W29 · 0 |
| `research/v23c-summary` | `8d7e4fa` | 0 / 0 | 0/0/0 | 0 | khớp | — |
| `research/v23c_dev14` | `4ba2330` | 7 / 6 | 18/0/0 | 1 | riêng 2 | W23 · 11 |
| `research/v23c_frost` | `666e739` | 5 / 6 | 7/0/0 | 0 | đã có | W24 · 15 |
| `research/v23c_heating` | `666e739` | 5 / 6 | 7/0/0 | 0 | đã có | W25 · 51 |
| `research/v23c_lead` | `666e739` | 5 / 6 | 7/0/0 | 0 | đã có | W26 · 16 |
| `research/v23c_margin` | `18f9e21` | 8 / 6 | 23/0/0 | 2 | riêng 3 | W27 · 0 |
| `research/v23c_oat` | `666e739` | 5 / 6 | 7/0/0 | 0 | đã có | W28 · 14 |
| `research/v23c_risk` | `652ac2e` | 8 / 6 | 21/0/0 | 2 | riêng 3 | W30 · 0 |
| `research/v23c_rls` | `42adcb4` | 8 / 6 | 21/0/0 | 2 | riêng 3 | W31 · 0 |
| `research/v23c_seeds` | `666e739` | 5 / 6 | 7/0/0 | 0 | đã có | W32 · 44 |
| `track/t1` | `b3616bf` | 5 / 9 | 11/2/0 | 0 | khớp | W06 · 0 |
| `track/t2` | `1523da3` | 6 / 9 | 6/1/0 | 0 | khớp | W13 · 0 |
| `track/t3` | `de70e93` | 1 / 9 | 2/0/0 | 0 | khớp | W14 · 0 |
| `track/t4` | `ea3f78e` | 1 / 9 | 2/0/0 | 0 | khớp | W15 · 0 |
| `track/t5` | `cb2a9e9` | 5 / 9 | 17/1/0 | 0 | khớp | W16 · 0 |
| `track/t6` | `666e739` | 5 / 6 | 7/0/0 | 0 | khớp | W18 · 0 |
| `track/t6-kaggle` | `cf91502` | 5 / 6 | 9/1/0 | 3 | khớp | W19 · 0 |
| `track/t7` | `1b2e8d7` | 1 / 9 | 2/0/0 | 0 | khớp | W20 · 0 |
| `track/t8` | `29050d6` | 4 / 6 | 12/1/0 | 0 | khớp | W21 · 0 |
| `track/t9` | `15e4c62` | 6 / 6 | 10/0/0 | 0 | khớp | W22 · 0 |
| `track/t10` | `db53c1a` | 8 / 4 | 44/0/0 | 0 | khớp | W07 · 0 |
| `track/t11` | `10416bc` | 1 / 4 | 7/0/0 | 0 | khớp | W08 · 0 |
| `track/t11-occupancy` | `05769d6` | 2 / 4 | 33/0/0 | 0 | khớp | W09 · 0 |
| `track/t12` | `17d5506` | 0 / 2 | 0/0/0 | 0 | đã có | W10 · 57 |
| `track/t13` | `dc450bb` | 1 / 2 | 14/0/0 | 0 | khớp | W11 · 0 |
| `track/t15` | `1bc89cd` | 2 / 82 | 162/1/0 | 12 | khớp | W12 · 0 |

### Nhánh GitHub

Tất cả 24 nhánh sau đều đã có trên GitHub. WT tính tại cùng SHA, kể cả checkout tách HEAD. Thay đổi cục bộ ở SHA khác nằm trong bảng trên.

| Nhánh | HEAD | Riêng / thiếu | A/M/D | XĐ | WT cùng SHA · tệp |
|---|---|---|---|---|---|
| `origin/codex/phase4-project-state` | `5f7dbd6` | 0 / 77 | 0/0/0 | 0 | — |
| `origin/docs/experiment-flow` | `1bf88ac` | 0 / 5 | 0/0/0 | 0 | — |
| `origin/docs/flow-diem-v23` | `ee9f179` | 0 / 3 | 0/0/0 | 0 | W42 · 0 |
| `origin/feat/ml-hbd-phase0-7` | `b2598ab` | 1 / 84 | 95/0/0 | 6 | W17 · 0 |
| `origin/main` | `8d7e4fa` | 0 / 0 | 0/0/0 | 0 | W29 · 0, W40 · 0 |
| `origin/research/v23c-summary` | `8d7e4fa` | 0 / 0 | 0/0/0 | 0 | W29 · 0, W40 · 0 |
| `origin/track/t1` | `b3616bf` | 5 / 9 | 11/2/0 | 0 | W06 · 0 |
| `origin/track/t2` | `1523da3` | 6 / 9 | 6/1/0 | 0 | W13 · 0 |
| `origin/track/t3` | `de70e93` | 1 / 9 | 2/0/0 | 0 | W14 · 0 |
| `origin/track/t4` | `ea3f78e` | 1 / 9 | 2/0/0 | 0 | W15 · 0 |
| `origin/track/t5` | `cb2a9e9` | 5 / 9 | 17/1/0 | 0 | W16 · 0 |
| `origin/track/t6` | `666e739` | 5 / 6 | 7/0/0 | 0 | W18 · 0, W24 · 15, W25 · 51, W26 · 16, W28 · 14, W32 · 44 |
| `origin/track/t6-kaggle` | `cf91502` | 5 / 6 | 9/1/0 | 3 | W19 · 0 |
| `origin/track/t7` | `1b2e8d7` | 1 / 9 | 2/0/0 | 0 | W20 · 0 |
| `origin/track/t8` | `29050d6` | 4 / 6 | 12/1/0 | 0 | W21 · 0 |
| `origin/track/t9` | `15e4c62` | 6 / 6 | 10/0/0 | 0 | W22 · 0 |
| `origin/track/t10` | `db53c1a` | 8 / 4 | 44/0/0 | 0 | W07 · 0 |
| `origin/track/t11` | `10416bc` | 1 / 4 | 7/0/0 | 0 | W08 · 0 |
| `origin/track/t11-occupancy` | `05769d6` | 2 / 4 | 33/0/0 | 0 | W09 · 0 |
| `origin/track/t13` | `dc450bb` | 1 / 2 | 14/0/0 | 0 | W11 · 0 |
| `origin/track/t14` | `4fd342c` | 1 / 0 | 7/1/0 | 0 | — |
| `origin/track/t15` | `1bc89cd` | 2 / 82 | 162/1/0 | 12 | W12 · 0 |
| `origin/track/v21-v24-tung-ban` | `1223259` | 7 / 6 | 13/1/0 | 0 | — |
| `origin/track/v22-v24` | `f7c6a82` | 1 / 6 | 13/0/0 | 0 | — |

### Worktree

Tên rút gọn là thư mục chứa checkout trong vùng worktree của Codex. Ba checkout trong thư mục dự án dùng tiền tố “Dự án”. Đường dẫn `wt-refactor` trong thư mục dự án là liên kết thư mục tới checkout mới cùng tên do Codex quản lý, chỉ đếm một lần. Số tệp sửa / mới lấy từ `git --no-optional-locks status --porcelain=v1 -uall` sau khi loại đường dẫn nhạy cảm. Không tính tệp bị Git bỏ qua, kho starter riêng hay thư mục kết quả nằm ngoài worktree.

| Mã | Vị trí | Nhánh hoặc trạng thái | HEAD | Sửa / mới | GitHub |
|---|---|---|---|---|---|
| W01 | Dự án / checkout chính | `codex/phase4-project-state` | `ac339b3` | 10 / 414 | đã có |
| W02 | fan-pressure | `codex/fan-pressure-pilot` | `539388b` | 0 / 0 | đã có |
| W03 | hvac-studies | `docs/hvac-experiments` | `5b7e344` | 0 / 0 | đã có |
| W04 | hws-coil | `codex/hws-coil-pilot` | `64ad54b` | 0 / 0 | đã có |
| W05 | pw-pilot | `codex/pw-pilot` | `faf6273` | 0 / 0 | đã có |
| W06 | t1 | `track/t1` | `b3616bf` | 0 / 0 | khớp |
| W07 | t10 | `track/t10` | `db53c1a` | 0 / 0 | khớp |
| W08 | t11 | `track/t11` | `10416bc` | 0 / 0 | khớp |
| W09 | t11-occupancy | `track/t11-occupancy` | `05769d6` | 0 / 0 | khớp |
| W10 | t12 | `track/t12` | `17d5506` | 0 / 57 | đã có |
| W11 | t13 | `track/t13` | `dc450bb` | 0 / 0 | khớp |
| W12 | t15 | `track/t15` | `1bc89cd` | 0 / 0 | khớp |
| W13 | t2 | `track/t2` | `1523da3` | 0 / 0 | khớp |
| W14 | t3 | `track/t3` | `de70e93` | 0 / 0 | khớp |
| W15 | t4 | `track/t4` | `ea3f78e` | 0 / 0 | khớp |
| W16 | t5 | `track/t5` | `cb2a9e9` | 0 / 0 | khớp |
| W17 | t5-feat | HEAD tách · ML HBD | `b2598ab` | 0 / 0 | đã có |
| W18 | t6 | `track/t6` | `666e739` | 0 / 0 | khớp |
| W19 | t6-kaggle | `track/t6-kaggle` | `cf91502` | 0 / 0 | khớp |
| W20 | t7 | `track/t7` | `1b2e8d7` | 0 / 0 | khớp |
| W21 | t8 | `track/t8` | `29050d6` | 0 / 0 | khớp |
| W22 | t9 | `track/t9` | `15e4c62` | 0 / 0 | khớp |
| W23 | v23c_dev14 | `research/v23c_dev14` | `4ba2330` | 0 / 11 | riêng 2 |
| W24 | v23c_frost | `research/v23c_frost` | `666e739` | 0 / 15 | đã có |
| W25 | v23c_heating | `research/v23c_heating` | `666e739` | 0 / 51 | đã có |
| W26 | v23c_lead | `research/v23c_lead` | `666e739` | 0 / 16 | đã có |
| W27 | v23c_margin | `research/v23c_margin` | `18f9e21` | 0 / 0 | riêng 3 |
| W28 | v23c_oat | `research/v23c_oat` | `666e739` | 0 / 14 | đã có |
| W29 | v23c_report | `research/v23c-main-scores` | `8d7e4fa` | 0 / 0 | đã có |
| W30 | v23c_risk | `research/v23c_risk` | `652ac2e` | 0 / 0 | riêng 3 |
| W31 | v23c_rls | `research/v23c_rls` | `42adcb4` | 0 / 0 | riêng 3 |
| W32 | v23c_seeds | `research/v23c_seeds` | `666e739` | 0 / 44 | đã có |
| W33 | v6-fan-pressure | `codex/v6-fan-pressure` | `fd415fd` | 0 / 0 | đã có |
| W34 | v6-geometry | `codex/v6-geometry-pilot` | `8c2a2b1` | 0 / 0 | đã có |
| W35 | v6-preflush-duration | `codex/v6-preflush-duration` | `9634a12` | 0 / 0 | đã có |
| W36 | v6-preflush-rule | `codex/v6-preflush-rule` | `7dd910f` | 0 / 0 | đã có |
| W37 | v6-sat-midpoint | `codex/v6-sat-midpoint` | `ed802c8` | 0 / 0 | đã có |
| W38 | v7-budget | `main` | `da778c9` | 0 / 17 | đã có |
| W39 | world-model-preflush | `codex/world-model-preflush` | `ce23342` | 0 / 0 | đã có |
| W40 | wt-refactor | `refactor/hop-nhat` | `8d7e4fa` | 0 / 0 | đã có |
| W41 | Dự án / wt-cleanup | `cleanup/repo` | `588319c` | 0 / 0 | riêng 1 |
| W42 | Dự án / wt-flow | `docs/flow-diem-v23` | `ee9f179` | 0 / 0 | khớp |

Số commit riêng, số tệp thay đổi và xung đột của từng worktree theo đúng dòng nhánh và SHA bên trên. W17 tương ứng `origin/feat/ml-hbd-phase0-7`. Mọi worktree đều có 0 tệp staged ở thời điểm chụp.

### Từng xung đột với main

| Nhánh ở đầu so sánh | Tệp xung đột |
|---|---|
| `cleanup/repo` | `README.md` |
| `codex/phase4-project-state`<br>`track/t15` | `README.md`<br>`docs/ARCHITECTURE.md`<br>`docs/VERSIONS.md`<br>`hvac/policies/v1_modular/dispatch.py`<br>`hvac/registry.py`<br>`hvac/versions.json`<br>`reports/versions/v3.md`<br>`reports/versions/v4.md`<br>`reports/versions/v5.md`<br>`research/energy/breakdown.py`<br>`tools/build_notebook.py`<br>`tools/update_versions.py` |
| `research/v23c_dev14` | `reports/tracks/v23c_margin.md` |
| `research/v23c_margin` | `reports/tracks/v23c_margin.md`<br>`research/energy/v23c_margin/dev14/dev14_D.py` |
| `research/v23c_risk` | `reports/tracks/dev14_B.md`<br>`research/energy/v23c_risk/dev14_B.py` |
| `research/v23c_rls` | `reports/tracks/dev14_C.md`<br>`research/energy/v23c_rls/audit_dev14_C.py` |
| `track/t6-kaggle` | `reports/tracks/t6.json`<br>`reports/tracks/t6.md`<br>`research/energy/tune_v16.py` |
| `origin/feat/ml-hbd-phase0-7` | `.gitignore`<br>`README.md`<br>`reports/eda/data_inventory.json`<br>`reports/eda/report.md`<br>`research/eda/inspect_data.py`<br>`research/eda/plot_distributions.py` |

<a id="chon-nguon"></a>

## Chọn nguồn khi có nhiều bản

| Phạm vi | Bản chọn và lý do |
|---|---|
| Lịch sử cũ | Giữ `origin/main` cho mã chung, mô tả, cấu hình và bảng phiên bản. `ac339b3` nằm trong T15, 64/77 đường dẫn thay đổi ở mốc này đã trùng main. Không đưa bản v0–v5 ở W01 đè lên sổ v0–v20. |
| Dọn tài liệu | Dùng `cleanup/repo` để tách `docs/PHASE_HISTORY.md` và chuyển tám tài liệu cũ vào `docs/archive/`. Áp dụng sửa liên kết trên nội dung main. Giữ phần v23c A–H, khối sinh tự động và hình SVG do công cụ EDA sinh ra. |
| T1, T2, T5 | Giữ mã từng họ v11, v12, v15a–e. Cả ba nhánh định nghĩa `extend_notebook` với tham số khác nhau. Giữ công cụ nền trên main, tách phần ghép theo từng bên gọi trước khi thử gộp. T1 còn trì hoãn import P2 trong `tools/parity.py`. |
| T3, T4, T7 | Giữ từng cặp báo cáo và JSON để lưu trần tiết kiệm và lý do dừng. Không tạo policy cho phân tích chưa có mã điều khiển. |
| T6 và T6 Kaggle | Cả 7 tệp T6 trùng main. Giữ báo cáo chốt 166/180 lượt cùng `tune_v16.py` trên main. Chỉ ghép hỗ trợ Linux và đóng gói từ `cf91502` sau kiểm thử. `breakdown.py` trên T8 và T6 Kaggle có cùng blob, xét thay đổi import một lần. |
| T8, T9, T13 | T8 cung cấp bộ xả nhiệt cuối tuần. T9 `15e4c62` là nguồn `v22_night_planner/policy.py`, trùng blob ở T13. Giữ báo cáo dừng T9, lấy riêng thí nghiệm N2, notebook, biên nhận và test của T13. |
| T10, T11 | T10 `db53c1a` cung cấp H2 và tổ hợp đã chấm. Dùng `05769d6` cho nghiên cứu phòng trống, `10416bc` cho tính trước 1–3 giờ. Chọn một báo cáo chính cho mỗi hướng và liên kết các mốc, dữ liệu gốc theo pha. |
| T12 | Lấy từ W10, giữ nguyên bố cục P0/P1 trước khi đổi đường dẫn tương đối. Đưa bảng gọn vào báo cáo T12, giữ riêng notebook nộp và notebook chạy CPU. |
| T14 | Bảy tệp `reports/t14/` của W01 khớp nhánh GitHub `4fd342c`. Dùng nguồn Git, bổ sung ba nhóm mã, test, notebook, báo cáo từ W01. Chỉ gộp liên kết cần thiết vào README. |
| T15 | Chỉ xét 85 đường dẫn `t15/` và `reports/tracks/t15*` ở `1bc89cd`. Loại 77 đường dẫn chung với `ac339b3` và notebook v23a ngoài phạm vi. Lấy v23a từ W01. Giữ T11 trên v23a từ `t15/references/`. O dùng nhãn tương lai nên chỉ lưu làm đối chứng. Báo cáo cần NPZ ngoài kho để tái tạo. |
| ML HBD | Tách mã và test có giá trị từ `origin/feat/ml-hbd-phase0-7` vào khu nghiên cứu riêng. Giữ riêng giấy phép, bảng số liệu và notebook lịch sử. Không thay EDA, đánh dấu kết quả lịch sử tách khỏi T5 và không dùng MarkerHBD. |
| v23c, dev14 | Chọn main cho các tệp đã có. Ba script B/C/D trên nhánh cũ trỏ vào thư mục máy cá nhân. Bản main dùng đường dẫn tương đối. W23–W32 bổ sung có chọn lọc kiểm thử tổ hợp và bằng chứng gọn, bỏ thư mục chạy sinh lại được. Theo dõi A, D1 theo đúng ID, bỏ qua số giả trong log. |
| Dò mô phỏng | Cả 13 tệp thêm ở `origin/track/v22-v24` trùng bản `1223259`. Chọn `origin/track/v21-v24-tung-ban` vì có thêm bảng Kaggle. |
| W01 và W38 | 17 tệp cấu hình trùng nhau khi đối chiếu nội dung, đã có một tệp trên main. Chọn W01 cho 16 tệp còn lại, giữ cấu hình chính nếu đã có. Loại công cụ cá nhân và bản sinh trùng. |

<a id="cay-dich"></a>

## Cây đích đề xuất

```text
.
├── README.md
├── configs/
├── hvac/
│   ├── registry.py
│   ├── versions.json
│   └── policies/                 # mỗi phiên bản một thư mục, giữ giấy phép tại v0
├── research/
│   ├── energy/                   # mã đang được import, các nhóm v23c
│   ├── t1/ … t15/                # chỉ các track có thí nghiệm
│   ├── t11_lookahead/            # đo trần tính trước
│   ├── t11_occupancy/            # thử nghiệm nới biên
│   └── ml_hbd/                   # thí nghiệm lịch sử biệt lập
├── tools/                        # đóng gói, so lệnh, sinh báo cáo và tài liệu
├── tests/                        # kiểm thử theo mô-đun và track
├── notebooks/                    # nghiên cứu và phép đo CPU
├── kaggle_submission/            # notebook nộp nguyên byte và mục lục
├── experiments/                  # manifest, dữ liệu gọn đã khóa
├── reports/
│   ├── tracks/                   # báo cáo chính và bảng theo từng track
│   └── v23c/                     # tổng hợp A–H và điểm theo ID
└── docs/
    ├── VERSIONS.md
    ├── FLOW.md
    ├── experiments/
    └── archive/
```

Giữ nguyên các thư mục hiện hữu khác. Chỉ di chuyển mã sau khi rà import, đường dẫn tương đối và công cụ đóng gói. Riêng T15 cần kiểm tra `t15/sha256.json`, lệnh tái tạo cùng đường dẫn tới notebook tham chiếu trước khi chuyển vào `research/t15/`. Giữ nguyên tên tệp notebook đã nộp.

<a id="ten-phien-ban"></a>

### Bảng đổi tên và ánh xạ

| Tên cũ hoặc tên tệp | Tên tra cứu mới | Nguồn chuẩn |
|---|---|---|
| v21 của T8 | `T8/v21_weekend_flush` | `29050d6` |
| v22 của T9 | `T9/v22_night_planner` | `15e4c62` |
| v24 của T10 | `T10/v24_regime_tuned` | `db53c1a`, khung đổi bộ dùng cho H2 |
| `v21_submission.ipynb` | S21 | `1223259` |
| `v22_submission.ipynb` | S22 | `1223259` |
| `v23_submission.ipynb` | S23 | `1223259` |
| `v23b_submission.ipynb` | S23b | `1223259`, tách khỏi v23b khối nhiệt |
| `v24_submission.ipynb` | S24 | `1223259` |
| `v23a_regime_full.ipynb` | v23a | W01, ngưỡng −16 °C |
| `v23b_regime_mass.ipynb` | v23b | W01, nhóm khối nhiệt |
| `v23c_t6_g01_02.ipynb` | v23c | W01, v6 và 8 hằng số T6 g01-02 |
| `v23d_h2_locked.ipynb` | v23d (H2) | T10, bộ ấm v23c, lạnh T10, ngưỡng −5 °C, trễ 4 K |
| `v23d_t6_warm_t10_cold.ipynb` | v23d (H2), cách đóng gói khác | W01, giữ nguyên byte và so với bản khóa |
| T11 / T11b trong FLOW | T11 tính trước / T11 phòng trống | `10416bc` / `05769d6` |
| `t11_v23d_1p5k.ipynb` | v23d + T11 1,5 K | `db53c1a`, hàng kết quả đầu tài liệu |

### Nguồn điểm và cách cập nhật

Ghi tên, nền, track, trạng thái, tệp, SHA-256, mã bài nộp và điểm vào [hvac/versions.json](../hvac/versions.json). Tách bốn trường train, dev, tập để dành và Kaggle public. Dùng [update_versions.py](../tools/update_versions.py) sinh [VERSIONS](VERSIONS.md), phần kết quả README và mục lục notebook. [build_flow.py](../tools/build_flow.py) đọc sổ phiên bản và quan hệ từ [flow.json](experiments/flow.json) để sinh [FLOW](FLOW.md). Bảng sau ghi nguồn đối chiếu tại thời điểm kiểm kê.

| Bản | Kaggle public | Bằng chứng hiện có |
|---|---:|---|
| v6 rule | 0.00941 | [kaggle-results.md](experiments/kaggle-results.md), bài 59612289 |
| v12 | 0.00940 | Cùng sổ, xác nhận ngày 12/12 |
| v23a, v23b, v23c | 0.00931, 0.00939, 0.00936 | [FLOW](FLOW.md) và dữ liệu luồng trên main, chưa có trong sổ Kaggle trên main |
| v23a + T11 | 0.00930 | Chủ dự án xác nhận bài 59816477. Không gán cho A của dev14 |
| v23c + T11 | 0.00934 | Chủ dự án xác nhận bài 59840485 bằng ảnh Kaggle |
| v23c + T13-N2 | 0.00937 | T13 `dc450bb`, `reports/tracks/t13_submission.json`, bài 59833911 |
| S22, S23b, S24 | 0.00937, 0.00938, 0.00937 | `docs/experiments/kaggle-results.md` tại `1223259` |
| v23d + T11 1,5 K | — | Chưa có điểm Kaggle. Dùng kết quả 7 ngày cho tập để dành |

[Biên nhận A và D1](../reports/v23c/kaggle.csv) trên main đang chờ điểm lần lượt cho 59854779 và 59847507. Kiểm tra lại `origin/main` trước khi ghi sổ, tránh ghi đè cập nhật của phiên khác. Chỉ gán ID hoặc điểm khi có nguồn phù hợp.

### Notebook đối chiếu hành vi

Mã băm tính trên byte nguồn. W01 là bản trên đĩa, SHA commit chỉ nguồn lấy blob Git. v23a và v23c khớp hai giá trị đã khóa. Cả H2 và H2 + T11 trên W01 đều khớp từng byte với T10. Bản v23a trong cây T15 cũng khớp W01 nhưng nằm ngoài phạm vi lấy từ nhánh đó.

| Bản | Nguồn | Đường dẫn | SHA-256 |
|---|---|---|---|
| v6 | `8d7e4fa` | `kaggle_submission/v6_rule.ipynb` | `e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b` |
| v23a | W01 | `kaggle_submission/v23a_regime_full.ipynb` | `c9ccdac6bf2820c5c60090684661b548231643944c6c503047f1e66bcb024d6c` |
| v23b | W01 | `kaggle_submission/v23b_regime_mass.ipynb` | `a45f97a9660e184f559457b8964c132332ac2f17c045083a63377670ff33cafa` |
| v23c | W01 | `kaggle_submission/v23c_t6_g01_02.ipynb` | `e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e` |
| v23d | `db53c1a` | `kaggle_submission/v23d_h2_locked.ipynb` | `229ad7afcffc78a43970323f9d93d8ddb4bde869d90e09a22272bfec6669d59a` |
| v6 + T11, phiên CPU | `05769d6` | `notebooks/t11_recovery_v6-t11.ipynb` | `6f9952dcbeffc6589d217db4816febd78fbf671a74c52d3c91ee4241f455c1e1` |
| v23a + T11 | `1bc89cd` | `t15/references/t11_v23a_1p5k.ipynb` | `31cc6f74dfa2c109e6efbd41f8773ef6e33b55c96f6ce5a83c5229f59a6f44af` |
| v23c + T11 | W01 | `kaggle_submission/t11_v23c_1p5k.ipynb` | `f95a851a9a762a7c2efa0e226e5133bce73166de7d0910b715c92e666ac0cc03` |
| v23d + T11 | `db53c1a` | `kaggle_submission/t11_v23d_1p5k.ipynb` | `44365cdde1dda463cd8a559ce7283c7dce626a592863735042b1acba4fe7e4ae` |

<a id="rui-ro"></a>

## Rủi ro và kiểm tra

| Rủi ro | Biện pháp trước khi nhận thay đổi |
|---|---|
| Mất hành vi khi thiếu cảm biến | v23a lọc từng số đo không hữu hạn rồi dùng phần còn lại. H2 chỉ cập nhật khi có số đo và tất cả hữu hạn. Kiểm cả một AHU bị NaN xen với AHU còn dữ liệu, tất cả NaN, lần đầu, đổi qua hai biên và reset. |
| T11 dùng sai cấu hình | `T11OccupancyPolicy` tại `05769d6` mặc định `EXTRA_K = 0.5`. Các bản nộp đối chiếu dùng 1,5 K. Kiểm riêng ghi nhớ người, thời điểm nới, phòng trống, reset và thứ tự gọi lớp cha. Phiên v6 hồi phục có cửa sổ đo riêng. |
| Đổi lệnh dù điểm có vẻ giống | Sau duyệt, đối chiếu notebook gốc với v6, v23a/b/c/d và từng tổ hợp T11 có notebook trên ít nhất 2.016 bước giả mỗi bản. So tập khóa, dtype, shape và từng byte cả lệnh liên tục lẫn rời rạc. Giữ nguyên hằng số và thứ tự tính. Sai một byte thì hoàn nguyên phần đang thực hiện, báo nguyên nhân, không nới sai số. |
| Mất bằng chứng hoặc nhầm điểm | Kiểm SHA trước và sau, tách điểm theo tập và ID. Không suy từ chạy CPU sang bảng công khai. Giữ SHA của tệp nặng ngoài kho. Thử import, JSON, liên kết, đường dẫn tuyệt đối và ngưỡng 1.000.000 byte sau mỗi đợt. |
| Xung đột ngầm khi lấy từng tệp | Không merge trọn nhánh. Từng commit chỉ làm một việc, ghi nhánh và SHA nguồn hoặc worktree cùng SHA-256 nếu chưa commit. Đối chiếu lại nguồn động. Không chạy trình nộp bài hay mô phỏng trên máy này. |
| Giấy phép và dữ liệu riêng | Giấy phép notebook une-vie-à-viber **CHƯA XÁC MINH**. Không công khai kho trước khi làm rõ. Giữ [Apache 2.0](../hvac/policies/v0_baseline/LICENSE) và [nguồn nmindui](../hvac/policies/v0_baseline/SOURCE.md), ghi công une-vie-à-viber khi nhập phần đổi bộ. Không sửa starter-kit. Quét bí mật trên phần staged trước mỗi commit. |

[Mốc kiểm thử đầy đủ và kết quả đợt 1](../reports/refactor/dot1.md) bổ sung cho kiểm kê ban đầu dưới đây.

**Kiểm tra nhanh ban đầu** ở `8d7e4fa` với Python 3.12.13, UTF-8, tắt tự nạp plugin pytest và cache. Hai tệp `tests/hvac/test_end_of_shift.py` và `tests/hvac/test_fan_pressure.py` đạt **13/13**, không có lỗi trong phạm vi này. Tại thời điểm kiểm kê chỉ chạy hai tệp này. Bộ so lệnh P2 cần môi trường mô phỏng. Các phép tính lại kết quả chỉ đọc báo cáo đã có.

**Điểm dừng.** Dừng sau đợt 1 trước khi gom các track, dọn mã trùng và lưu trữ tài liệu. Chạy lại mốc sau mỗi bước. Chưa push, mở PR, hợp nhất vào main hoặc dọn nguồn.

<a id="tung-tep"></a>

## Phụ lục A · Quyết định theo từng tệp

Phạm vi gồm 535 đường dẫn trên `origin/main`, 519 đường dẫn thay đổi theo nhánh và 632 đường dẫn đang làm dở. Sau khi loại trùng có **1.368 đường dẫn**. Mỗi đường dẫn có một đề xuất. Một cặp chuyển thư mục có hai dòng cho vị trí cũ và mới. Không dùng các tổng này để suy ra số tệp sẽ được sao chép.

- **Giữ** 1.025 đường dẫn có mã, kiểm thử hoặc bằng chứng cần thiết. **Gộp** 53 đường dẫn có nội dung bổ sung hoặc cần sinh lại từ một nguồn.
- **Lưu trữ** 159 đường dẫn phục vụ lịch sử hoặc tái lập. Với tài liệu, đưa vào vùng lưu trữ phù hợp. Với đầu ra lớn hoặc notebook lịch sử đã được bỏ qua, lưu chỉ mục và mã băm tại nguồn.
- **Bỏ** 131 đường dẫn khỏi danh sách lấy sang. Không xóa bất cứ tệp nào ở nguồn.
- Trong **cột nguồn**, mục đầu là bản chọn để giữ, làm nền gộp, lưu trữ hoặc loại. `main` ở đây luôn là `origin/main` tại `8d7e4fa`. SHA ngắn tra ngược theo bảng nhánh. W là bản trên đĩa chưa commit. Các mục tiếp theo chỉ liệt kê đầu nhánh có thay đổi từ tổ tiên chung và worktree có thay đổi ở cùng đường dẫn. `=` là trùng byte, `≈` là trùng sau chuẩn hóa xuống dòng để so sánh, `≠` là khác, `−` là xóa trên nhánh. Nhánh trùng HEAD dùng chung SHA. Quyết định lấy một phần từ bản khác được nêu ở cột lý do hoặc bảng chọn nguồn. Không chuẩn hóa khi chép notebook.


<details>
<summary>A1 · Đã có trên main, có phiên bản khác hoặc bản sao (294 đường dẫn)</summary>

| Tệp nguồn | Nguồn, bản đối chiếu | Xử lý | Lý do và bản chọn |
|---|---|---|---|
| `.gitignore` | `main ≠588319c ≠b2598ab ≠W01` | Gộp | Nền main, thêm quy tắc đầu ra từ 588319c, bỏ quy tắc máy cá nhân |
| `configs/research_iteration_2/splits-v2.yaml` | `main =W01 =W38` | Giữ | Phân tập chuẩn đã có trên main |
| `docs/ARCHITECTURE.md` | `main ≠ac339b3 ≠1bc89cd` | Gộp | Bổ sung cấu trúc mới vào main, bỏ sơ đồ cũ |
| `docs/experiment_strategy.md` | `main −588319c` | Lưu trữ | Chuyển bản main vào docs/archive/, ghép liên kết từ 588319c |
| `docs/experiments/kaggle-results.md` | `main ≠1223259` | Gộp | Giữ sổ main, thêm kết quả dòng S từ 1223259 |
| `docs/experiments/README.md` | `main ≠588319c` | Gộp | Nội dung main, áp dụng sửa liên kết của 588319c |
| `docs/implementation_plan.md` | `main −588319c =W01` | Lưu trữ | Chuyển bản main vào docs/archive/, ghép liên kết từ 588319c |
| `docs/occupancy_inference_plan.md` | `main −588319c =W01` | Lưu trữ | Chuyển bản main vào docs/archive/, ghép liên kết từ 588319c |
| `docs/repository_audit.md` | `main −588319c` | Lưu trữ | Chuyển bản main vào docs/archive/, ghép liên kết từ 588319c |
| `docs/research_iteration_2_audit.md` | `main −588319c` | Lưu trữ | Chuyển bản main vào docs/archive/, ghép liên kết từ 588319c |
| `docs/research_iteration_2_experiment_strategy.md` | `main −588319c` | Lưu trữ | Chuyển bản main vào docs/archive/, ghép liên kết từ 588319c |
| `docs/research_iteration_2_learning_roadmap.md` | `main −588319c` | Lưu trữ | Chuyển bản main vào docs/archive/, ghép liên kết từ 588319c |
| `docs/research_iteration_2_plan.md` | `main −588319c =W01` | Lưu trữ | Chuyển bản main vào docs/archive/, ghép liên kết từ 588319c |
| `docs/score_improvement_plan.md` | `main ≠W01` | Lưu trữ | Kế hoạch cũ, giữ bản main trong docs/archive/ |
| `docs/VERSIONS.md` | `main ≠ac339b3 ≠1bc89cd ≠W01` | Gộp | Sinh lại từ sổ main sau khi bổ sung track và SHA |
| `hvac/__init__.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/common/__init__.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v0_baseline/LICENSE` | `main =ac339b3 =1bc89cd` | Giữ | Nguồn và giấy phép Apache 2.0 của nmindui |
| `hvac/policies/v0_baseline/policy.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v0_baseline/SOURCE.md` | `main =ac339b3 =1bc89cd` | Giữ | Nguồn và giấy phép Apache 2.0 của nmindui |
| `hvac/policies/v1_modular/constants.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v1_modular/dispatch.py` | `main ≠ac339b3 ≠1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v1_modular/hot_water.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v1_modular/observer.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v1_modular/occupancy.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v1_modular/policy.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v1_modular/schedule.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v2_hot_guard/policy.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v3_cma/constants.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v3_cma/policy.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v4_last_step/constants.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v4_last_step/policy.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v5_tank_drain/constants.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v5_tank_drain/policy.py` | `main =ac339b3 =1bc89cd` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/registry.py` | `main ≠ac339b3 ≠1bc89cd` | Gộp | Mở rộng ánh xạ lớp trên nền main, giữ hợp đồng import cũ |
| `hvac/versions.json` | `main ≠ac339b3 ≠1bc89cd ≠W01` | Gộp | Sổ main có tới v20, bổ sung nguồn và điểm theo tập |
| `kaggle_submission/energy-hbd-cma.ipynb` | `main =ac339b3 =1bc89cd` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/energy-hbd-e4.ipynb` | `main =W01` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/energy-hbd.ipynb` | `main =ac339b3 =1bc89cd` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/hot-loop-flow-weighted-return-v1.ipynb` | `main =W01` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/occupancy-p0.ipynb` | `main =W01` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/occupancy-v1.ipynb` | `main =W01` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/README.md` | `main ≠588319c ≠W01` | Gộp | Sinh lại từ sổ main sau khi bổ sung track và SHA |
| `kaggle_submission/v0_baseline.ipynb` | `main =ac339b3 =1bc89cd` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v1_modular.ipynb` | `main =ac339b3 =1bc89cd` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v2_hot_guard.ipynb` | `main =ac339b3 =1bc89cd` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v3_cma.ipynb` | `main =ac339b3 =1bc89cd` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v4_last_step.ipynb` | `main =ac339b3 =1bc89cd` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v5_tank_drain.ipynb` | `main =ac339b3 =1bc89cd` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v6_rule.ipynb` | `main =W01` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `notebooks/v23c_frost.ipynb` | `main =W24` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_heating.ipynb` | `main =W25` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_lead.ipynb` | `main =W26` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_margin.ipynb` | `main =4ba2330 =18f9e21` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_oat.ipynb` | `main =W28` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_p0_1015.ipynb` | `main =W32` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_risk.ipynb` | `main =652ac2e` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_rls.ipynb` | `main =42adcb4` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_seeds.ipynb` | `main =W32` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `README.md` | `main ≠588319c ≠ac339b3 ≠1bc89cd ≠b2598ab ≠4fd342c ≠W01` | Gộp | Nền main, lấy lịch sử từ 588319c và dẫn T14 từ 4fd342c |
| `reports/controllers/hot_loop_research_methods.md` | `main ≠588319c =W01` | Gộp | Nội dung main, áp dụng sửa liên kết của 588319c |
| `reports/controllers/hybrid-m4-grouped-holdout-v1.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/eda/data_inventory.json` | `main ≠b2598ab` | Giữ | Chuẩn EDA main đi cùng kiểm thử, tách thí nghiệm b2598ab |
| `reports/eda/figures/building_maps.svg` | `main −588319c` | Giữ | Giữ bản vector main, không nhận thao tác xóa ở 588319c |
| `reports/eda/figures/floor_area.svg` | `main −588319c` | Giữ | Giữ bản vector main, không nhận thao tác xóa ở 588319c |
| `reports/eda/figures/inventory_counts.svg` | `main −588319c` | Giữ | Giữ bản vector main, không nhận thao tác xóa ở 588319c |
| `reports/eda/figures/material_profiles.svg` | `main −588319c` | Giữ | Giữ bản vector main, không nhận thao tác xóa ở 588319c |
| `reports/eda/figures/setpoint_envelopes.svg` | `main −588319c` | Giữ | Giữ bản vector main, không nhận thao tác xóa ở 588319c |
| `reports/eda/figures/weather_windows.svg` | `main −588319c` | Giữ | Giữ bản vector main, không nhận thao tác xóa ở 588319c |
| `reports/eda/figures/zones_per_ahu.svg` | `main −588319c` | Giữ | Giữ bản vector main, không nhận thao tác xóa ở 588319c |
| `reports/eda/report.md` | `main ≠b2598ab` | Giữ | Chuẩn EDA main đi cùng kiểm thử, tách thí nghiệm b2598ab |
| `reports/energy/cma_hbd.md` | `main =ac339b3 =1bc89cd` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/e1-dev.md` | `main =ac339b3 =1bc89cd` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/e1.md` | `main =ac339b3 =1bc89cd` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/e2.md` | `main =ac339b3 =1bc89cd` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/phoenix-guard-dev.md` | `main =ac339b3 =1bc89cd` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/sat_and_cold_stop.md` | `main ≠W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/v7_occupancy_3k.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/full_implementation_report.md` | `main ≠588319c =W01` | Gộp | Nội dung main, áp dụng sửa liên kết của 588319c |
| `reports/generalization.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/model/dynamics_validation.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/occupancy/p0.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/occupancy/p1.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/occupancy/p2.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/occupancy/p3_expanded.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/occupancy/p4_5.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/occupancy/p5_2.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/occupancy/p6.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/occupancy/smooth_two_hour_30d/README.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/kaggle_cpu_benchmark/report.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/phase_results_at_stop.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/r0_2/report.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/r1_2/report.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/r2_5/benchmark.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/r3_gate/d3_gate.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/r3_gate/d4_progress.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/r4/d2_gate.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/r5/d2_gate.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/r6_2/report.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/r7_4/d3_gate.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/research_iteration_2/r8_4/preparation.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/submission/final.md` | `main ≠W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/tracks/dev14_A.md` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_A_cases.csv` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_A_days.csv` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_A_summary.csv` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_B.csv` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_B.md` | `main ≠652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_C.csv` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_C.md` | `main ≠42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_D.md` | `main =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_D_hours.csv` | `main =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_D_pairs.csv` | `main =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_E.md` | `main ≈W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_E_cases.csv` | `main ≈W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_E_summary.csv` | `main ≈W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_F.md` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_F/audit.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_F/buildings.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_F/leave_one_out.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_F/order.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_F/pairs.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_F/sensitivity.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_F/stratified.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_F/summary.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_G.md` | `main ≈W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_G_cases.csv` | `main ≈W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_G_summary.csv` | `main ≈W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_H.csv` | `main ≈W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/dev14_H.md` | `main ≈W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/t6.json` | `main =4ba2330 =666e739 =18f9e21 =652ac2e =42adcb4 ≠cf91502` | Giữ | Chọn kết quả chốt trên main, bỏ bản tạm cf91502 |
| `reports/tracks/t6.md` | `main =4ba2330 =666e739 =18f9e21 =652ac2e =42adcb4 ≠cf91502` | Giữ | Chọn kết quả chốt trên main, bỏ bản tạm cf91502 |
| `reports/tracks/t6_synthetic_manifest.json` | `main =4ba2330 =666e739 =18f9e21 =652ac2e =42adcb4 =cf91502` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/tracks/v23c_frost.md` | `main ≈W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_heating.md` | `main ≠W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_lead.md` | `main ≠W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_margin.json` | `main =4ba2330 =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_margin.md` | `main ≠4ba2330 ≠18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_oat.md` | `main ≈W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_oat_forecast.csv` | `main ≈W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_p0_1015/cross.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_p0_1015/delta.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_p0_1015/limits.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_p0_1015/p0.png` | `main =W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_p0_1015/README.md` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_p0_1015/room27.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_p0_1015/room_seed.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_p0_1015/rooms.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_p0_1015/timeline.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_risk.md` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_risk_detector.csv` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_rls.md` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_rls_kaggle.csv` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_rls_kaggle.json` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_seeds.md` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_seeds_1015/components.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_seeds_1015/daily.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_seeds_1015/morning.csv` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tracks/v23c_seeds_1015/README.md` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `reports/tuning/hybrid-p5-v1.md` | `main =W01` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/versions/v0.md` | `main =ac339b3 =1bc89cd` | Giữ | Số và cách làm tròn theo lịch sử main |
| `reports/versions/v1.md` | `main =ac339b3 =1bc89cd` | Giữ | Số và cách làm tròn theo lịch sử main |
| `reports/versions/v2.md` | `main =ac339b3 =1bc89cd` | Giữ | Số và cách làm tròn theo lịch sử main |
| `reports/versions/v3.md` | `main ≠ac339b3 ≠1bc89cd =W01` | Giữ | Số và cách làm tròn theo lịch sử main |
| `reports/versions/v4.md` | `main ≠ac339b3 ≠1bc89cd ≠W01` | Giữ | Số và cách làm tròn theo lịch sử main |
| `reports/versions/v5.md` | `main ≠ac339b3 ≠1bc89cd ≠W01` | Giữ | Số và cách làm tròn theo lịch sử main |
| `research/eda/inspect_data.py` | `main ≠b2598ab` | Giữ | Chuẩn EDA main đi cùng kiểm thử, tách thí nghiệm b2598ab |
| `research/eda/plot_distributions.py` | `main ≠b2598ab` | Giữ | Chuẩn EDA main đi cùng kiểm thử, tách thí nghiệm b2598ab |
| `research/energy/breakdown.py` | `main ≠ac339b3 ≠1bc89cd ≠cf91502 ≠29050d6` | Gộp | Nền main, lấy phần tách import ở cf91502 một lần, trùng T8 |
| `research/energy/external/heat_balance_dispatch.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/generate_t6.py` | `main =4ba2330 =666e739 =18f9e21 =652ac2e =42adcb4 =cf91502` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/package.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/pilot_sat_and_cold_stop.py` | `main ≠W01` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/policies.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/run_t6_gates.py` | `main =4ba2330 =666e739 =18f9e21 =652ac2e =42adcb4 =cf91502` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/run_t6_train.py` | `main =4ba2330 =666e739 =18f9e21 =652ac2e =42adcb4 =cf91502` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/study.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/tune_hbd.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/tune_v16.py` | `main =4ba2330 =666e739 =18f9e21 =652ac2e =42adcb4 ≠cf91502` | Gộp | Giữ thuật toán main, tách khóa đa nền tảng của cf91502 |
| `research/energy/v23c_dev14/analyze_dev.py` | `main ≠W23` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_dev14/benchmark.py` | `main ≈W23` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_dev14/candidates.py` | `main ≠W23` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_dev14/lead.py` | `main ≈W23` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_dev14/package_dev.py` | `main ≠W23` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_dev14/risk.py` | `main =W23` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_dev14/separate.py` | `main ≠W23` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_frost/audit.py` | `main ≈W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_frost/benchmark.py` | `main ≈W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_frost/build.py` | `main ≠W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_frost/dev14_E.py` | `main ≠W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_frost/metrics.py` | `main ≠W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_frost/policy.py` | `main ≈W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_frost/scenarios.py` | `main ≠W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_frost/test_dev14_E.py` | `main ≠W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_frost/test_frost.py` | `main ≈W24` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_heating/benchmark.py` | `main =W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_heating/build.py` | `main =W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_heating/dev14_g.py` | `main ≠W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_heating/metrics.py` | `main =W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_heating/policy.py` | `main =W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_heating/scenarios.py` | `main =W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_heating/test_batch.py` | `main =W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_heating/test_dev14_g.py` | `main ≈W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_heating/test_heating.py` | `main =W25` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_lead/audit/check.py` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_lead/audit/dev14.py` | `main ≠W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_lead/audit/test_dev14.py` | `main ≠W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_lead/benchmark.py` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_lead/build.py` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_lead/cases.py` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_lead/metrics.py` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_lead/policy.py` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_lead/setup_cpu.py` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_lead/test_v23c_lead.py` | `main ≈W26` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_margin/benchmark.py` | `main =4ba2330 =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_margin/build.py` | `main =4ba2330 =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_margin/dev14/dev14_D.py` | `main ≠18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_margin/dev14/test_dev14_D.py` | `main =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_margin/metrics.py` | `main =4ba2330 =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_margin/policy.py` | `main =4ba2330 =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_margin/scenarios.py` | `main =4ba2330 =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_margin/test_v23c_margin.py` | `main =4ba2330 =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_margin/test_v23c_margin_batch.py` | `main =4ba2330 =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_margin/test_v23c_margin_metrics.py` | `main =4ba2330 =18f9e21` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_oat/analyze.py` | `main ≈W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_oat/benchmark.py` | `main ≠W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_oat/build.py` | `main ≠W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_oat/dev14_H.py` | `main ≠W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_oat/metrics.py` | `main ≠W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_oat/policy.py` | `main ≠W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_oat/scenarios.py` | `main ≠W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_oat/test_dev14_H.py` | `main ≈W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_oat/test_oat.py` | `main ≈W28` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_risk/analysis.py` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_risk/benchmark.py` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_risk/build.py` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_risk/data.py` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_risk/dev14_B.py` | `main ≠652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_risk/policy.py` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_risk/t6.py` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_risk/test_dev14_B.py` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_risk/test_v23c_risk.py` | `main =652ac2e` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_rls/audit_dev14_C.py` | `main ≠42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_rls/benchmark.py` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_rls/build.py` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_rls/cases.py` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_rls/metrics.py` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_rls/policy.py` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_rls/rollout.py` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_rls/test_v23c_rls.py` | `main =42adcb4` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/analyze.py` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/analyze_1015.py` | `main ≠W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/analyze_p0.py` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/benchmark.py` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/build.py` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/build_p0.py` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/dev14_f.py` | `main ≠W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/g01-02.json` | `main =W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/p0.py` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/p0_ref.json` | `main ≠W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/plot_p0.py` | `main ≠W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/policy.py` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/scenarios.py` | `main ≠W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/t6_reference.json` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/test_dev14_f.py` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/test_p0.py` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_seeds/test_seeds.py` | `main ≈W32` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/iteration2/prepare_iteration2_scenarios.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/base_policy.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/benchmark_p0.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/benchmark_p4.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/benchmark_recovery.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/compare_online.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/expand_p3.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/features.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/make_dataset.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/numpy_predictor.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/occupancy_policy.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/online.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/package_p0.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/package_recovery.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/recovery_policy.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/rollout.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/train_online.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/occupancy/validate_recovery.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/submission/validate_notebook.py` | `main =ac339b3 =1bc89cd` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `tests/hvac/test_end_of_shift.py` | `main =ac339b3 =1bc89cd` | Giữ | Kiểm thử hồi quy của main |
| `tests/hvac/test_parity.py` | `main =ac339b3 =1bc89cd` | Giữ | Kiểm thử hồi quy của main |
| `tools/__init__.py` | `main =ac339b3 =1bc89cd` | Giữ | Công cụ hiện dùng trên main |
| `tools/archived_results.py` | `main =ac339b3 =1bc89cd` | Giữ | Công cụ hiện dùng trên main |
| `tools/build_notebook.py` | `main ≠ac339b3 ≠b3616bf ≠1bc89cd ≠1523da3 ≠cb2a9e9` | Gộp | Nền main, tách ba chữ ký extend_notebook của T1/T2/T5 |
| `tools/parity.py` | `main =ac339b3 ≠b3616bf =1bc89cd` | Gộp | Giữ phép so byte của main, xét import muộn từ T1 |
| `tools/run_version.py` | `main =ac339b3 =1bc89cd` | Giữ | Công cụ hiện dùng trên main |
| `tools/update_versions.py` | `main ≠ac339b3 ≠1bc89cd ≠W01` | Gộp | Đọc chung sổ main và kiểm tra đầu ra sinh tự động |

</details>


<details>
<summary>A2 · Phần còn lại trên main (241 đường dẫn)</summary>

| Tệp nguồn | Nguồn, bản đối chiếu | Xử lý | Lý do và bản chọn |
|---|---|---|---|
| `docs/experiments/coil-hot-water.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/fan-pressure.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/flow.json` | `main` | Gộp | Giữ quan hệ, tra cứu điểm từ sổ phiên bản |
| `docs/experiments/ke-hoach-cai-tien-v6.md` | `main` | Lưu trữ | Kế hoạch cũ, giữ bản main trong docs/archive/ |
| `docs/experiments/moving-average-v4.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/occupancy-3k.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/preflush-coil-hot-water.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/preflush.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/template.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/v6-fan-pressure.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/v6-geometry-rls.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/v6-preflush-duration.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/v6-sat-midpoint.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/experiments/world-model-preflush.md` | `main` | Giữ | Tài liệu và nguồn đối chiếu đang dùng |
| `docs/FLOW.md` | `main` | Gộp | Sinh lại từ sổ main sau khi bổ sung track và SHA |
| `experiments/baselines/baseline-reference-30x8640-v1/execution/status.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/baselines/baseline-reference-30x8640-v1/execution/validation.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/baselines/baseline-reference-30x8640-v1/manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/controllers/hybrid-p4-v1/execution/events.jsonl` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/controllers/hybrid-p4-v1/execution/measured_baseline_returns.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/controllers/hybrid-p4-v1/execution/scorer_output.txt` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/controllers/hybrid-p4-v1/execution/status.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/controllers/hybrid-p4-v1/execution/validation.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/controllers/hybrid-p4-v1/manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/controllers/hybrid-p4-v1/manifest.sha256` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/coil-hot-water/manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/coil-hot-water/results.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/fan-pressure/manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/fan-pressure/package.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/fan-pressure/results.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/preflush-coil/kaggle_v10.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/preflush-coil/manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/preflush-coil/package_v10.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/preflush-coil/results.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-fan-pressure/manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-fan-pressure/results.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-geometry/building_0500.yaml` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-geometry/denver6_diagnosis.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-geometry/denver6_occupied_controller.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-geometry/fold_building_train_8.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-geometry/manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-geometry/manifest.sha256` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-geometry/results.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-geometry/training_receipt.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/artifacts.sha256` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/audit-ahu.csv` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/audit-buildings.csv` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/audit-events.csv` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/audit-mornings.csv` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/audit-status.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/d01-full.npz` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/d01-short.npz` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/d02-full.npz` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/d02-short.npz` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/d03-full.npz` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/d03-short.npz` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/d04-full.npz` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/d04-short.npz` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/d05-full.npz` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/d05-short.npz` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/manifest.sha256` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/pairs-ahu.csv` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/pairs.csv` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/pairs.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/README.md` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-duration/trace-index.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-preflush-rule/results.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-sat-midpoint/pilot-manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-sat-midpoint/pilot-results.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-sat-midpoint/screen-manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/v6-sat-midpoint/screen-results.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/world-model-preflush/analysis-preview-v2/pairs.csv` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/world-model-preflush/analysis-preview-v2/summary.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/world-model-preflush/analysis-preview-v2/trace-index.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/world-model-preflush/extension-p05/result.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/world-model-preflush/manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/world-model-preflush/manifest.sha256` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/world-model-preflush/near-manifest.json` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/world-model-preflush/near-manifest.sha256` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `experiments/energy/world-model-preflush/README.md` | `main` | Giữ | Bằng chứng và cấu hình của lượt chạy đã chốt |
| `hvac/policies/v6_preflush/mixin.py` | `main` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v6_preflush/policy.py` | `main` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v7_last_step_preflush/policy.py` | `main` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v8_coil_hot_water/policy.py` | `main` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v9_fan_pressure/policy.py` | `main` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `hvac/policies/v20_t6_base/policy.py` | `main` | Giữ | Mốc hành vi trên main, tránh hồi quy do bản cũ |
| `kaggle_submission/v7_last_step_preflush.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v8_coil_hot_water.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v9_fan_pressure.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v10_preflush_coil_hot_water.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/A.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/AD.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/ADB.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/AM.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/B.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/C.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/D1.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/E.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/F_baseline.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/G.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `kaggle_submission/v23c/H.ipynb` | `main` | Giữ | Notebook gốc trên main, bảo toàn byte |
| `notebooks/dev14/v23c_dev14_1.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/dev14/v23c_dev14_2.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/dev14/v23c_dev14_3.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/dev14/v23c_dev14_4.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/dev14/v23c_dev14_5.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/dev14/v23c_dev14_6.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/dev14/v23c_dev14_7.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_t6/A_lead.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_t6/B_risk.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_t6/C_rls.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_t6/D_margin.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_t6/E_frost.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_t6/F_seeds.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_t6/G_heating.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `notebooks/v23c_t6/H_oat.ipynb` | `main` | Giữ | Đầu vào tái lập nghiên cứu đã lưu trên main |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3/building_diagnostics.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3/component_diagnostics.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3/official_scorer_output.txt` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3/p2.3_metadata.json` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3/policy_scores.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3/scenario_diagnostics.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3/score_by_building.png` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3/score_by_weather_station.png` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3/transfer_actuation_examples.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.3/weather_station_diagnostics.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.4.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.4/baseline_returns_comparison.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.4/official_scorer_output.txt` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.4/p2.4_metadata.json` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-p2.4/policy_reconciliation_summary.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-summary/episode_results.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-summary/README.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1-summary/run_overview.json` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/baselines/baseline-reference-30x8640-v1.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/controllers/hybrid-p4-v1-ablations.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/controllers/hybrid-p4-v1-ablations.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/controllers/hybrid-p4-v1-pilot-metrics.json` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/controllers/hybrid-p4-v1-scenarios.csv` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/controllers/hybrid-p4-v1.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/eda/figures/building_maps.png` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/eda/figures/floor_area.png` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/eda/figures/inventory_counts.png` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/eda/figures/material_profiles.png` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/eda/figures/setpoint_envelopes.png` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/eda/figures/weather_windows.png` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/eda/figures/zones_per_ahu.png` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/eda/interface_inventory.json` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/eda/interface_inventory.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/coil_hot_water_pilot.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/fan_pressure_pilot.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/preflush_coil_pilot.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/sat_and_cold_stop_results.json` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/score_budget_v7.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/score_budget_v7.png` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/v6_fan_pressure_pilot.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/v6_geometry_rls_pilot.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/v6_preflush_duration.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/v6_preflush_rule.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/v6_sat_midpoint.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/energy/world_model_preflush.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/repo/publish_manifest.md` | `main` | Giữ | Kết quả và chứng cứ của các mốc đã công bố |
| `reports/v23c/dev14/cases.json` | `main` | Giữ | Giữ tổng kết A–H, tách kết quả theo tập và mã bài |
| `reports/v23c/dev14/ket_qua.csv` | `main` | Giữ | Giữ tổng kết A–H, tách kết quả theo tập và mã bài |
| `reports/v23c/dev14/kiem_tra.csv` | `main` | Giữ | Giữ tổng kết A–H, tách kết quả theo tập và mã bài |
| `reports/v23c/dev14/tung_ca.csv` | `main` | Giữ | Giữ tổng kết A–H, tách kết quả theo tập và mã bài |
| `reports/v23c/kaggle.csv` | `main` | Giữ | Giữ tổng kết A–H, tách kết quả theo tập và mã bài |
| `reports/v23c/README.md` | `main` | Giữ | Giữ tổng kết A–H, tách kết quả theo tập và mã bài |
| `reports/v23c/t6/diem_tung_ca.csv` | `main` | Giữ | Giữ tổng kết A–H, tách kết quả theo tập và mã bài |
| `reports/v23c/t6/xep_hang.csv` | `main` | Giữ | Giữ tổng kết A–H, tách kết quả theo tập và mã bài |
| `reports/versions/v6.md` | `main` | Giữ | Số và cách làm tròn theo lịch sử main |
| `reports/versions/v7.md` | `main` | Giữ | Số và cách làm tròn theo lịch sử main |
| `reports/versions/v8.md` | `main` | Giữ | Số và cách làm tròn theo lịch sử main |
| `reports/versions/v9.md` | `main` | Giữ | Số và cách làm tròn theo lịch sử main |
| `reports/versions/v20.md` | `main` | Giữ | Số và cách làm tròn theo lịch sử main |
| `research/baselines/analyze_reference.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/baselines/evaluate_hybrid.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/baselines/export_reference_summary.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/baselines/finalize_pilot_report.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/baselines/keep_machine_awake.ps1` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/baselines/monitor_pilot_resources.ps1` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/baselines/README.md` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/baselines/reconcile_reference_returns.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/baselines/run_pilot_monitor.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/baselines/run_reference.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/baselines/validate_reference.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/controllers/analyze_hybrid_ablations.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/controllers/analyze_hybrid_full_run.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/controllers/prepare_hybrid_manifest.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/controllers/prepare_starter_kit_overlay.ps1` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/controllers/run_hybrid.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/controllers/starter-kit-overlay/smart_buildings/baselines/hybrid_policy.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/controllers/starter-kit-overlay/smart_buildings/baselines/hybrid_policy_test.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/controllers/starter-kit-overlay/smart_buildings/baselines/policy_features.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/controllers/starter-kit-overlay/smart_buildings/baselines/policy_features_test.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/controllers/test_analyze_hybrid_full_run.py` | `main` | Giữ | Kiểm thử hồi quy của main |
| `research/eda/inspect_interface.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/eda/README.md` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/check_v7_layers.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/diagnose_v6_denver.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/evaluate_v6_preflush_rule.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/export_v6_preflush_duration.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/package_coil_hot_water.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/package_fan_pressure.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/package_preflush_coil.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/pilot_v6_sat_midpoint.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/preflush_coil_policy.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/preflush_coil_replay.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/preflush_coil_rollout.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/rebuild_v6_geometry_fold.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/report_v6_fan_pressure_pilot.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/report_v7.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/run_coil_hot_water_pilot.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/run_denver_occupied_controller.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/run_fan_pressure_pilot.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/run_preflush_coil_pilot.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/run_v6_fan_pressure_pilot.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/run_v6_geometry_pilot.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/run_v6_sat_midpoint.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/score_budget_v7.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/submit_preflush_coil.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/v6_fan_pressure_policy.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/v6_geometry_policy.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/v6_preflush_duration.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/v6_preflush_duration_pairs.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/v6_sat_midpoint_policy.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/v7_rollout.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/v23c_dev14/combo_checks.py` | `main` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/v23c_dev14/compare_t6.py` | `main` | Giữ | Chọn bộ dev14 trên main, dùng đường dẫn của kho |
| `research/energy/world_model_preflush/analyze.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/world_model_preflush/extend_p05.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/world_model_preflush/near.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `research/energy/world_model_preflush/run.py` | `main` | Giữ | Giữ cấu trúc nghiên cứu và các import đã có |
| `tests/eda/test_inspect_data.py` | `main` | Giữ | Kiểm thử hồi quy của main |
| `tests/eda/test_inspect_interface.py` | `main` | Giữ | Kiểm thử hồi quy của main |
| `tests/eda/test_plot_distributions.py` | `main` | Giữ | Kiểm thử hồi quy của main |
| `tests/hvac/test_fan_pressure.py` | `main` | Giữ | Kiểm thử hồi quy của main |
| `tools/build_flow.py` | `main` | Gộp | Đọc chung sổ main và kiểm tra đầu ra sinh tự động |
| `tools/update_v23c_scores.py` | `main` | Giữ | Công cụ hiện dùng trên main |

</details>


<details>
<summary>A3a · Track và nhánh dò mô phỏng (181 đường dẫn)</summary>

| Tệp nguồn | Nguồn, bản đối chiếu | Xử lý | Lý do và bản chọn |
|---|---|---|---|
| `experiments/occupancy/p2/scenarios/building_0815/minneapolis_2/config.gin` | `b3616bf` | Lưu trữ | Ghi cấu hình và manifest của ca T1, dữ liệu lớn để ngoài |
| `experiments/occupancy/p2/scenarios/building_0815/minneapolis_2/config.yaml` | `b3616bf` | Lưu trữ | Ghi cấu hình và manifest của ca T1, dữ liệu lớn để ngoài |
| `experiments/occupancy/p2/scenarios/building_0815/minneapolis_2/floor_plan.npy` | `b3616bf` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `experiments/occupancy/p2/scenarios/building_0815/minneapolis_2/manifest.json` | `b3616bf` | Lưu trữ | Ghi cấu hình và manifest của ca T1, dữ liệu lớn để ngoài |
| `experiments/occupancy/p2/scenarios/building_0815/minneapolis_2/zone_map.npy` | `b3616bf` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `hvac/policies/t11_occupancy/policy.py` | `05769d6` | Gộp | Giữ bản 0,5 K, tách lớp bọc 1,5 K theo notebook |
| `hvac/policies/v11_pulse_coast/policy.py` | `b3616bf` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v12_per_ahu_preheat/policy.py` | `1523da3` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15a_aligned_cost/cost.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15a_aligned_cost/policy.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15b_continuous_ahu/policy.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15c_demand_hws/policy.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15d_rls/component.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15d_rls/geometry.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15d_rls/observer.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15d_rls/policy.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15d_rls/prior.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15e_value_preflush/checkpoint.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15e_value_preflush/features.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v15e_value_preflush/policy.py` | `cb2a9e9` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v21_weekend_flush/__init__.py` | `29050d6` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v21_weekend_flush/policy.py` | `29050d6` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `hvac/policies/v22_night_planner/policy.py` | `15e4c62 =dc450bb` | Giữ | Nguồn T9, bỏ bản trùng blob tại T13 |
| `hvac/policies/v24_regime_tuned/policy.py` | `db53c1a` | Giữ | Mã policy theo track, giữ cấu trúc và tham số |
| `kaggle_submission/t11_v23d_1p5k.ipynb` | `db53c1a =W01` | Giữ | Notebook tham chiếu, giữ tên và SHA-256 nguồn |
| `kaggle_submission/v12_per_ahu_preheat.ipynb` | `1523da3` | Giữ | Notebook tham chiếu, giữ tên và SHA-256 nguồn |
| `kaggle_submission/v15d.ipynb` | `cb2a9e9` | Giữ | Notebook tham chiếu, giữ tên và SHA-256 nguồn |
| `kaggle_submission/v21_submission.ipynb` | `1223259 =f7c6a82` | Giữ | Giữ tên, ánh xạ sang dòng S theo bảng phiên bản |
| `kaggle_submission/v21_weekend_flush.ipynb` | `29050d6` | Giữ | Notebook tham chiếu, giữ tên và SHA-256 nguồn |
| `kaggle_submission/v22_submission.ipynb` | `1223259 =f7c6a82` | Giữ | Giữ tên, ánh xạ sang dòng S theo bảng phiên bản |
| `kaggle_submission/v23_submission.ipynb` | `1223259 =f7c6a82` | Giữ | Giữ tên, ánh xạ sang dòng S theo bảng phiên bản |
| `kaggle_submission/v23b_submission.ipynb` | `1223259 =f7c6a82` | Giữ | Giữ tên, ánh xạ sang dòng S theo bảng phiên bản |
| `kaggle_submission/v23c_t13_n2.ipynb` | `dc450bb` | Giữ | Notebook tham chiếu, giữ tên và SHA-256 nguồn |
| `kaggle_submission/v23d_h2_locked.ipynb` | `db53c1a =W01` | Giữ | Notebook tham chiếu, giữ tên và SHA-256 nguồn |
| `kaggle_submission/v24_submission.ipynb` | `1223259 =f7c6a82` | Giữ | Giữ tên, ánh xạ sang dòng S theo bảng phiên bản |
| `notebooks/t6_v20_kaggle.ipynb` | `cf91502` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t8_weekend_flush_kaggle.ipynb` | `29050d6` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t9_k1.ipynb` | `15e4c62` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t10_cold.ipynb` | `db53c1a` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t10_k2p1.ipynb` | `db53c1a` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t10_k2p1h.ipynb` | `db53c1a` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t10_k2p2.ipynb` | `db53c1a` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t10_k2p2t11.ipynb` | `db53c1a` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t10_warm.ipynb` | `db53c1a` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t11_74112_1p5k.ipynb` | `05769d6` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t11_74112_2k.ipynb` | `05769d6` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t11_74112_v6.ipynb` | `05769d6` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t11_lookahead.ipynb` | `10416bc` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t11_occupancy_1k.ipynb` | `05769d6` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t11_occupancy_1p5k.ipynb` | `05769d6` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t11_occupancy_kaggle.ipynb` | `05769d6` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t11_recovery_v6-t11.ipynb` | `05769d6` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t11_recovery_v6.ipynb` | `05769d6` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t11_recovery_v23a.ipynb` | `05769d6` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `notebooks/t13_k1.ipynb` | `dc450bb` | Giữ | Phép đo CPU theo track, tách khỏi notebook nộp |
| `reports/t14/baseline.csv` | `4fd342c =W01` | Gộp | Nguồn Git T14, ghép các mốc bổ sung của W01 |
| `reports/t14/lead.csv` | `4fd342c =W01` | Gộp | Nguồn Git T14, ghép các mốc bổ sung của W01 |
| `reports/t14/margin.csv` | `4fd342c =W01` | Gộp | Nguồn Git T14, ghép các mốc bổ sung của W01 |
| `reports/t14/paired.csv` | `4fd342c =W01` | Gộp | Nguồn Git T14, ghép các mốc bổ sung của W01 |
| `reports/t14/README.md` | `4fd342c ≈W01` | Gộp | Nguồn Git T14, ghép các mốc bổ sung của W01 |
| `reports/t14/verify.py` | `4fd342c ≈W01` | Giữ | Đối chiếu bảng T14, ưu tiên bản có commit |
| `reports/t14/week2.csv` | `4fd342c =W01` | Gộp | Nguồn Git T14, ghép các mốc bổ sung của W01 |
| `reports/tracks/fast_6.md` | `b3616bf` | Gộp | Gộp theo pha vào báo cáo track, giữ liên kết tới gốc |
| `reports/tracks/t1.json` | `b3616bf` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t1.md` | `b3616bf` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t2.json` | `1523da3` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t2.md` | `1523da3` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t3.json` | `de70e93` | Giữ | Giữ bằng chứng định lượng cho quyết định dừng |
| `reports/tracks/t3.md` | `de70e93` | Giữ | Giữ bằng chứng định lượng cho quyết định dừng |
| `reports/tracks/t4.json` | `ea3f78e` | Giữ | Giữ bằng chứng định lượng cho quyết định dừng |
| `reports/tracks/t4.md` | `ea3f78e` | Giữ | Giữ bằng chứng định lượng cho quyết định dừng |
| `reports/tracks/t5.json` | `cb2a9e9` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t5.md` | `cb2a9e9` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t7.json` | `1b2e8d7` | Giữ | Giữ bằng chứng định lượng cho quyết định dừng |
| `reports/tracks/t7.md` | `1b2e8d7` | Giữ | Giữ bằng chứng định lượng cho quyết định dừng |
| `reports/tracks/t8.json` | `29050d6` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t8.md` | `29050d6` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t9.json` | `15e4c62` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t9.md` | `15e4c62` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t10.json` | `db53c1a` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t10.md` | `db53c1a` | Gộp | Gộp theo pha vào báo cáo track, giữ liên kết tới gốc |
| `reports/tracks/t10_k1_lock.json` | `db53c1a` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t10_k2.md` | `db53c1a` | Gộp | Gộp theo pha vào báo cáo track, giữ liên kết tới gốc |
| `reports/tracks/t10_k2p1.json` | `db53c1a` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t10_k2p1.md` | `db53c1a` | Gộp | Gộp theo pha vào báo cáo track, giữ liên kết tới gốc |
| `reports/tracks/t10_k2p2.json` | `db53c1a` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t10_k2p2.md` | `db53c1a` | Gộp | Gộp theo pha vào báo cáo track, giữ liên kết tới gốc |
| `reports/tracks/t10_k2p2t11.json` | `db53c1a` | Giữ | Nguồn 11 ca H2 + T11, ghi riêng tập để dành |
| `reports/tracks/t10_k2p2t11.md` | `db53c1a` | Giữ | Nguồn 11 ca H2 + T11, ghi riêng tập để dành |
| `reports/tracks/t11_occupancy.md` | `05769d6` | Gộp | Gộp theo pha vào báo cáo track, giữ liên kết tới gốc |
| `reports/tracks/t11_occupancy_74112.md` | `05769d6` | Gộp | Gộp theo pha vào báo cáo track, giữ liên kết tới gốc |
| `reports/tracks/t11_occupancy_depths.md` | `05769d6` | Gộp | Gộp theo pha vào báo cáo track, giữ liên kết tới gốc |
| `reports/tracks/t11_recovery.md` | `05769d6` | Giữ | Nguồn 10 ngày v6 + T11, đối chiếu riêng |
| `reports/tracks/t11_recovery/giai_doan.csv` | `05769d6` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t11_recovery/ket_qua.json` | `05769d6` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t11_recovery/moc_hoi_phuc.csv` | `05769d6` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t11_recovery/theo_ca.csv` | `05769d6` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t11_recovery/tong_hop.csv` | `05769d6` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t13.json` | `dc450bb` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t13.md` | `dc450bb` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `reports/tracks/t13_submission.json` | `dc450bb` | Giữ | Báo cáo, kết quả hoặc biên nhận của track |
| `research/energy/analyze_t9_step4.py` | `15e4c62` | Giữ | Thí nghiệm riêng, đích research/t9/ sau khi so import |
| `research/energy/check_pulse_coast.py` | `b3616bf` | Giữ | Thí nghiệm riêng, đích research/t1/ sau khi so import |
| `research/energy/pulse_coast_ceiling.py` | `b3616bf` | Giữ | Thí nghiệm riêng, đích research/t1/ sau khi so import |
| `research/energy/t2_kaggle_first.py` | `1523da3` | Giữ | Thí nghiệm riêng, đích research/t2/ sau khi so import |
| `research/energy/t2_preheat.py` | `1523da3` | Giữ | Thí nghiệm riêng, đích research/t2/ sau khi so import |
| `research/energy/t8.py` | `29050d6` | Giữ | Thí nghiệm riêng, đích research/t8/ sau khi so import |
| `research/energy/t8_io.py` | `29050d6` | Giữ | Thí nghiệm riêng, đích research/t8/ sau khi so import |
| `research/energy/t8_package.py` | `29050d6` | Giữ | Thí nghiệm riêng, đích research/t8/ sau khi so import |
| `research/energy/t8_report.py` | `29050d6` | Giữ | Thí nghiệm riêng, đích research/t8/ sau khi so import |
| `research/energy/t8_session.py` | `29050d6` | Giữ | Thí nghiệm riêng, đích research/t8/ sau khi so import |
| `research/energy/t9.py` | `15e4c62` | Giữ | Thí nghiệm riêng, đích research/t9/ sau khi so import |
| `research/energy/t9_io.py` | `15e4c62` | Giữ | Thí nghiệm riêng, đích research/t9/ sau khi so import |
| `research/energy/t9_session.py` | `15e4c62` | Giữ | Thí nghiệm riêng, đích research/t9/ sau khi so import |
| `research/energy/t11.py` | `10416bc` | Giữ | Thí nghiệm riêng, đích research/t11_lookahead/ sau khi so import |
| `research/energy/t11_io.py` | `10416bc` | Giữ | Thí nghiệm riêng, đích research/t11_lookahead/ sau khi so import |
| `research/energy/t11_policy.py` | `10416bc` | Giữ | Thí nghiệm riêng, đích research/t11_lookahead/ sau khi so import |
| `research/energy/t11_session.py` | `10416bc` | Giữ | Thí nghiệm riêng, đích research/t11_lookahead/ sau khi so import |
| `research/energy/t13.py` | `dc450bb` | Giữ | Thí nghiệm riêng, đích research/t13/ sau khi so import |
| `research/energy/t13_analysis.py` | `dc450bb` | Giữ | Thí nghiệm riêng, đích research/t13/ sau khi so import |
| `research/energy/t13_io.py` | `dc450bb` | Giữ | Thí nghiệm riêng, đích research/t13/ sau khi so import |
| `research/energy/t13_policy.py` | `dc450bb` | Giữ | Thí nghiệm riêng, đích research/t13/ sau khi so import |
| `research/energy/t13_session.py` | `dc450bb` | Giữ | Thí nghiệm riêng, đích research/t13/ sau khi so import |
| `research/energy/track_t5.py` | `cb2a9e9` | Giữ | Thí nghiệm riêng, đích research/t5/ sau khi so import |
| `research/energy/track_t5_kaggle.py` | `cb2a9e9` | Giữ | Thí nghiệm riêng, đích research/t5/ sau khi so import |
| `research/t10/runner.py` | `db53c1a` | Giữ | Mã thử nghiệm và kiểm chứng gắn với dữ liệu track |
| `research/t10/search.py` | `db53c1a` | Giữ | Mã thử nghiệm và kiểm chứng gắn với dữ liệu track |
| `research/t10/storage.py` | `db53c1a` | Giữ | Mã thử nghiệm và kiểm chứng gắn với dữ liệu track |
| `research/t10/worker.py` | `db53c1a` | Giữ | Mã thử nghiệm và kiểm chứng gắn với dữ liệu track |
| `research/t10_k2/hybrids.py` | `db53c1a` | Giữ | Mã thử nghiệm và kiểm chứng gắn với dữ liệu track |
| `research/t10_k2/phase1.py` | `db53c1a` | Giữ | Mã thử nghiệm và kiểm chứng gắn với dữ liệu track |
| `research/t10_k2/phase2.py` | `db53c1a` | Giữ | Mã thử nghiệm và kiểm chứng gắn với dữ liệu track |
| `research/t10_k2/phase2_t11.py` | `db53c1a` | Giữ | Mã thử nghiệm và kiểm chứng gắn với dữ liệu track |
| `research/t11_occupancy/experiment.py` | `05769d6` | Giữ | Mã thử nghiệm và kiểm chứng gắn với dữ liệu track |
| `research/t11_occupancy/session.py` | `05769d6` | Giữ | Mã thử nghiệm và kiểm chứng gắn với dữ liệu track |
| `t10_input.zip` | `db53c1a` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t10_k2p1_input.zip` | `db53c1a` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t10_k2p1h_input.zip` | `db53c1a` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t10_k2p2_input.zip` | `db53c1a` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t10_k2p2t11_input.zip` | `db53c1a` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `tests/hvac/test_t9.py` | `15e4c62` | Giữ | Kiểm thử hành vi và dữ liệu theo track |
| `tests/hvac/test_t11.py` | `10416bc` | Giữ | Kiểm thử hành vi và dữ liệu theo track |
| `tests/hvac/test_t11_occupancy.py` | `05769d6` | Giữ | Kiểm thử hành vi và dữ liệu theo track |
| `tests/hvac/test_t11_recovery.py` | `05769d6` | Giữ | Kiểm thử hành vi và dữ liệu theo track |
| `tests/hvac/test_t13.py` | `dc450bb` | Giữ | Kiểm thử hành vi và dữ liệu theo track |
| `tests/hvac/test_t13_submission.py` | `dc450bb` | Giữ | Kiểm thử hành vi và dữ liệu theo track |
| `tests/t10/test_k1.py` | `db53c1a` | Giữ | Kiểm thử hành vi và dữ liệu theo track |
| `tools/build_t6_kaggle.py` | `cf91502` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t8_kaggle.py` | `29050d6` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t9_kaggle.py` | `15e4c62` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t10_hybrids.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t10_k2_t11.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t10_k2p1.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t10_k2p2.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t10_kaggle.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t11_depths.py` | `05769d6` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t11_kaggle.py` | `10416bc` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t11_occupancy.py` | `05769d6` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t11_recovery.py` | `05769d6` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t11_seed.py` | `05769d6` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_t13_kaggle.py` | `dc450bb` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_v23d_h2.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/build_v23d_t11.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/compare_t11_depths.py` | `05769d6` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/compare_t11_recovery.py` | `05769d6` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/compare_t11_seed.py` | `05769d6` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/replay_t11_occupancy.py` | `05769d6` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/report_t10_k2_t11.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/report_t10_phase1.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/report_t10_phase2.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/sim_search/an.py` | `1223259 =f7c6a82` | Giữ | Lấy một bộ công cụ dò từ 1223259, trùng f7c6a82 |
| `tools/sim_search/batch.py` | `1223259 =f7c6a82` | Giữ | Lấy một bộ công cụ dò từ 1223259, trùng f7c6a82 |
| `tools/sim_search/fixpath.py` | `1223259 =f7c6a82` | Giữ | Lấy một bộ công cụ dò từ 1223259, trùng f7c6a82 |
| `tools/sim_search/layer_tou.py` | `1223259 =f7c6a82` | Giữ | Lấy một bộ công cụ dò từ 1223259, trùng f7c6a82 |
| `tools/sim_search/mk23.py` | `1223259 =f7c6a82` | Giữ | Lấy một bộ công cụ dò từ 1223259, trùng f7c6a82 |
| `tools/sim_search/README.md` | `1223259 =f7c6a82` | Giữ | Lấy một bộ công cụ dò từ 1223259, trùng f7c6a82 |
| `tools/sim_search/runner.py` | `1223259 =f7c6a82` | Giữ | Lấy một bộ công cụ dò từ 1223259, trùng f7c6a82 |
| `tools/sim_search/search.py` | `1223259 =f7c6a82` | Giữ | Lấy một bộ công cụ dò từ 1223259, trùng f7c6a82 |
| `tools/t10_v23a.py` | `db53c1a` | Giữ | Công cụ đóng gói hoặc kiểm tra của track |
| `tools/t11_depths_report.html` | `05769d6` | Lưu trữ | Bản trình bày lịch sử, ưu tiên số liệu và công cụ sinh |
| `tools/t11_recovery_report.html` | `05769d6` | Lưu trữ | Bản trình bày lịch sử, ưu tiên số liệu và công cụ sinh |

</details>


<details>
<summary>A3b · T15 trong phạm vi cho phép (85 đường dẫn)</summary>

| Tệp nguồn | Nguồn, bản đối chiếu | Xử lý | Lý do và bản chọn |
|---|---|---|---|
| `reports/tracks/t15.md` | `1bc89cd` | Giữ | Báo cáo và đối chứng giai đoạn 1 của T15 |
| `reports/tracks/t15_bo_tung_ca.csv` | `1bc89cd` | Giữ | Báo cáo và đối chứng giai đoạn 1 của T15 |
| `reports/tracks/t15_chan_doan.csv` | `1bc89cd` | Giữ | Báo cáo và đối chứng giai đoạn 1 của T15 |
| `reports/tracks/t15_doi_chung_t12.csv` | `1bc89cd` | Giữ | Báo cáo và đối chứng giai đoạn 1 của T15 |
| `reports/tracks/t15_du_bao.csv` | `1bc89cd` | Giữ | Báo cáo và đối chứng giai đoạn 1 của T15 |
| `reports/tracks/t15_khung_gio.csv` | `1bc89cd` | Giữ | Báo cáo và đối chứng giai đoạn 1 của T15 |
| `reports/tracks/t15_kich_hoat.csv` | `1bc89cd` | Giữ | Báo cáo và đối chứng giai đoạn 1 của T15 |
| `reports/tracks/t15_kiem_tra.csv` | `1bc89cd` | Giữ | Báo cáo và đối chứng giai đoạn 1 của T15 |
| `reports/tracks/t15_theo_ca.csv` | `1bc89cd` | Giữ | Báo cáo và đối chứng giai đoạn 1 của T15 |
| `reports/tracks/t15_theo_gio.csv` | `1bc89cd` | Giữ | Báo cáo và đối chứng giai đoạn 1 của T15 |
| `t15/.gitattributes` | `1bc89cd` | Giữ | Mã, kiểm thử và khóa nguồn T15, kiểm đường dẫn trước khi dời |
| `t15/.gitignore` | `1bc89cd` | Giữ | Mã, kiểm thử và khóa nguồn T15, kiểm đường dẫn trước khi dời |
| `t15/build.py` | `1bc89cd` | Giữ | Mã, kiểm thử và khóa nguồn T15, kiểm đường dẫn trước khi dời |
| `t15/kaggle/recovery/kernel-metadata.json` | `1bc89cd` | Lưu trữ | Gói chạy lịch sử, giữ nguồn và tham số để tái lập |
| `t15/kaggle/recovery/t15.ipynb` | `1bc89cd` | Lưu trữ | Gói chạy lịch sử, giữ nguồn và tham số để tái lập |
| `t15/kaggle/smoke/kernel-metadata.json` | `1bc89cd` | Lưu trữ | Gói chạy lịch sử, giữ nguồn và tham số để tái lập |
| `t15/kaggle/smoke/t15.ipynb` | `1bc89cd` | Lưu trữ | Gói chạy lịch sử, giữ nguồn và tham số để tái lập |
| `t15/policy.py` | `1bc89cd` | Giữ | Mã, kiểm thử và khóa nguồn T15, kiểm đường dẫn trước khi dời |
| `t15/README.md` | `1bc89cd` | Giữ | Mã, kiểm thử và khóa nguồn T15, kiểm đường dẫn trước khi dời |
| `t15/references/a_1015.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/a_1028.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/t11_v23a_1p5k.ipynb` | `1bc89cd` | Giữ | Chuẩn T11 trên v23a, giữ byte và đường dẫn tham chiếu |
| `t15/references/v6.zip` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/v23a.zip` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/v23c_1006.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/v23c_1007.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/v23c_1013.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/v23c_1015.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/v23c_1021.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/v23c_1022.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/v23c_1028.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/references/v23c_1030.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/report.py` | `1bc89cd` | Giữ | Mã, kiểm thử và khóa nguồn T15, kiểm đường dẫn trước khi dời |
| `t15/results/recovery/M1_1006.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M1_1007.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M1_1013.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M1_1015.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M1_1021.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M1_1022.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M1_1028.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M1_1030.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M3_1006.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M3_1007.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M3_1013.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M3_1015.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M3_1021.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M3_1022.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M3_1028.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/M3_1030.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/moc_M1_1007.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/recovery/moc_M1_1013.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/recovery/moc_M1_1015.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/recovery/moc_M1_1028.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/recovery/moc_M3_1007.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/recovery/moc_M3_1013.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/recovery/moc_M3_1015.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/recovery/moc_M3_1028.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/recovery/O_1006.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/O_1007.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/O_1013.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/O_1015.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/O_1021.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/O_1022.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/O_1028.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/O_1030.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/T_1006.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/T_1007.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/T_1013.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/T_1015.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/T_1021.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/T_1022.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/T_1028.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/recovery/T_1030.npz` | `1bc89cd` | Bỏ | Dữ liệu mô phỏng ngoài kho, giữ vị trí và SHA-256 |
| `t15/results/smoke/building_1006.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/smoke/building_1007.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/smoke/building_1013.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/smoke/building_1015.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/smoke/building_1021.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/smoke/building_1022.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/smoke/building_1028.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/results/smoke/building_1030.json` | `1bc89cd` | Giữ | Biên nhận gọn để kiểm chứng lượt chạy T15 |
| `t15/run.py` | `1bc89cd` | Giữ | Mã, kiểm thử và khóa nguồn T15, kiểm đường dẫn trước khi dời |
| `t15/sha256.json` | `1bc89cd` | Giữ | Mã, kiểm thử và khóa nguồn T15, kiểm đường dẫn trước khi dời |
| `t15/test_offline.py` | `1bc89cd` | Giữ | Mã, kiểm thử và khóa nguồn T15, kiểm đường dẫn trước khi dời |
| `t15/trial.py` | `1bc89cd` | Giữ | Mã, kiểm thử và khóa nguồn T15, kiểm đường dẫn trước khi dời |

</details>


<details>
<summary>A3c · ML HBD và dọn kho (100 đường dẫn)</summary>

| Tệp nguồn | Nguồn, bản đối chiếu | Xử lý | Lý do và bản chọn |
|---|---|---|---|
| `configs/validation_folds.yaml` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `docs/archive/experiment_strategy.md` | `588319c` | Lưu trữ | Đích lưu bản main, dùng sửa liên kết từ nhánh dọn kho |
| `docs/archive/implementation_plan.md` | `588319c` | Lưu trữ | Đích lưu bản main, dùng sửa liên kết từ nhánh dọn kho |
| `docs/archive/occupancy_inference_plan.md` | `588319c` | Lưu trữ | Đích lưu bản main, dùng sửa liên kết từ nhánh dọn kho |
| `docs/archive/README.md` | `588319c` | Giữ | Tách lịch sử và mục lục tài liệu cũ |
| `docs/archive/repository_audit.md` | `588319c` | Lưu trữ | Đích lưu bản main, dùng sửa liên kết từ nhánh dọn kho |
| `docs/archive/research_iteration_2_audit.md` | `588319c` | Lưu trữ | Đích lưu bản main, dùng sửa liên kết từ nhánh dọn kho |
| `docs/archive/research_iteration_2_experiment_strategy.md` | `588319c` | Lưu trữ | Đích lưu bản main, dùng sửa liên kết từ nhánh dọn kho |
| `docs/archive/research_iteration_2_learning_roadmap.md` | `588319c` | Lưu trữ | Đích lưu bản main, dùng sửa liên kết từ nhánh dọn kho |
| `docs/archive/research_iteration_2_plan.md` | `588319c` | Lưu trữ | Đích lưu bản main, dùng sửa liên kết từ nhánh dọn kho |
| `docs/ml_hbd_plan.md` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `docs/PHASE_HISTORY.md` | `588319c` | Giữ | Tách lịch sử và mục lục tài liệu cũ |
| `kaggle_submission/hbd-aligned-v2.ipynb` | `b2598ab` | Lưu trữ | Notebook lịch sử, giữ nguyên byte và tên, tách khỏi T5 |
| `kaggle_submission/hbd-rls-v1.ipynb` | `b2598ab` | Lưu trữ | Notebook lịch sử, giữ nguyên byte và tên, tách khỏi T5 |
| `kaggle_submission/hbd-value-v3.ipynb` | `b2598ab` | Lưu trữ | Notebook lịch sử, giữ nguyên byte và tên, tách khỏi T5 |
| `reports/eda/figures/building_materials_and_scale.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/eda/figures/hbd_30day_bottlenecks.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/eda/figures/shipped_baselines_30scenarios.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/eda/figures/weather_oat_distributions.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/final_capstone_report.md` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/final_presentation_slides.md` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase0_simulator_audit.md` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase2/figures/geometry_zones_profile.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase2/figures/observer_error_diagnosis.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase2_observer_and_geometry.md` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase3/figures/dev_control_ablation.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase3/figures/lobo_prior_comparison.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase3/figures/observer_ablation_comparison.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase3/lobo_prior_metrics.json` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase3_rls_ml_prior.md` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase4/figures/cost_weights_profile.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase4/figures/phase4_dev_fast_ablation.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase4/figures/phase4_dev_full_comparison.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase4_aligned_dispatch.md` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase5/figures/phase5_dev_full_comparison.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase5/figures/shadow_price_profiles.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase5/figures/value_model_cv_comparison.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase5/value_cv_metrics.json` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase5/value_cv_metrics_dagger.json` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase5_value_guided_adp.md` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase6/figures/explainability_importance.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase6/figures/ood_generalization_comparison.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase6/figures/ood_lambda_and_profiling.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase6_ood_explainability_stress.md` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase7/figures/official_30_and_progression.png` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `reports/phase7_submission_audit.md` | `b2598ab` | Lưu trữ | Lịch sử phase 0–7, giữ riêng trong kho lưu trữ ML HBD |
| `research/__init__.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/baselines/__init__.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/baselines/hbd_policy.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/baselines/LICENSE_HBD_APACHE2.txt` | `b2598ab` | Giữ | Kèm giấy phép Apache 2.0 với nguồn ML HBD |
| `research/diagnostics/__init__.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/diagnostics/diagnose_observer.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/diagnostics/eval_rls_observer.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/diagnostics/explain_phase6.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/diagnostics/plot_phase2.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/diagnostics/plot_phase3.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/diagnostics/plot_phase4.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/diagnostics/plot_phase5.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/diagnostics/plot_phase6.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/diagnostics/plot_phase7.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/diagnostics/stress_test_phase6.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/eda/__init__.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/eval_runner.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/features/__init__.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/features/geometry.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/model/__init__.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/model/collect_thermal_data.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/model/train_geometry_prior.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/models/geometry_prior_v1.json` | `b2598ab` | Lưu trữ | Trọng số lịch sử chỉ phục vụ tái lập ML HBD |
| `research/models/value_model_fold_b8_dagger.json` | `b2598ab` | Lưu trữ | Trọng số lịch sử chỉ phục vụ tái lập ML HBD |
| `research/models/value_model_fold_b8_r0.json` | `b2598ab` | Lưu trữ | Trọng số lịch sử chỉ phục vụ tái lập ML HBD |
| `research/models/value_model_v1.json` | `b2598ab` | Lưu trữ | Trọng số lịch sử chỉ phục vụ tái lập ML HBD |
| `research/ood/__init__.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/ood/prepare_ood_scenarios.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/ood/summarize_ood_phase6.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/phase0_smoke_and_audit.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/policies/__init__.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/policies/hbd_aligned_policy.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/policies/hbd_rls_policy.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/policies/hbd_value_policy.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/submission/__init__.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/submission/build_v1_notebook.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/submission/build_v2_notebook.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/submission/build_v3_notebook.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/submission/summarize_official30.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/value/__init__.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/value/collect_value_data.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/value/features.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/value/models.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `research/value/train_value_model.py` | `b2598ab` | Giữ | Cô lập trong research/ml_hbd/ để tránh trùng mô-đun |
| `tests/test_geometry.py` | `b2598ab` | Giữ | Đưa cùng nghiên cứu ML HBD, kiểm lại import |
| `tests/test_hbd_aligned.py` | `b2598ab` | Giữ | Đưa cùng nghiên cứu ML HBD, kiểm lại import |
| `tests/test_hbd_rls.py` | `b2598ab` | Giữ | Đưa cùng nghiên cứu ML HBD, kiểm lại import |
| `tests/test_hbd_value.py` | `b2598ab` | Giữ | Đưa cùng nghiên cứu ML HBD, kiểm lại import |
| `tests/test_phase7_submission_audit.py` | `b2598ab` | Giữ | Đưa cùng nghiên cứu ML HBD, kiểm lại import |
| `tests/test_stress_phase6.py` | `b2598ab` | Giữ | Đưa cùng nghiên cứu ML HBD, kiểm lại import |
| `tests/test_submission_v1.py` | `b2598ab` | Giữ | Đưa cùng nghiên cứu ML HBD, kiểm lại import |
| `tests/test_submission_v2.py` | `b2598ab` | Giữ | Đưa cùng nghiên cứu ML HBD, kiểm lại import |
| `tests/test_submission_v3.py` | `b2598ab` | Giữ | Đưa cùng nghiên cứu ML HBD, kiểm lại import |
| `Tham_khao/smart-buildings-hot-loop-full-nov14.ipynb` | `ac339b3 =1bc89cd` | Bỏ | Tư liệu ngoài dự án, giữ tại nguồn |

</details>


<details>
<summary>A4 · Checkout chính, cấu hình, tài liệu, notebook và công cụ (77 đường dẫn)</summary>

| Tệp nguồn | Nguồn, bản đối chiếu | Xử lý | Lý do và bản chọn |
|---|---|---|---|
| `.agents/skills/control-systems/references/patterns.md` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/control-systems/references/sharp_edges.md` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/control-systems/references/validations.md` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/control-systems/SKILL.md` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/stable-baselines3/references/algorithms.md` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/stable-baselines3/references/callbacks.md` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/stable-baselines3/references/custom_environments.md` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/stable-baselines3/references/vectorized_envs.md` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/stable-baselines3/scripts/custom_env_template.py` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/stable-baselines3/scripts/evaluate_agent.py` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/stable-baselines3/scripts/train_rl_agent.py` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/stable-baselines3/SKILL.md` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `.agents/skills/statistical-analysis/SKILL.md` | `W01` | Bỏ | Tiện ích riêng của môi trường, không thuộc mã dự án |
| `configs/controllers/hybrid-p5-v1-selected.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/controllers/hybrid-p5-v1.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/dynamics-p6-v1.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/m4-grouped-holdout-v1.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/research_iteration_2/d5-final.sha256` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/research_iteration_2/d5-final.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/research_iteration_2/failure-cases-v1.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/research_iteration_2/r6-dynamics-v1.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/research_iteration_2/r7-ppo-pilot.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/research_iteration_2/reference_zone_pi-v1.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/research_iteration_2/splits-v1.sha256` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/research_iteration_2/splits-v1.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/research_iteration_2/splits-v2.sha256` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/research_iteration_2/zone_pi_offhours-v1.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/validation_folds_v1.sha256` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `configs/validation_folds_v1.yaml` | `W01 =W38` | Giữ | Cấu hình và khóa tái lập thử nghiệm W01, W38 trùng |
| `docs/codex_prompt_cma_round2.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_hbd_structure.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_merge_main.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_ml_v4.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_score_improvement.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_t8_weekend_flush.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_t9_night_planner.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_t10_parallel_tuner.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_t11_lookahead_ceiling.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_t13_gap_method.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_t15_y_tuong_v4.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompt_v7_and_budget.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/codex_prompts_tracks.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/experiment_chat_tracker.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/experiments/research-occupancy-control.md` | `W01` | Gộp | Bổ sung bằng chứng occupancy vào sổ thí nghiệm |
| `docs/master_plan_2026-12.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/research_gap_method.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `docs/t14_residual_rl_plan.md` | `W01` | Lưu trữ | Prompt hoặc kế hoạch cũ, lưu trong docs/archive/ sau rà soát |
| `kaggle_submission/energy-hbd-p6.ipynb` | `W01` | Lưu trữ | Notebook lịch sử được main bỏ qua, giữ SHA tại nguồn |
| `kaggle_submission/hybrid_policy.py` | `W01` | Bỏ | Đã có cùng nội dung trong starter-kit-overlay của dự án |
| `kaggle_submission/iteration2_pid_water/neurips_2026_smart_buildings_pid_water.ipynb` | `W01` | Lưu trữ | Notebook lịch sử được main bỏ qua, giữ SHA tại nguồn |
| `kaggle_submission/iteration2_pid_water/pid_water_source_manifest.json` | `W01` | Lưu trữ | Manifest của notebook lịch sử |
| `kaggle_submission/machine-learning.ipynb` | `W01` | Lưu trữ | Notebook lịch sử được main bỏ qua, giữ SHA tại nguồn |
| `kaggle_submission/neurips_2026_smart_buildings_hybrid_p5.ipynb` | `W01` | Lưu trữ | Notebook lịch sử được main bỏ qua, giữ SHA tại nguồn |
| `kaggle_submission/policy_features.py` | `W01` | Bỏ | Đã có cùng nội dung trong starter-kit-overlay của dự án |
| `kaggle_submission/policy_source_manifest.json` | `W01` | Lưu trữ | Manifest của notebook lịch sử |
| `kaggle_submission/smart_buildings_kaggle_cpu_benchmark.ipynb` | `W01` | Lưu trữ | Notebook lịch sử được main bỏ qua, giữ SHA tại nguồn |
| `kaggle_submission/smooth-two-hour-v1.ipynb` | `W01` | Lưu trữ | Notebook lịch sử được main bỏ qua, giữ SHA tại nguồn |
| `kaggle_submission/t11_v23c_1p5k.ipynb` | `W01` | Giữ | Nguồn W01 cho phiên bản riêng, bảo toàn tên và byte |
| `kaggle_submission/t14_1_v23c_early15.ipynb` | `W01` | Giữ | Nguồn W01 cho phiên bản riêng, bảo toàn tên và byte |
| `kaggle_submission/t14_2_lead_candidate.ipynb` | `W01` | Giữ | Nguồn W01 cho phiên bản riêng, bảo toàn tên và byte |
| `kaggle_submission/v6_ml.ipynb` | `W01` | Giữ | Giữ tách biệt v6 rule, kiểm tra liên hệ ID 59612270 |
| `kaggle_submission/v23a_regime_full.ipynb` | `W01 =1bc89cd` | Giữ | Nguồn W01 cho phiên bản riêng, bảo toàn tên và byte |
| `kaggle_submission/v23b_regime_mass.ipynb` | `W01` | Giữ | Nguồn W01 cho phiên bản riêng, bảo toàn tên và byte |
| `kaggle_submission/v23c_t6_g01_02.ipynb` | `W01` | Giữ | Nguồn W01 cho phiên bản riêng, bảo toàn tên và byte |
| `kaggle_submission/v23d_t6_warm_t10_cold.ipynb` | `W01` | Giữ | Cùng H2, khác cách đóng gói. Giữ cả hai bản nguyên byte |
| `notebooks/t14_1_lead_cpu.ipynb` | `W01` | Giữ | Nghiên cứu Minneapolis hoặc T14 chỉ có ở W01 |
| `notebooks/t14_2_counterfactual_cpu.ipynb` | `W01` | Giữ | Nghiên cứu Minneapolis hoặc T14 chỉ có ở W01 |
| `notebooks/t14_k1.ipynb` | `W01` | Giữ | Nghiên cứu Minneapolis hoặc T14 chỉ có ở W01 |
| `notebooks/v23c_minneapolis/build.py` | `W01` | Giữ | Nghiên cứu Minneapolis hoặc T14 chỉ có ở W01 |
| `notebooks/v23c_minneapolis/study.py` | `W01` | Giữ | Nghiên cứu Minneapolis hoặc T14 chỉ có ở W01 |
| `notebooks/v23c_minneapolis/v23c_minneapolis.ipynb` | `W01` | Giữ | Nghiên cứu Minneapolis hoặc T14 chỉ có ở W01 |
| `submit_kaggle.py` | `W01` | Bỏ | Trình gửi bài cá nhân, ngoài quy trình đóng gói |
| `Tham_khao/smart_buildings_viewer.html` | `W01` | Bỏ | Tài liệu bên ngoài, chưa xác lập quyền phân phối |
| `Tham_khao/transferpolicy-notebook.ipynb` | `W01` | Bỏ | Tài liệu bên ngoài, chưa xác lập quyền phân phối |
| `Tham_khao/yes-rl-can-run-a-building-residual-ppo.ipynb` | `W01` | Bỏ | Tài liệu bên ngoài, chưa xác lập quyền phân phối |
| `tools/build_v23_kaggle.py` | `W01` | Giữ | Truy vết cách tạo v23a/b/c, không ghi đè notebook gốc |
| `tools/build_v23d_kaggle.py` | `W01` | Lưu trữ | Trình dựng cũ của W01, chọn build_v23d_h2.py trên T10 |

</details>


<details>
<summary>A5 · Checkout chính, mã nghiên cứu và kiểm thử (137 đường dẫn)</summary>

| Tệp nguồn | Nguồn, bản đối chiếu | Xử lý | Lý do và bản chọn |
|---|---|---|---|
| `research/controllers/adaptive_damper_hybrid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/adaptive_damper_pid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/analyze_iteration2_failures.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/audit_mixed_ahu_demand.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/audit_rollout_artifacts.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/audit_tail_aware_ahu.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/bounded_trend_hybrid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/bounded_trend_pid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/continue_iteration2_r2.py` | `W01` | Lưu trữ | Công cụ điều phối phiên cũ, giữ ngoài luồng chạy chính |
| `research/controllers/continue_iteration2_rule_studies.py` | `W01` | Lưu trữ | Công cụ điều phối phiên cũ, giữ ngoài luồng chạy chính |
| `research/controllers/evaluate_hot_loop_flow_return.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/evaluate_hot_loop_warmup_ramp.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/evaluate_hot_loop_zone_target_ppo.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/evaluate_iteration2.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/evaluate_structural_iteration2.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/hot_loop_flow_return.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/hot_loop_warmup_ramp.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/hot_loop_zone_target_ppo.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/iteration2_policy_entrypoint.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/iteration2_policy_factory.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/mixed_demand_hybrid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/mixed_demand_pid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/offhours_setback_hybrid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/offhours_setback_pid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/prepare_validation_folds.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/r5_cold_cohort.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/reference_zone_pi.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/report_iteration2_pid_water.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/reset_hvac_actions.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/reset_hvac_pid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/run_iteration2_final.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/run_m4_grouped_holdout.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/run_structural_phases.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/schedule_precondition_hybrid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/schedule_precondition_pid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/structural_policy_entrypoint.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/structural_policy_gate.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/structural_policy_recipe.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/summarize_iteration2_baselines.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/tail_aware_ahu.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/test_adaptive_damper_hybrid.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_analyze_iteration2_failures.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_audit_rollout_artifacts.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_bounded_trend_hybrid.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_continue_iteration2_r2.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_evaluate_iteration2.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_evaluate_structural_iteration2.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_mixed_demand_hybrid.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_offhours_setback_hybrid.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_reference_zone_pi.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_reset_hvac_actions.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_run_iteration2_final.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_run_structural_phases.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_schedule_precondition_hybrid.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_structural_policy_gate.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_structural_policy_recipe.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_summarize_iteration2_baselines.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_tail_aware_ahu.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_tune_controller.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_zone_demand_hybrid.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/test_zone_pi_offhours.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/controllers/tune_controller.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/zone_demand_hybrid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/zone_demand_pid.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/controllers/zone_pi_offhours.py` | `W01` | Giữ | Bổ sung nhóm điều khiển nghiên cứu cùng cấu hình W01 |
| `research/energy/build_phase_notebooks.py` | `W01` | Giữ | Giữ logic nghiên cứu năng lượng để tái lập các pilot |
| `research/energy/build_preflush_notebooks.py` | `W01` | Giữ | Giữ logic nghiên cứu năng lượng để tái lập các pilot |
| `research/energy/check_preflush.py` | `W01` | Giữ | Giữ logic nghiên cứu năng lượng để tái lập các pilot |
| `research/energy/check_preflush_r0.py` | `W01` | Giữ | Giữ logic nghiên cứu năng lượng để tái lập các pilot |
| `research/energy/kaggle_layers.py` | `W01` | Lưu trữ | Công cụ điều phối phiên cũ, giữ ngoài luồng chạy chính |
| `research/energy/occupancy_3k.py` | `W01` | Giữ | Giữ logic nghiên cứu năng lượng để tái lập các pilot |
| `research/energy/phoenix_audit.py` | `W01` | Giữ | Giữ logic nghiên cứu năng lượng để tái lập các pilot |
| `research/energy/pipeline.py` | `W01` | Giữ | Giữ logic nghiên cứu năng lượng để tái lập các pilot |
| `research/energy/preflush.py` | `W01` | Giữ | Giữ logic nghiên cứu năng lượng để tái lập các pilot |
| `research/energy/preflush_r0.py` | `W01` | Giữ | Giữ logic nghiên cứu năng lượng để tái lập các pilot |
| `research/energy/preflush_r0_package.py` | `W01` | Giữ | Giữ logic nghiên cứu năng lượng để tái lập các pilot |
| `research/energy/submit_preflush.py` | `W01` | Bỏ | Trình gửi bài cá nhân, ngoài quy trình đóng gói |
| `research/iteration2/audit_reference_notebooks.py` | `W01` | Giữ | Khóa phân tập và giao thức đánh giá |
| `research/iteration2/finalize_geometry_split.py` | `W01` | Giữ | Khóa phân tập và giao thức đánh giá |
| `research/iteration2/freeze_final_manifest.py` | `W01` | Giữ | Khóa phân tập và giao thức đánh giá |
| `research/iteration2/freeze_protocol.py` | `W01` | Giữ | Khóa phân tập và giao thức đánh giá |
| `research/iteration2/test_freeze_final_manifest.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/iteration2/test_freeze_protocol.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/model/collect_hot_loop_forecasts.py` | `W01` | Giữ | Thu thập và đánh giá mô hình động lực cho P6 |
| `research/model/collect_transitions.py` | `W01` | Giữ | Thu thập và đánh giá mô hình động lực cho P6 |
| `research/model/evaluate_hot_loop_walls.py` | `W01` | Giữ | Thu thập và đánh giá mô hình động lực cho P6 |
| `research/model/prepare_rc_dataset.py` | `W01` | Giữ | Thu thập và đánh giá mô hình động lực cho P6 |
| `research/model/README.md` | `W01` | Giữ | Thu thập và đánh giá mô hình động lực cho P6 |
| `research/model/report_dynamics.py` | `W01` | Giữ | Thu thập và đánh giá mô hình động lực cho P6 |
| `research/model/run_transition_collection.py` | `W01` | Giữ | Thu thập và đánh giá mô hình động lực cho P6 |
| `research/model/test_prepare_rc_dataset.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/model/test_train_rc_dynamics.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/model/train_dynamics.py` | `W01` | Giữ | Thu thập và đánh giá mô hình động lực cho P6 |
| `research/model/train_rc_dynamics.py` | `W01` | Giữ | Thu thập và đánh giá mô hình động lực cho P6 |
| `research/occupancy/ablate_cold_tank.py` | `W01` | Giữ | Tái lập phép đo nhận biết người và hồi phục |
| `research/occupancy/evaluate.py` | `W01` | Giữ | Tái lập phép đo nhận biết người và hồi phục |
| `research/occupancy/kaggle_client_recovery.py` | `W01` | Lưu trữ | Công cụ điều phối phiên cũ, giữ ngoài luồng chạy chính |
| `research/occupancy/kaggle_recovery.py` | `W01` | Lưu trữ | Công cụ điều phối phiên cũ, giữ ngoài luồng chạy chính |
| `research/occupancy/kaggle_recovery_worker.py` | `W01` | Lưu trữ | Công cụ điều phối phiên cũ, giữ ngoài luồng chạy chính |
| `research/occupancy/report_recovery.py` | `W01` | Giữ | Tái lập phép đo nhận biết người và hồi phục |
| `research/occupancy/test_rollout.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/occupancy/train.py` | `W01` | Giữ | Tái lập phép đo nhận biết người và hồi phục |
| `research/occupancy/validate_smooth_two_hour.py` | `W01` | Giữ | Tái lập phép đo nhận biết người và hồi phục |
| `research/rl/continue_iteration2_residual.py` | `W01` | Lưu trữ | Công cụ điều phối phiên cũ, giữ ngoài luồng chạy chính |
| `research/rl/evaluate_residual.py` | `W01` | Giữ | Mã nghiên cứu residual PPO và kiểm định, để riêng khỏi policy |
| `research/rl/ppo_numpy.py` | `W01` | Giữ | Mã nghiên cứu residual PPO và kiểm định, để riêng khỏi policy |
| `research/rl/residual_env.py` | `W01` | Giữ | Mã nghiên cứu residual PPO và kiểm định, để riêng khỏi policy |
| `research/rl/residual_policy.py` | `W01` | Giữ | Mã nghiên cứu residual PPO và kiểm định, để riêng khỏi policy |
| `research/rl/test_continue_iteration2_residual.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/rl/test_evaluate_residual.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/rl/test_ppo_numpy.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/rl/test_residual_env.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/rl/test_residual_policy.py` | `W01` | Giữ | Kiểm thử đi cùng mã bổ sung của W01 |
| `research/rl/train_residual_ppo.py` | `W01` | Giữ | Mã nghiên cứu residual PPO và kiểm định, để riêng khỏi policy |
| `research/rl/validate_residual_wrapper.py` | `W01` | Giữ | Mã nghiên cứu residual PPO và kiểm định, để riêng khỏi policy |
| `research/submission/build_final_results.py` | `W01` | Gộp | Tách phần đóng gói và kiểm chứng riêng, tránh trùng tools/ |
| `research/submission/build_iteration2_notebook.py` | `W01` | Gộp | Tách phần đóng gói và kiểm chứng riêng, tránh trùng tools/ |
| `research/submission/build_notebook.py` | `W01` | Gộp | Tách phần đóng gói và kiểm chứng riêng, tránh trùng tools/ |
| `research/submission/build_pid_water_comparator.py` | `W01` | Gộp | Tách phần đóng gói và kiểm chứng riêng, tránh trùng tools/ |
| `research/submission/closeout_iteration2.py` | `W01` | Gộp | Tách phần đóng gói và kiểm chứng riêng, tránh trùng tools/ |
| `research/submission/validate_iteration2_notebook.py` | `W01` | Gộp | Tách phần đóng gói và kiểm chứng riêng, tránh trùng tools/ |
| `research/submission/validate_pid_water_comparator.py` | `W01` | Gộp | Tách phần đóng gói và kiểm chứng riêng, tránh trùng tools/ |
| `research/t14/adapter.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14/build.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14/metrics.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14/runner.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14_1/adapter.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14_1/analyse.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14_1/build.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14_2/analyse.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14_2/build.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14_2/export_early15.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14_2/submission.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `research/t14_2/trial.py` | `W01` | Giữ | Mã T14, T14.1 hoặc T14.2 bổ sung cho 4fd342c |
| `tests/hvac/test_t14.py` | `W01` | Giữ | Bộ kiểm thử T14 tương ứng với mã W01 |
| `tests/hvac/test_t14_1.py` | `W01` | Giữ | Bộ kiểm thử T14 tương ứng với mã W01 |
| `tests/hvac/test_t14_2.py` | `W01` | Giữ | Bộ kiểm thử T14 tương ứng với mã W01 |

</details>


<details>
<summary>A6 · Checkout chính, báo cáo và dữ liệu (152 đường dẫn)</summary>

| Tệp nguồn | Nguồn, bản đối chiếu | Xử lý | Lý do và bản chọn |
|---|---|---|---|
| `experiments/controllers/hybrid-m4-grouped-holdout-v1/execution/building_holdout_generation.log` | `W01` | Bỏ | Nhật ký từng bước, đã có bảng kết quả hoặc manifest |
| `experiments/controllers/hybrid-m4-grouped-holdout-v1/execution/buildings_generation.log` | `W01` | Bỏ | Nhật ký từng bước, đã có bảng kết quả hoặc manifest |
| `experiments/controllers/hybrid-m4-grouped-holdout-v1/execution/events.jsonl` | `W01` | Bỏ | Nhật ký từng bước, đã có bảng kết quả hoặc manifest |
| `experiments/controllers/hybrid-m4-grouped-holdout-v1/execution/weather_holdout_generation.log` | `W01` | Bỏ | Nhật ký từng bước, đã có bảng kết quả hoặc manifest |
| `experiments/controllers/hybrid-m4-grouped-holdout-v1/manifest.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/controllers/hybrid-m4-grouped-holdout-v1/per_scenario.csv` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/controllers/hybrid-m4-grouped-holdout-v1/results.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/model/dynamics-p6-v1/execution/events.jsonl` | `W01` | Bỏ | Nhật ký từng bước, đã có bảng kết quả hoặc manifest |
| `experiments/model/dynamics-p6-v1/execution/status.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/model/dynamics-p6-v1/manifest.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/model/dynamics-p6-v1/manifest.sha256` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/model/dynamics-p6-v1/one_step_metrics.csv` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/model/dynamics-p6-v1/per_zone_metrics.csv` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/model/dynamics-p6-v1/rollout_metrics.csv` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/model/dynamics-p6-v1/validation_metrics.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/model/hot-loop-wall-pilot/building_train_1-fairbanks_1.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_1-phoenix_5.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_2-fairbanks_2.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_2-phoenix_6.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_4-fairbanks_4.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_4-phoenix_8.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_5-fairbanks_5.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_5-phoenix_1.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_7-fairbanks_7.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_7-phoenix_3.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_8-fairbanks_8.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/model/hot-loop-wall-pilot/building_train_8-phoenix_4.npz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `experiments/tuning/hybrid-p5-v1/execution/events.jsonl` | `W01` | Bỏ | Nhật ký từng bước, đã có bảng kết quả hoặc manifest |
| `experiments/tuning/hybrid-p5-v1/finalist_results.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/tuning/hybrid-p5-v1/manifest.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/tuning/hybrid-p5-v1/screen_results.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/tuning/hybrid-p5-v1/search_plan.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/tuning/hybrid-p5-v1/selection.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/tuning/hybrid-p5-v1/transfer/generation.log` | `W01` | Bỏ | Nhật ký từng bước, đã có bảng kết quả hoặc manifest |
| `experiments/tuning/hybrid-p5-v1/transfer/result.json` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/tuning/hybrid-p5-v1/trials.csv` | `W01` | Giữ | Bằng chứng gọn của M4, P5 hoặc P6, giữ sau kiểm đường dẫn |
| `experiments/tuning/hybrid-p5-v1/trials.jsonl` | `W01` | Bỏ | Nhật ký từng bước, đã có bảng kết quả hoặc manifest |
| `reports/controllers/hot_loop_flow_return/pilot_48h.csv` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/controllers/hot_loop_warmup_ramp/pilot_72h.csv` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/controllers/hot_loop_warmup_ramp/README.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/controllers/hot_loop_zone_target_ppo/actor.json` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/controllers/hot_loop_zone_target_ppo/pilot_48h.csv` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/energy/e6.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/energy/ml_alternatives_v4.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/energy/phoenix-guard-screen.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/energy/phoenix_comfort.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/energy/pipeline_combinations_v3.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/energy/v6_preflush.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/model/hot_loop_wall_pilot/scenarios.csv` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/model/hot_loop_wall_pilot/summary.json` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/occupancy/cold_tank_ablation/README.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/occupancy/cold_tank_ablation/results.csv` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/occupancy/p3.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/occupancy/p3_online.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/occupancy/p4_0.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/occupancy/p4_6.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/occupancy/p5_1.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/occupancy/smooth_two_hour_30d/results.csv` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/research_iteration_2/integration_checks.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/kaggle_cpu_benchmark/kaggle_cpu_result.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/kaggle_cpu_benchmark/launch.json` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/kaggle_cpu_benchmark/local_reference.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r0_1/requirements.freeze.txt` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r0_1/runtime_manifest.json` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r0_2/artifact_inventory.csv` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r0_2/scenario_receipt_d2_pairs.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r0_2/scenario_receipt_d3_pairs.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r0_2/scenario_receipt_d4_pairs.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r0_3/notebook_interface.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r0_3/run_contract.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r1_1/coverage.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r1_1/report.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r1_2/case_metrics.csv` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r1_2/step_metrics.csv.gz` | `W01` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `reports/research_iteration_2/r1_3/hypotheses.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r2_1/reference_inventory.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r2_1/report.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r2_2/progress.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r2_2/results.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r2_3/benchmark.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r2_3/pi_smoke_results.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r2_3/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r2_3/progress.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r2_3/public_comparison.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r2_3/scenario_receipt_d3_r2_subset.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r2_4/benchmark.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r2_4/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r2_4/progress.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r2_4/public_comparison.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r2_5/d3_comparison.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r2_5/progress.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r2_6/benchmark.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r2_6/locked_base.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r3/benchmark.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r3/decision.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r3_1/d2_comparison.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r3_1/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r3_1/report.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r3_2/d2_comparison.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r3_2/d2_diagnostics.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r3_3/d2_uniform_capacity.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r3_3/offline_action_replay.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r3_3/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r3_4/minneapolis_mixed_ahu.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r3_4/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r3_5/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r3_gate/d2_screening.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r3_gate/d3_gate.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r3_gate/d3_progress.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r3_gate/d3_recovery.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r3_gate/d4_diagnostics.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r3_gate/d4_parallelism.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r3_gate/episode_budget.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r3_gate/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r3_gate/progress.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r4/ahu_cycling_preflight.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r4/benchmark.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r4/decision.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r4/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r4/smoke_recovery.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r5/benchmark.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r5/cold_cohorts.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r5/decision.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r5/pid_pressure_hws_offline_replay.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r5/pid_sat_offline_replay.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r5/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r6_1/dataset_audit.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r6_1/report.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r6_2/results.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r6_2/rollout_metrics.csv` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r7_1/case_plan.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r7_1/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r7_1/results.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r7_2/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r7_2/profile.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r7_3/d3_results.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r7_3/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r7_4/benchmark.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r7_4/final_gate.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r7_4/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r8_1/report.md` | `W01` | Lưu trữ | Kết luận pha cũ, liên kết từ lịch sử nếu cần |
| `reports/research_iteration_2/r8_2/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r8_3/p5_rehearsal.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/research_iteration_2/r8_3/preparation.md` | `W01` | Lưu trữ | Bối cảnh chuẩn bị và môi trường, chỉ lưu sau khi lọc thông tin máy |
| `reports/research_iteration_2/r8_4/pid_water_notebook_validation.json` | `W01` | Giữ | Chẩn đoán và đối chứng gọn của lượt nghiên cứu thứ hai |
| `reports/submission/final_results.json` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/submission/interface.md` | `W01` | Lưu trữ | Thí nghiệm cũ phục vụ truy vết quyết định |
| `reports/submission/kaggle_result.json` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/submission/notebook_validation.json` | `W01` | Giữ | Bảng đo, tham số hoặc biên nhận gọn chưa có trên main |
| `reports/tracks/t14.md` | `W01` | Gộp | Đưa diễn biến từng mốc vào báo cáo T14 |
| `reports/tracks/t14_1.md` | `W01` | Gộp | Đưa diễn biến từng mốc vào báo cáo T14 |
| `reports/tracks/t14_2.md` | `W01` | Gộp | Đưa diễn biến từng mốc vào báo cáo T14 |

</details>


<details>
<summary>A7 · T12 chưa commit (57 đường dẫn)</summary>

| Tệp nguồn | Nguồn, bản đối chiếu | Xử lý | Lý do và bản chọn |
|---|---|---|---|
| `kaggle_submission/t12_p1_v23c.ipynb` | `W10` | Giữ | Ứng viên P1 của T12, chưa gán điểm công khai |
| `research/t12/analyse.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/analyse_p0.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/analyse_p1.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/bao_cao_abcd.md` | `W10` | Gộp | Hợp nhất kết luận từng pha, giữ đường dẫn tới số liệu |
| `research/t12/build.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/chenh_lech_ca.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/chenh_lech_gio.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/diagnose.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/diem.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/diem_khung.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/diem_reward_micro.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/extended.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/hieu_khung.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/hieu_reward_micro.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/kiem_tra_abcd.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/minneapolis.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/P0.md` | `W10` | Gộp | Hợp nhất kết luận từng pha, giữ đường dẫn tới số liệu |
| `research/t12/p0.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/p0_results/bao_hoa.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p0_results/ca_ngay.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p0_results/hoi_nhiet.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p0_results/khi_lanh.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p0_results/README.md` | `W10` | Gộp | Hợp nhất kết luận từng pha, giữ đường dẫn tới số liệu |
| `research/t12/p0_results/so_sanh_43_phong.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p0_results/theo_khung.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p0_results/theo_ngay.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p0_results/theo_seed.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p0_results/tong_quan.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/P1.md` | `W10` | Gộp | Hợp nhất kết luận từng pha, giữ đường dẫn tới số liệu |
| `research/t12/p1_policy.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/p1_results/buoi.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p1_results/diem.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p1_results/hieu.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p1_results/hieu_phong.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p1_results/hoi_nhiet.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p1_results/ngay.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p1_results/phong.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/p1_results/README.md` | `W10` | Gộp | Hợp nhất kết luận từng pha, giữ đường dẫn tới số liệu |
| `research/t12/p1_run.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/pack_extended.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/pack_p0.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/pack_p1.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/pack_submission_p1.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/README.md` | `W10` | Gộp | Hợp nhất kết luận từng pha, giữ đường dẫn tới số liệu |
| `research/t12/report_abcd.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/t12_abcd_cpu.ipynb` | `W10` | Giữ | Notebook CPU để tái lập từng bước T12 |
| `research/t12/t12_buoc1_cpu.ipynb` | `W10` | Giữ | Notebook CPU để tái lập từng bước T12 |
| `research/t12/t12_minneapolis_cpu.ipynb` | `W10` | Giữ | Notebook CPU để tái lập từng bước T12 |
| `research/t12/t12_p0_cpu.ipynb` | `W10` | Giữ | Notebook CPU để tái lập từng bước T12 |
| `research/t12/t12_p1_cpu.ipynb` | `W10` | Giữ | Notebook CPU để tái lập từng bước T12 |
| `research/t12/theo_gio.csv` | `W10` | Giữ | Bảng đối chiếu T12, giữ phân cấp P0 và P1 |
| `research/t12/verify.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/verify_p0.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/verify_p1.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/write_abcd.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |
| `research/t12/write_p1.py` | `W10` | Giữ | Mã phân tích, đóng gói và kiểm chứng duy nhất của T12 |

</details>


<details>
<summary>A8 · Các worktree v23c chưa commit (44 đường dẫn)</summary>

| Tệp nguồn | Nguồn, bản đối chiếu | Xử lý | Lý do và bản chọn |
|---|---|---|---|
| `research/energy/v23c_dev14/kaggle_dev.py` | `W23` | Bỏ | Thao tác Kaggle gắn đường dẫn và phiên làm việc riêng |
| `research/energy/v23c_dev14/score_d1.py` | `W23` | Gộp | Chỉ lấy phép đối chiếu D1 vào công cụ sẵn có |
| `research/energy/v23c_dev14/stage_candidates.py` | `W23` | Bỏ | Thao tác Kaggle gắn đường dẫn và phiên làm việc riêng |
| `research/energy/v23c_dev14/test_combo.py` | `W23` | Giữ | Kiểm thử tổ hợp còn thiếu trên main |
| `research/energy/v23c_frost/.gitignore` | `W24` | Bỏ | Cấu hình bỏ qua hoặc siêu dữ liệu phiên chạy riêng |
| `research/energy/v23c_seeds/.gitignore` | `W32` | Bỏ | Cấu hình bỏ qua hoặc siêu dữ liệu phiên chạy riêng |
| `research/energy/v23c_seeds/kernel-metadata.json` | `W32` | Bỏ | Cấu hình bỏ qua hoặc siêu dữ liệu phiên chạy riêng |
| `run_heating/check.log` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/monitor.err` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/monitor.log` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/monitor.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/result/cases.csv` | `W25` | Giữ | Bằng chứng gọn của phép đo heating, gắn vào báo cáo |
| `run_heating/result/lock.json` | `W25` | Giữ | Bằng chứng gọn của phép đo heating, gắn vào báo cáo |
| `run_heating/result/summary.json` | `W25` | Giữ | Bằng chứng gọn của phép đo heating, gắn vào báo cáo |
| `run_heating/result/v23c-heating-cpu.log` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/result/v23c_heating.zip` | `W25` | Bỏ | Dữ liệu thô ngoài kho, ghi vị trí và mã băm |
| `run_heating/src/benchmark.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/__init__.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/common/__init__.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v0_baseline/LICENSE` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v0_baseline/SOURCE.md` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v1_modular/constants.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v1_modular/dispatch.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v1_modular/hot_water.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v1_modular/observer.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v1_modular/occupancy.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v1_modular/policy.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v1_modular/schedule.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v2_hot_guard/policy.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v3_cma/constants.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v3_cma/policy.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v6_preflush/mixin.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v6_preflush/policy.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/hvac/policies/v20_t6_base/policy.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/manifest.json` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/metrics.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/policy.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/project.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/scenarios.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/test_batch.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/src/test_heating.py` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/upload/kernel-metadata.json` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/upload/v23c_heating.ipynb` | `W25` | Bỏ | Bản dựng hoặc nhật ký cục bộ của lượt heating |
| `run_heating/verify.py` | `W25` | Gộp | Chuyển phần xác minh số liệu cần thiết sang công cụ |

</details>

<a id="ma-bam"></a>

## Phụ lục B · Vị trí và SHA-256

Nguồn là mã worktree hoặc SHA commit, đường dẫn tính từ gốc tương ứng. Mã băm dùng byte gốc trên đĩa hoặc blob Git. **15 tệp trên 1 MB**, trong đó 4 tệp hình và CSV đã có trên main. Giữ nguyên bốn tệp đó để tránh làm hỏng báo cáo, không thêm tệp lớn mới. Giữ gói mô phỏng ngoài nhánh, kể cả NPZ nhỏ đi theo bộ dữ liệu lớn. Không có cam kết rằng có thể tái chạy mọi báo cáo chỉ từ bản sao Git.

Đã băm lại hai checkpoint nằm cạnh checkout chính. Cả hai trùng SHA-256 ghi trong `t10_k2p2t11.json`. Giữ nguyên các tệp này ngoài Git.

| Phép đo | Vị trí tính từ thư mục chứa checkout chính | SHA-256 |
|---|---|---|
| H2 + T11 | `t10-k2p2t11-8502d4bf-results/t10_k2p2t11_checkpoint.zip` | `4efebe077d22c5e0e3283605591eba7d5475b30cb5c120070bcd7fccacf67d66` |
| K2 pha 2 trước đó | `t10-k2p2-6627eb76-results/t10_k2p2_checkpoint.zip` | `3358deda29de726ffce959b52acc461dd2460a23c87e8dcfcab153d0d9455a68` |


<details>
<summary>B1 · Tệp lớn hơn 1.000.000 byte (15 tệp)</summary>

| Nguồn | Đường dẫn | Byte | SHA-256 |
|---|---|---|---|
| `b3616bf` | `experiments/occupancy/p2/scenarios/building_0815/minneapolis_2/floor_plan.npy` | 2.317.568 | `cdf01e604f30d97bd46dd4e1f42c8a487cb0a8270169e27f28d684d9f50da31d` |
| `b3616bf` | `experiments/occupancy/p2/scenarios/building_0815/minneapolis_2/zone_map.npy` | 2.317.568 | `191f978d67bf3bbd32fad3aa5db82218a6fca30e391b2e60c69e6b04fef12fda` |
| `W01` | `kaggle_submission/energy-hbd-p6.ipynb` | 1.007.543 | `d55e232400675f8aa77abfa33cfc148f45a76f4b20f238c6f5732925d489f198` |
| `main` | `reports/eda/figures/weather_windows.png` | 1.663.116 | `861c370ea4a4624d2f016a7210ce5caf1f68679e5d5e79ba5506bec12ddd482c` |
| `main` | `reports/eda/figures/weather_windows.svg` | 1.044.719 | `a6b5ef40b60b5578575747a8614e3e981ab4b963473da0b991f40798757aedad` |
| `W01` | `reports/research_iteration_2/r1_2/step_metrics.csv.gz` | 6.018.349 | `4cd3af686eae198230915716df3bbc9bcde2a45c61050f8f23e01729a6d0793d` |
| `main` | `reports/tracks/dev14_G_cases.csv` | 1.099.451 | `6c1eea037e31d284289660fc2e56e6f2821e150ecc20086cd56c806cebb12359` |
| `main` | `reports/tracks/v23c_p0_1015/room27.csv` | 1.188.614 | `755b41107276a26726bfdcc039c4e0efec90e48a7fe65086ccb429a4c079507d` |
| `W25` | `run_heating/result/v23c_heating.zip` | 6.590.738 | `2c5a56d03c7a085ae67f4337b15dc495f54788d2d549de91872336e0251d5f61` |
| `db53c1a` | `t10_input.zip` | 1.528.695 | `10189cb6da7ea25d249761b38000ed54fcc9a299d6ab456245f1e950a4cc1f11` |
| `db53c1a` | `t10_k2p1_input.zip` | 1.536.423 | `9425dbdefc0630b4c289f20c23d7c5da1d52fb59701cb74891b96e26b09d3c75` |
| `db53c1a` | `t10_k2p1h_input.zip` | 1.541.023 | `ddc146af587cd80053ddbec4cc874db133b3639829bf9fa8931429fd3b863d0d` |
| `db53c1a` | `t10_k2p2_input.zip` | 1.569.114 | `6627eb76aee7307e8ab020b02435d88260644cde3df93be83adc5e108545d9dc` |
| `db53c1a` | `t10_k2p2t11_input.zip` | 1.591.839 | `8502d4bfc4fb0954d701bf6627a18c38d4c01a651d83462c5a79978603241c3b` |
| `W01` | `Tham_khao/smart_buildings_viewer.html` | 1.302.076 | `da6d7d0ea3698f9f5b66429530f490971e4d52203f8d3a107aaa9b2f1affc5d0` |

</details>


<details>
<summary>B2 · Gói và mảng dữ liệu còn lại (66 tệp)</summary>

| Nguồn | Đường dẫn | Byte | SHA-256 |
|---|---|---|---|
| `main` | `experiments/energy/v6-preflush-duration/d01-full.npz` | 160.518 | `fc86ec9c15e680aaf64aa35b2fb2725e946520e7c7c65ca0e3820a2951ff60c1` |
| `main` | `experiments/energy/v6-preflush-duration/d01-short.npz` | 160.685 | `b64d8d49ae34b8a193b65b41adbd6705537402d6377fdf162dd72e3662408ca1` |
| `main` | `experiments/energy/v6-preflush-duration/d02-full.npz` | 187.241 | `bcd970567f8144a4524ba5d8dddebcf06d8ab921609ef4c61364083320e0ff83` |
| `main` | `experiments/energy/v6-preflush-duration/d02-short.npz` | 187.420 | `c21845dd2ab5a3f59ed0b51d95b8cab2c47f6e7f8e8d58c815cbd634dd4d1d0f` |
| `main` | `experiments/energy/v6-preflush-duration/d03-full.npz` | 235.790 | `38cb4fd6081c0a1da76b86d9995d2bca2b82b30f8e5946081598884bb06b229d` |
| `main` | `experiments/energy/v6-preflush-duration/d03-short.npz` | 235.790 | `38cb4fd6081c0a1da76b86d9995d2bca2b82b30f8e5946081598884bb06b229d` |
| `main` | `experiments/energy/v6-preflush-duration/d04-full.npz` | 173.631 | `c2ffcfe8dbab590644a718b6e83cd7fe236067e83e69c5322ccbb564e8102e59` |
| `main` | `experiments/energy/v6-preflush-duration/d04-short.npz` | 173.688 | `f908f55edc9a566691df2fd1abb0ba17211666bbd0fc3825e597fd9f9d2a409c` |
| `main` | `experiments/energy/v6-preflush-duration/d05-full.npz` | 187.822 | `4f41d69c6e4fdc5d1358817ea03e151493fb33fd17677650d9bda8944dac46ad` |
| `main` | `experiments/energy/v6-preflush-duration/d05-short.npz` | 187.822 | `4f41d69c6e4fdc5d1358817ea03e151493fb33fd17677650d9bda8944dac46ad` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_1-fairbanks_1.npz` | 158.826 | `f23ce4d78d9d6fd50d7e36913141970ff8309589ef75168b058eaa62ce2afb88` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_1-phoenix_5.npz` | 158.582 | `a053f779baf41b1d65112322d4f2fb9a3adf3b64d11ce44b60b2f7cc94f2d960` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_2-fairbanks_2.npz` | 365.008 | `ce38a308d8384cb1ca7b5e50560bbda586f9b4c3256efd884f3591e4bb165b80` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_2-phoenix_6.npz` | 350.865 | `b30181ed229592fe26a5ebd98c795e87d6722662ed2a5683c7fa9ba5f8bd8869` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_4-fairbanks_4.npz` | 217.435 | `dd86683b9747ecdb50fca3aa39bfe04929c6321e70b2e6e140066c8fe444b923` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_4-phoenix_8.npz` | 212.007 | `8ad1e528c5c911ca75e2db7fa3c6880f8773d9e18d07bd9a2057acf3ec47fab5` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_5-fairbanks_5.npz` | 293.426 | `3fe7e49b45de09ef190982959fc9dd2e1f1ca9109882f4d32ca001ab5030299d` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_5-phoenix_1.npz` | 313.505 | `a5b2780e95f353d05d019c38ef9abaae17ff6e5089cef7ecebab12c87ae4bfc7` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_7-fairbanks_7.npz` | 148.686 | `83a5716bf6fe8faf8b765794eba5c5939b4e787fcda68598b5cf589c81d9d06d` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_7-phoenix_3.npz` | 148.278 | `47aa4663652945fe21b7d313078ae03e2b94840d728e0c36e3e22683ddaa08a3` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_8-fairbanks_8.npz` | 124.982 | `57e0eb71e78e6f1fb77c3f080e00c217b6db3b2536e1c5cf96cd092575ca0967` |
| `W01` | `experiments/model/hot-loop-wall-pilot/building_train_8-phoenix_4.npz` | 123.879 | `c839a1be119893f87ace258606c4f3b0e2e70988437b69ff34d4c70ed7c033cc` |
| `1bc89cd` | `t15/references/a_1015.npz` | 24.900 | `a97406b8c7950d883d67ca4dbcfe5fe865bd047b056cb91b3b21fd49831bfc1b` |
| `1bc89cd` | `t15/references/a_1028.npz` | 22.985 | `c8c76cb39017ca133b56660274f6d3cb28f0fc61386672b20c974858e375a240` |
| `1bc89cd` | `t15/references/v6.zip` | 923.942 | `298e90639fa86b8119a692957867ce0bc2e265ac005076e2517149261fe2a9cf` |
| `1bc89cd` | `t15/references/v23a.zip` | 931.174 | `a10f8e76519ae5ba575c1b9456dcee8ed0820a8cb9594afb922707fef8ba405f` |
| `1bc89cd` | `t15/references/v23c_1006.npz` | 19.068 | `557793e430b745abfbc887163b4be5ed60867afa54734a661400a10ae1cf457a` |
| `1bc89cd` | `t15/references/v23c_1007.npz` | 20.216 | `2ba0749e816a56f2b95e5d946eb44606ddf01a07087ed72dd8d43e75c89ced30` |
| `1bc89cd` | `t15/references/v23c_1013.npz` | 21.196 | `112a7ff4ba03e50d71a83631697a79455d21d84dccc996713a7254fb67d3d3a9` |
| `1bc89cd` | `t15/references/v23c_1015.npz` | 24.507 | `5a90c4aab95e796a31cf59780d517ec04b284e95b1d7f2f0e154b4996d9c0be6` |
| `1bc89cd` | `t15/references/v23c_1021.npz` | 22.482 | `76c368f6ef6b715c887dfc6d0eb03bc129d405fb0349c9c13f1c8aa24ad35a8a` |
| `1bc89cd` | `t15/references/v23c_1022.npz` | 22.336 | `9e59a248849c44abc3edd8e72f909f0537d6e999eb7c570b39a2daca6c5531d4` |
| `1bc89cd` | `t15/references/v23c_1028.npz` | 22.782 | `70a29293045c86fe035be399ee103b726641f3b774b223c1a6904e9c4bec9f3c` |
| `1bc89cd` | `t15/references/v23c_1030.npz` | 24.863 | `390c9cffd2c0aefc68c9ac3a2163c3134ac3adf6807e2e564457d565475ec49f` |
| `1bc89cd` | `t15/results/recovery/M1_1006.npz` | 57.868 | `8a462d3728b2a1787fe5d76a8a47592beea869dcece676b571f6b5c7fea4b0c9` |
| `1bc89cd` | `t15/results/recovery/M1_1007.npz` | 79.440 | `a6791ca7ca664f94a78efbf3b28d2a8c69386372d786faac2876d16483b3b65c` |
| `1bc89cd` | `t15/results/recovery/M1_1013.npz` | 72.898 | `dd57e99280d3fec95e57b0287724d5788e4bc5a6246b69aced4c04e6617f93cc` |
| `1bc89cd` | `t15/results/recovery/M1_1015.npz` | 172.420 | `21535355788f16b333bf1bfbfe233d29351f2336a333abfe378fdc060be65f6d` |
| `1bc89cd` | `t15/results/recovery/M1_1021.npz` | 59.957 | `3e53c9054538e371d24eacf7819aaf2de37b0bcd1043e431f782b654fdc5a771` |
| `1bc89cd` | `t15/results/recovery/M1_1022.npz` | 69.326 | `dcd7b44cb3015d523c499a9e47d23f3202cf981daad498fd163f4cd67d17adf6` |
| `1bc89cd` | `t15/results/recovery/M1_1028.npz` | 194.220 | `3fbff7bcbe5254ca80c87561b7d459948f7b3d5eed8a9db88c9b49f08a486723` |
| `1bc89cd` | `t15/results/recovery/M1_1030.npz` | 61.143 | `ec57f2a9f919d15e2561e2699805ef050426b22fc95af2794b8e1b0a0ec508f5` |
| `1bc89cd` | `t15/results/recovery/M3_1006.npz` | 48.235 | `b32b2dbacae4acee85597a4f9fc4ed1512ee64df1cbf405fee2125727654494d` |
| `1bc89cd` | `t15/results/recovery/M3_1007.npz` | 49.253 | `897e73005f86fe73f6964a82a078802dcf2a145255c1cc155cd43c27d71e9e9d` |
| `1bc89cd` | `t15/results/recovery/M3_1013.npz` | 51.606 | `88bd705a0ece93f632b8ee918ba937cbbdeb28c8f7c404dc770e76ce178980d9` |
| `1bc89cd` | `t15/results/recovery/M3_1015.npz` | 52.286 | `ad8a2b8234424d0672b2d764050afae87ebfb0bdf32a059d35d8f46ba1c2cd9f` |
| `1bc89cd` | `t15/results/recovery/M3_1021.npz` | 61.952 | `9173c935b8fc3f4fcb0c9417b8f892880b357dbb36731bccf74231b270ae1a0a` |
| `1bc89cd` | `t15/results/recovery/M3_1022.npz` | 53.353 | `c3ab332b31531b92488a963511a0429004a3c5f4ff95d38a2d1e3ba9ffa43f3f` |
| `1bc89cd` | `t15/results/recovery/M3_1028.npz` | 49.192 | `87085bd731b5be9a3347ea25fdba8fbc7ea2c27527e360748585d033dd777488` |
| `1bc89cd` | `t15/results/recovery/M3_1030.npz` | 61.549 | `92c17c1e9c09656a9cde4f86bc54df5c36c231696d7608469ab1ff1bf6848b1a` |
| `1bc89cd` | `t15/results/recovery/O_1006.npz` | 48.596 | `f2be6d79409e1084d8f7aec3117e5362806947581755f25e38560ee3c678935d` |
| `1bc89cd` | `t15/results/recovery/O_1007.npz` | 48.906 | `94afeaa31ba9902516f4e43b413ce68a2efa666f23474635a3fa2a366c285148` |
| `1bc89cd` | `t15/results/recovery/O_1013.npz` | 53.540 | `b2c0be019e7c9963d8af3d36057dc0fd8224a6ebea6f9d087403cea4bb1e2901` |
| `1bc89cd` | `t15/results/recovery/O_1015.npz` | 54.268 | `43cbad6af393d358706aaddf73577dcda0563eb4a53fd8425a0aa874920bf7ff` |
| `1bc89cd` | `t15/results/recovery/O_1021.npz` | 61.378 | `0e40b0a82462e5e2faa51be88e875a63b5ca5f0f53d57aaf8463d8365fd9a57e` |
| `1bc89cd` | `t15/results/recovery/O_1022.npz` | 51.619 | `a535e1c88f0da2cbbb63994b6292b57f50303d56315fa6ccb6d7f207b25f9dfb` |
| `1bc89cd` | `t15/results/recovery/O_1028.npz` | 50.399 | `deaa26f956f7fb068cfb5f0a205da784f16ae347f7c7af06be21570900252f13` |
| `1bc89cd` | `t15/results/recovery/O_1030.npz` | 61.937 | `066e787b0143b123d960009cd17c1d7105d422a1085e0acd1d497d09bce7c505` |
| `1bc89cd` | `t15/results/recovery/T_1006.npz` | 46.751 | `dcc157714e2a4dc1ae2c4c936ff717cbf679cf627e9f9a2bb099869ae793ee49` |
| `1bc89cd` | `t15/results/recovery/T_1007.npz` | 48.284 | `71947aee3b270c5a0d28107b0b8cc9ab588fb1fdf029bac66cd9c96a8afc46d4` |
| `1bc89cd` | `t15/results/recovery/T_1013.npz` | 51.563 | `10e20c4e611807c3eef13a16cbaed9ec3bc3f8e9d0a43969b0d6cea0918d8172` |
| `1bc89cd` | `t15/results/recovery/T_1015.npz` | 52.187 | `f066f7e41b6848deb52468cc35bc388e33e6a4fac55a2a1e0aad8e2a8573a197` |
| `1bc89cd` | `t15/results/recovery/T_1021.npz` | 60.011 | `71e452156b0c33c780f5a31dca072cb13ded0e65130c5c87a4baa093ee27aa7b` |
| `1bc89cd` | `t15/results/recovery/T_1022.npz` | 51.460 | `c6ab81cd15d29f25fd0e64999632c0b0682852eb75762aeb39431719c52e27f0` |
| `1bc89cd` | `t15/results/recovery/T_1028.npz` | 49.340 | `d2db5fd35fc900265bafb630aa0ed78ba2f68aeeca6185b7f8360ccdaefcae9b` |
| `1bc89cd` | `t15/results/recovery/T_1030.npz` | 61.265 | `48d8fb0f2ad5c19cd3ac9b1d9e652e93986de155f83624dd8c618ed67cf5f15a` |

</details>


<details>
<summary>B3 · Notebook còn lại (116 tệp)</summary>

| Nguồn | Đường dẫn | Byte | SHA-256 |
|---|---|---|---|
| `main` | `kaggle_submission/energy-hbd-cma.ipynb` | 58.052 | `46c55036e8ac88abaf085abbc98c53232c4f4e192bd76c95bfb0d5ad2422130b` |
| `main` | `kaggle_submission/energy-hbd-e4.ipynb` | 54.541 | `2350a319af9c1c9265aba1198a7d213663cfb1459c16bf8ec25fec5f353ae27b` |
| `main` | `kaggle_submission/energy-hbd.ipynb` | 52.699 | `a0e8d8941abf9238e124f0c6c8004cbfe54f37d11ddd5a74c30098cdad14c35b` |
| `b2598ab` | `kaggle_submission/hbd-aligned-v2.ipynb` | 136.158 | `37e0fd19864cfd52e1df1f202283589671c310da5aa19eff8d31c5713cc9dbec` |
| `b2598ab` | `kaggle_submission/hbd-rls-v1.ipynb` | 110.501 | `765fa623c6a6baa0ea54456886ba3de58ff6cb7f6e9bc8b358be0ecfcd948320` |
| `b2598ab` | `kaggle_submission/hbd-value-v3.ipynb` | 334.879 | `f1fe68307f3fc3eb78c7d1f7a4088c375be312345f0b6bf493caea53b1f37147` |
| `main` | `kaggle_submission/hot-loop-flow-weighted-return-v1.ipynb` | 152.542 | `7a90eab72f4329bee6b54e789aa93d05915f53bd538e3ff56149087fb804ea91` |
| `W01` | `kaggle_submission/iteration2_pid_water/neurips_2026_smart_buildings_pid_water.ipynb` | 26.089 | `7e5457478c9cbd75eb1c9bbda74b6c67643fefd3c2e052c6836d412534143099` |
| `W01` | `kaggle_submission/machine-learning.ipynb` | 24.916 | `de057b5c64d1d9cddf72b2570f2d0e49f4ca0a4f68a38cf3865deffbca45a893` |
| `W01` | `kaggle_submission/neurips_2026_smart_buildings_hybrid_p5.ipynb` | 26.253 | `ad9f5db3a38a827db56eaa9869895e36ddb48f4942566a2074711a645a8cb3fd` |
| `main` | `kaggle_submission/occupancy-p0.ipynb` | 149.052 | `8710aef996f5fe5577b6a3a3cf8cd7c799c3668140363062789622b5974d44de` |
| `main` | `kaggle_submission/occupancy-v1.ipynb` | 954.978 | `74aefed0fb827ef7ce794f1c6a9684b17dfb587b47953d12c03f932c82e2b196` |
| `W01` | `kaggle_submission/smart_buildings_kaggle_cpu_benchmark.ipynb` | 26.734 | `e0f464300650bd27ee822806022d554afe4fea015b621bdecf1b57aaa769c7c4` |
| `W01` | `kaggle_submission/smooth-two-hour-v1.ipynb` | 149.511 | `509523afd558e2ac41413ed288627474debee0675c148d6fcd60869198f8367e` |
| `W01` | `kaggle_submission/t11_v23c_1p5k.ipynb` | 77.839 | `f95a851a9a762a7c2efa0e226e5133bce73166de7d0910b715c92e666ac0cc03` |
| `db53c1a` | `kaggle_submission/t11_v23d_1p5k.ipynb` | 83.118 | `44365cdde1dda463cd8a559ce7283c7dce626a592863735042b1acba4fe7e4ae` |
| `W10` | `kaggle_submission/t12_p1_v23c.ipynb` | 68.789 | `ac0fa1d7252f603ea342d5d46e124d6aa91e054705daa5d8a84586fda0aa8c60` |
| `W01` | `kaggle_submission/t14_1_v23c_early15.ipynb` | 65.591 | `098cf614a3817af3d08dd9652da2edd443bf6bb413e4a4ace88366e1c64b8ac9` |
| `W01` | `kaggle_submission/t14_2_lead_candidate.ipynb` | 74.030 | `0f7ad5510da0d74b068e6a64438726c4bed5094656546a39f19e253d01641aff` |
| `main` | `kaggle_submission/v0_baseline.ipynb` | 55.997 | `523d6f56958056e4ee35908d6820ff74b5808c13e841a01a81130f040de0ff37` |
| `main` | `kaggle_submission/v1_modular.ipynb` | 62.690 | `267db9bafd13aaace7a150707426cf83b104732393813cd6dd5bb476ac8cadb6` |
| `main` | `kaggle_submission/v2_hot_guard.ipynb` | 67.209 | `f199d2da439f591036fefa1362a4c866d7724dfd92db6c9d9b74bb1215d9edd2` |
| `main` | `kaggle_submission/v3_cma.ipynb` | 68.885 | `d47804bfae9d7968d64a085108f5c2c14751985cdd74fb4918587baf084fd722` |
| `main` | `kaggle_submission/v4_last_step.ipynb` | 71.921 | `c08267b472e9d635892d5720ca526073a497f9f732c1bbf8948c67d639df0bca` |
| `main` | `kaggle_submission/v5_tank_drain.ipynb` | 73.783 | `cd57dfb134b6fbe3f84692dca5f0ce02e14f973cfd87aa432d4777c378c85a5b` |
| `W01` | `kaggle_submission/v6_ml.ipynb` | 273.619 | `94ce56b7ce6e011606effcbd9d685223bd8b58fbb4379bd681ebbd6b7dc2e94c` |
| `main` | `kaggle_submission/v6_rule.ipynb` | 63.884 | `e363c0397bc3c79a691bb448d46334f045ab13b8088e081fedcbdccc3ec1ed9b` |
| `main` | `kaggle_submission/v7_last_step_preflush.ipynb` | 80.739 | `605c4d1c1f63a8d5927f14893c647078b90e6ed6ce4ec0c98fab346c88a32c1d` |
| `main` | `kaggle_submission/v8_coil_hot_water.ipynb` | 67.129 | `40decacc6cb385d5162dccf4696797d9f8bf09b485ebde631c6ebae84e74f7a5` |
| `main` | `kaggle_submission/v9_fan_pressure.ipynb` | 64.715 | `098eedc841f399dd4123f4b9d3222099941b2809f86311628cc9283146cf53b6` |
| `main` | `kaggle_submission/v10_preflush_coil_hot_water.ipynb` | 74.417 | `bd26e74f78292708e0f818f25d70ac00ddfae43d4219bb53de20a825bcaa3520` |
| `1523da3` | `kaggle_submission/v12_per_ahu_preheat.ipynb` | 71.880 | `66cae9d8ee0b5f8333e25c3ea8e396b63f41887bc468a1ff4b9a848930d37b09` |
| `cb2a9e9` | `kaggle_submission/v15d.ipynb` | 125.592 | `bceafdd4e3afe44f5bfbe7c1fc98afb971b423e3ab6e18b4f1327899c857dacc` |
| `1223259` | `kaggle_submission/v21_submission.ipynb` | 74.308 | `eea73bae074b0b65846dbe3a4836fdf3a27fe5297501450e77f3038a72ca0cf1` |
| `29050d6` | `kaggle_submission/v21_weekend_flush.ipynb` | 66.607 | `6908f6e8a304ec6702291625c796dd700ae930b1c82b24571cd7263651e586b6` |
| `1223259` | `kaggle_submission/v22_submission.ipynb` | 75.183 | `2b0348f307f99504c5fd6e83a461aa96e0fbf41c613e3c41cdc3af5dfe6e8dcb` |
| `1223259` | `kaggle_submission/v23_submission.ipynb` | 75.971 | `8834bade70a1275e1c93d323e1400b540406c2ac2136060bbb82033373d16935` |
| `W01` | `kaggle_submission/v23a_regime_full.ipynb` | 69.124 | `c9ccdac6bf2820c5c60090684661b548231643944c6c503047f1e66bcb024d6c` |
| `W01` | `kaggle_submission/v23b_regime_mass.ipynb` | 67.264 | `a45f97a9660e184f559457b8964c132332ac2f17c045083a63377670ff33cafa` |
| `1223259` | `kaggle_submission/v23b_submission.ipynb` | 75.971 | `4a2a0293439b44c518139e2e444e455c6a21b568d2cca289f53dfa49c1ffd7c3` |
| `main` | `kaggle_submission/v23c/A.ipynb` | 86.601 | `5bc25e01178105ea6bf28f8c4229785af083080090899c6a63f260f0d4421890` |
| `main` | `kaggle_submission/v23c/AD.ipynb` | 86.877 | `6570a2eb1784dc376991a1f532ab59c6ef6143a826a1e00cfeeea0f952b0bcb7` |
| `main` | `kaggle_submission/v23c/ADB.ipynb` | 93.691 | `5ab7dd6b2da16b9904a81f4c624bbd8c8586a9094908461cea92ac61e1ee1ccc` |
| `main` | `kaggle_submission/v23c/AM.ipynb` | 78.503 | `83ebf3cb13cba2ed55f6990425ba124ba07a8987327f302d80cec954c1acc648` |
| `main` | `kaggle_submission/v23c/B.ipynb` | 78.733 | `8bfd50ee4843439f9f5305f6c99201ecb70f12bb96ed874d7b484ccc5c93cb11` |
| `main` | `kaggle_submission/v23c/C.ipynb` | 81.660 | `6958f1a7b78ac7585220e0614a179662b3b1ef04ffba0c60dda66603f7cb1c49` |
| `main` | `kaggle_submission/v23c/D1.ipynb` | 78.301 | `201fcd8878a0a09d92b916bfb206d917d721c4f65cc68d49f087ded462b6f74f` |
| `main` | `kaggle_submission/v23c/E.ipynb` | 76.390 | `7662838e7dfe4556ac84ed54d30ecdaedcd7822ee48939820e89d9b846a23670` |
| `main` | `kaggle_submission/v23c/F_baseline.ipynb` | 55.962 | `84bc11ba809a748c5c57e4d02887bafab98a000b6b5a54d32bf9cd51aee6fdd1` |
| `main` | `kaggle_submission/v23c/G.ipynb` | 79.210 | `74d5bc7344ba5100330f2e21f35d0fb86d8f9328fa9d7483347746593a5bc3c5` |
| `main` | `kaggle_submission/v23c/H.ipynb` | 76.966 | `e268130fbf579312c10e227295bba6bb192603f5f83995b13e18d4349379c242` |
| `W01` | `kaggle_submission/v23c_t6_g01_02.ipynb` | 64.598 | `e6241d2c6ca2001b1e15ef0dba3fd113cc3a02d3acda4561f64afe924c207e0e` |
| `dc450bb` | `kaggle_submission/v23c_t13_n2.ipynb` | 70.759 | `31d7d5368c289421277ccd058594b9478e4c6cc6caf24da5fff3ac3b98188514` |
| `db53c1a` | `kaggle_submission/v23d_h2_locked.ipynb` | 77.081 | `229ad7afcffc78a43970323f9d93d8ddb4bde869d90e09a22272bfec6669d59a` |
| `W01` | `kaggle_submission/v23d_t6_warm_t10_cold.ipynb` | 69.183 | `c2c49747a9ed9e2a3117d0df3a4f6264e1633b79ee51d721a2ab21b82ddf4834` |
| `1223259` | `kaggle_submission/v24_submission.ipynb` | 75.968 | `ada63d16fc512cb831c781c4f55e8ef19de435bf5d68e72e2c02ae42388c4a48` |
| `main` | `notebooks/dev14/v23c_dev14_1.ipynb` | 246.176 | `35204430cb331a2cd8ab75f0ade885f6e51277cc8edf4c01056052922fcc43a0` |
| `main` | `notebooks/dev14/v23c_dev14_2.ipynb` | 246.175 | `f256fb6156b289cb41f129ff3437930e7476f4323e2259b00135d30099c6852c` |
| `main` | `notebooks/dev14/v23c_dev14_3.ipynb` | 246.172 | `afff21e12888d3964bc80532a00cee991f1f5be2e0270fa9404309c85378f9f2` |
| `main` | `notebooks/dev14/v23c_dev14_4.ipynb` | 246.176 | `04ab0d86115cbb9021bf3b0ab15e3bc8114fc2eaa0e59f70cbb5efd51718452c` |
| `main` | `notebooks/dev14/v23c_dev14_5.ipynb` | 246.174 | `d1fcbe9c2c1608b10593088706f356b183641824bcf4f3624c0a15dfb0647463` |
| `main` | `notebooks/dev14/v23c_dev14_6.ipynb` | 246.178 | `48cf05a52b955736491d049dca21490569631214263fee017c2074a567eccd3f` |
| `main` | `notebooks/dev14/v23c_dev14_7.ipynb` | 246.174 | `2ccf940f27b450eb8ce51487b3f0d17d9306d2977197a36409f1c5b4b6ce2c3e` |
| `cf91502` | `notebooks/t6_v20_kaggle.ipynb` | 14.540 | `64bef40927b7ef18c8de224217fc1a9bf80ffa5be4a97bcfa9b481982129771c` |
| `29050d6` | `notebooks/t8_weekend_flush_kaggle.ipynb` | 5.933 | `f26c604070b8dc3402b632430c85acd2c20f42514fd8b312ee41d361e350e5eb` |
| `15e4c62` | `notebooks/t9_k1.ipynb` | 4.882 | `0c1121a04e8b0acd0d150d6afc4d4c198605df9fcd8b812ce52042f00c3b3132` |
| `db53c1a` | `notebooks/t10_cold.ipynb` | 7.609 | `9374e47b3c63a2af820449ac5a3261f2e8010e2ed0e11d2082572783d3b06984` |
| `db53c1a` | `notebooks/t10_k2p1.ipynb` | 7.959 | `0c4b3742767e842b1aca738a3e79c2f713138893a6108fc2a4c4636555fc4a1d` |
| `db53c1a` | `notebooks/t10_k2p1h.ipynb` | 7.649 | `973b04faa5e6b741e05e72f1eab03daddb7ba932f7e316fb4a4dcb8b4d3045f8` |
| `db53c1a` | `notebooks/t10_k2p2.ipynb` | 7.643 | `f307621980f3094e63dc21845b2a0a704110603d82c0173b52a8c5bc438211ac` |
| `db53c1a` | `notebooks/t10_k2p2t11.ipynb` | 7.676 | `d4628118a0606a7ea01b2471b4ebe98200d90ad0c9c6d2f8d8b9c1e0e50064f0` |
| `db53c1a` | `notebooks/t10_warm.ipynb` | 7.607 | `7cdd1906552b372c4cd83cc34ecc9b21c5a573d5c6ae84c57b94cb480ec4bab5` |
| `05769d6` | `notebooks/t11_74112_1p5k.ipynb` | 786.280 | `ff6f177b4e8cfd16856937046d88a8fe6a390a3530b9cbdb3a9d364fb9c2c09d` |
| `05769d6` | `notebooks/t11_74112_2k.ipynb` | 786.298 | `ab3fe6b1badbe803c33fcc9e427de81d5d6a079c2a0ef91102ee57788f7b0416` |
| `05769d6` | `notebooks/t11_74112_v6.ipynb` | 785.914 | `79a1442d217c02f8395ef8ec00c199b0cd631a2cd53b5ae66d5ed7af2043400d` |
| `10416bc` | `notebooks/t11_lookahead.ipynb` | 6.315 | `de4de215717f0fa9c8d752b755f20d472b5f001e4f51946da33fed11a45d97a4` |
| `05769d6` | `notebooks/t11_occupancy_1k.ipynb` | 790.411 | `452f848b1988768206ecd54166c262589ae05805e65b502469914081f9679c73` |
| `05769d6` | `notebooks/t11_occupancy_1p5k.ipynb` | 790.523 | `9fa204fb77feb15051d79199d194501bbcedb538dd3f8a45f77ffa86263fbf50` |
| `05769d6` | `notebooks/t11_occupancy_kaggle.ipynb` | 788.510 | `960a77725775e72093f915caac3171eed8fd2f6152ed34a57f4873f27ecd5738` |
| `05769d6` | `notebooks/t11_recovery_v6-t11.ipynb` | 830.892 | `6f9952dcbeffc6589d217db4816febd78fbf671a74c52d3c91ee4241f455c1e1` |
| `05769d6` | `notebooks/t11_recovery_v6.ipynb` | 830.864 | `332200027b334afc4828c12ed3cfa5958f678675a32b4dad418bef52ce70afff` |
| `05769d6` | `notebooks/t11_recovery_v23a.ipynb` | 832.834 | `20686c6e989cb4735fca539edd03b273cb0790ed3fc6522ea68e0a934bd0bb8f` |
| `dc450bb` | `notebooks/t13_k1.ipynb` | 4.894 | `18b72d0e0f0ce52162bc1f2f24c65f759a24d18b13baf192c2c1c29d32876ee4` |
| `W01` | `notebooks/t14_1_lead_cpu.ipynb` | 820.990 | `a78f731987773abd9c69ff7c41701e5d488a5b2c4a70ab61ee887209423ad416` |
| `W01` | `notebooks/t14_2_counterfactual_cpu.ipynb` | 819.015 | `b0996b7664163be1a41a1a845ba432f6182eacdf5b8a363e88f8b687f519064a` |
| `W01` | `notebooks/t14_k1.ipynb` | 820.831 | `316aa5f52d25b60507c51e1cf7e15ba50d2bcd4d23f4afad9d492374a04200b7` |
| `main` | `notebooks/v23c_frost.ipynb` | 70.713 | `cd23a36208a38db52d8f32b73ef522b4efe44e34a218e0766af5fafcb68170c0` |
| `main` | `notebooks/v23c_heating.ipynb` | 73.836 | `b9703242a2a047437bf483072a61ff3fd1579e45c4791f2220127530d2cc61b7` |
| `main` | `notebooks/v23c_lead.ipynb` | 65.337 | `b66bf0873947cdb61a3ccf9698886495fb623b5fcf81a632d42aa27ec4938158` |
| `main` | `notebooks/v23c_margin.ipynb` | 75.304 | `3f112c5a55450911952ea99fb32fcb2a70eb141120230fb478cb60d7f70f59d7` |
| `W01` | `notebooks/v23c_minneapolis/v23c_minneapolis.ipynb` | 415.393 | `284b97da2b42eac24c3345a8e025ea019d1b1f029f928db3e9929ff59781436e` |
| `main` | `notebooks/v23c_oat.ipynb` | 69.125 | `187648745045d455c94c0984e75e321f1cac98cbf157d03568a70e15a5bb6b48` |
| `main` | `notebooks/v23c_p0_1015.ipynb` | 75.194 | `8c81243dae2a712042cf3954a8a01df994406ed7a928b205c134d96c7bbef447` |
| `main` | `notebooks/v23c_risk.ipynb` | 60.821 | `8649ebc0062a90aebe1d5b7cf024d76421f867066071ec281e18f52d243beba0` |
| `main` | `notebooks/v23c_rls.ipynb` | 75.678 | `954e81065eb540dddfd542108a9400298cd071d04e007f337ca8c01d4e6901b6` |
| `main` | `notebooks/v23c_seeds.ipynb` | 70.215 | `7618dfb6721acb64aaed827ccd452458c6b81e45c2f71cf44b0618d35fded5ba` |
| `main` | `notebooks/v23c_t6/A_lead.ipynb` | 66.203 | `b2f8b5039408323956bea8e760328526d352f324956bc2235cf04cfd2c234714` |
| `main` | `notebooks/v23c_t6/B_risk.ipynb` | 61.357 | `e23537820f255cf0c71147d5a3608d31add2ff6a92ce7e2398ae2e97c4b566ee` |
| `main` | `notebooks/v23c_t6/C_rls.ipynb` | 75.599 | `aa0acf2be343a5c72122c0f0fb30030f7548e41b6ed692426c49d2045069cc9f` |
| `main` | `notebooks/v23c_t6/D_margin.ipynb` | 75.409 | `1cff3c9ee2e6a8a80293e2c5b0fbd75da128c5882571f87d6efd70b5fc82a51b` |
| `main` | `notebooks/v23c_t6/E_frost.ipynb` | 70.713 | `cd23a36208a38db52d8f32b73ef522b4efe44e34a218e0766af5fafcb68170c0` |
| `main` | `notebooks/v23c_t6/F_seeds.ipynb` | 70.215 | `7618dfb6721acb64aaed827ccd452458c6b81e45c2f71cf44b0618d35fded5ba` |
| `main` | `notebooks/v23c_t6/G_heating.ipynb` | 73.836 | `b9703242a2a047437bf483072a61ff3fd1579e45c4791f2220127530d2cc61b7` |
| `main` | `notebooks/v23c_t6/H_oat.ipynb` | 69.125 | `187648745045d455c94c0984e75e321f1cac98cbf157d03568a70e15a5bb6b48` |
| `W10` | `research/t12/t12_abcd_cpu.ipynb` | 826.427 | `dfe77d43962f94826019cd5e4977025753e342aa6c640445973d87575531ceef` |
| `W10` | `research/t12/t12_buoc1_cpu.ipynb` | 889.836 | `6c92b3fcbe00eb5e9b74bfabad256c36d164ad9dbddfbfb7c0a6a3e86a0e23fb` |
| `W10` | `research/t12/t12_minneapolis_cpu.ipynb` | 804.273 | `3f7b578b7a65348b8659ed10af750010b063565f4dade42e64dff3223a65fafa` |
| `W10` | `research/t12/t12_p0_cpu.ipynb` | 807.933 | `200542e5e9cafedf3cbb7c0fc172725158d298365528f75d8f5017c7f2661d74` |
| `W10` | `research/t12/t12_p1_cpu.ipynb` | 811.081 | `3ba2e24229da1d7d02a46c30285d3ac8902842a407cddad0ac0c9dfc1cbf367c` |
| `W25` | `run_heating/upload/v23c_heating.ipynb` | 73.836 | `b9703242a2a047437bf483072a61ff3fd1579e45c4791f2220127530d2cc61b7` |
| `1bc89cd` | `t15/kaggle/recovery/t15.ipynb` | 889.079 | `b23322e55927ff5569d69c3b543b5ec3bcd844bf5d05b3092d3cd031adfeb207` |
| `1bc89cd` | `t15/kaggle/smoke/t15.ipynb` | 881.212 | `1cb78b8fb33515adb4515b362df37d535118048e68a9203847f723230904fd1d` |
| `1bc89cd` | `t15/references/t11_v23a_1p5k.ipynb` | 82.541 | `31cc6f74dfa2c109e6efbd41f8773ef6e33b55c96f6ce5a83c5229f59a6f44af` |
| `ac339b3` | `Tham_khao/smart-buildings-hot-loop-full-nov14.ipynb` | 140.996 | `8bf2527c1c15139bfd92c3f76e0604714796b11f3f76c6340f4294695849c6bb` |
| `W01` | `Tham_khao/transferpolicy-notebook.ipynb` | 3.790 | `786545a08be78ce7e9f60110297fc345a91fe1a39c8eedd4058b5444913629c5` |
| `W01` | `Tham_khao/yes-rl-can-run-a-building-residual-ppo.ipynb` | 936.836 | `cc4962e67a5ced0e8a18c05a9c837e6cb0da21264da6b803c69c637b32b61186` |

</details>
