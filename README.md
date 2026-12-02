# Outbound Master Picking v0.2.0

Tab **Picker Manager** + **Setting** (chỉ đọc) + panel **Assign** bên phải (nút "Assign ▸") — **phần duy nhất ghi lên WMS**, port từ
Assign Picker Pro v2.3.2 (bỏ Type Setting; "Wave" = nhóm trong Setting: Flow group + Dynamic group + Preferred 3PL).
Có auto-update (updater.py) + build .exe (build_exe.bat / GitHub Actions).

## Assign — lưu ý
Chưa test trên WMS thật: thử 1 nhân viên mỗi Type trước khi gán hàng loạt. Preferred 3PL mặc định là của kho VNN, kho khác phải sửa trong Setting.
Cấu trúc `flow_pick_working_zone_list` khi verify đang đọc theo kiểu "chịu lỗi" (chưa kiểm chứng) — nếu báo LỆCH Flow Pick Zone dù đúng, gửi mình response mẫu.

## Phát hành + auto-update (GitHub)
1. Repo > Settings > Actions > General > Workflow permissions = **Read and write**.
2. Sửa `omp/version.py` (CURRENT_VERSION) + `changelog.txt`, commit, rồi: `git tag vX.Y.Z && git push --tags`.
3. Actions tự build .exe -> publish Release -> ghi version.json (kèm SHA-256) lên main. App đang chạy sẽ hỏi cập nhật khi mở.

## Chạy thử (Windows, đã cài Chrome)
    pip install -r requirements.txt
    python main.py
Chrome do Playwright mở (profile riêng ở %APPDATA%\OutboundMasterPicking\chrome_profile) → đăng nhập WMS, chọn kho.
App tự nhận kho, nạp cài đặt của kho đó và làm mới mỗi 5 phút (nút "Làm mới ngay" để force). **Đừng đóng cửa sổ Chrome đó.**
Không cần `playwright install` vì dùng Chrome đã cài (channel="chrome").

## Lần đầu mỗi kho
Tab Setting → Sync danh sách rule (tự chạy lần đầu) → mỗi nhóm tick Flow group + Dynamic group (hiện tên rule, 1 rule chỉ thuộc 1 nhóm)
→ chỉnh COT / giờ ngừng báo / ngưỡng → Lưu & áp dụng.

## Quy tắc tính
- Dyn = số task `task_status=0`; task nhiều zone ("A2,A3") tính 1 task cho mỗi zone.
- Điểm zone = (Flow/hệ số + Dyn) / Picker. Đỏ = dư người (không đạt ngưỡng), xanh = đạt Flow/Picker ≥ X **hoặc** Dyn/Picker ≥ Y (đổi OR/AND ở Setting).
- Picker: người có hoạt động trong khung giờ tròn hiện tại; gán n zone → mỗi zone tính 1/n. Zone có việc mà 0 picker → "No Picker", ghim đầu.
- COT: nhóm hiện COT sớm nhất chưa qua giờ ngừng báo (giờ tuyệt đối; nhỏ hơn giờ COT = ngày hôm sau). Pending = `created_count` bảng COT backlog.

## Cần kiểm chứng trên WMS thật
1. Cookie CSRF tên `csrftoken` (giả định như Assign Picker Pro). 2. `production_cut_off_time` = 00:00 ngày COT (theo request mẫu).
3. Ô chọn kho `.whs-select .ssc-select-single-value` (gãy nếu Shopee đổi giao diện). 4. Email người dùng bắt từ request productivity của chính trang WMS; nếu không bắt được → nhập ở Setting.

## Test
    python tests/test_core.py
