# R7.3 — Chuẩn bị pilot residual PPO

Đã khóa cấu hình tổng 100.000 transition cho ba seed 11, 23 và 47, lần lượt 33.334/33.333/33.333. Trainer chỉ lấy kịch bản train từ receipt D2 có checksum. Lệnh train kiểm receipt zero residual PASS đủ hai topology, 8.640 bước mỗi ca và đúng hash controller nền.

PPO lấy mẫu Gaussian trong không gian latent, sau đó dùng tanh để kẹp residual. Actor dùng tỷ lệ xác suất Gaussian cho cùng latent sample vì phần Jacobian tanh triệt tiêu trong tỷ lệ. Critic dùng feature gộp, GAE có bootstrap ở ranh giới minibatch và cắt khi simulator kết thúc episode. Checkpoint lưu trọng số, Adam, RNG và số transition đã xác nhận ở từng episode.

Bốn test đạt: gradient giải tích so với sai phân hữu hạn, GAE và NaN guard, khôi phục checkpoint sinh update giống nhau, giới hạn ngân sách và rollout tái lập trên env nhỏ. Pilot chưa chạy trên simulator. Kết quả D3/D4 và quyết định R7 vẫn còn chờ.

- [Cấu hình pilot](../../../configs/research_iteration_2/r7-ppo-pilot.yaml)
- [Trainer](../../../research/rl/train_residual_ppo.py)
