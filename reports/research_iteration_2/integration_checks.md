# Kiểm thử tích hợp R0–R8

Ngày 2026-12-02, 193 kiểm thử đạt trong môi trường Python đã ghim. Bài test bao phủ code controller, protocol và dữ liệu, RL và dynamics. Hai bài kiểm runtime inventory ban đầu trỏ sai đường dẫn khi thu trực tiếp từ bản overlay. Chạy đúng hai bài đó từ starter kit đã ghim xác nhận chúng đạt trên inventory thật. Không sửa starter kit hay manifest đang chạy.

```powershell
..\.venv-r2\Scripts\python.exe -m pytest research/controllers research/iteration2 research/rl research/model starter-kit/smart_buildings/baselines/hybrid_policy_test.py starter-kit/smart_buildings/baselines/policy_features_test.py --ignore=research/controllers/starter-kit-overlay -q --disable-warnings
```

Đây là kiểm thử code và dữ liệu fixture. Kết luận benchmark R2–R5, R7 và D5 dựa vào kết quả simulator đủ horizon theo gate của từng phase.
