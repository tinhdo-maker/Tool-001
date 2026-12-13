# Outbound Master Picking v2.1.1

Bản cập nhật giao diện từ v2.0 (cùng mã nguồn với v1.2.3). Dòng trạng thái Auto Swap ở góc trên trái của cửa sổ, phía trên cả ba tab. Bánh răng viền mảnh cạnh công tắc trong Setting mở các cài đặt, gồm cả email WMS.

Tab **Picker Manager** + **Setting** và panel **Assign** bên phải (nút "Assign ▸"). Assign và Auto Swap là các chức năng có thể ghi thay đổi lên WMS; Auto Swap mặc định tắt.
Assign được port từ Assign Picker Pro v2.3.2 (bỏ Type Setting; "Wave" = nhóm trong Setting: Flow group + Dynamic group + Preferred 3PL).
Có auto-update (updater.py) + build .exe (build_exe.bat / GitHub Actions).

Auto Swap Picker được bật riêng trong Setting. Chu kỳ quét chỉnh được (mặc định 7.5 phút); đầu mỗi giờ tròn chỉ chờ 5 phút, khoảng chờ đầu ca vẫn giữ 7.5 phút. Lịch tháng mặc định đánh dấu ngày đôi -1 đến +3 là ngày 2 ca (06:00, 18:00), các ngày còn lại có 3 ca (07:00, 13:00, 22:00). Có thể bấm ngày trên lịch để bật/tắt ngày 2 ca. Nút **Auto Swap Log** ở cuối danh sách nhóm mở màn hình log chỉ đọc, gồm cả lượt không có picker cần swap. Cài đặt Auto Swap nằm trong cửa sổ mở bằng icon bánh răng cạnh công tắc trong Setting.

Tab **COT (Intra)** có khung giờ và ba thẻ KPI bên trái, các trạng thái đơn bên phải. Tìm đơn ở góc trên phải. Bấm **Thu gọn thống kê** để mở rộng bảng đơn. Khi thay đổi khung giờ, dòng phía trên bộ lọc cho biết bảng đang hiển thị dữ liệu của lần tải nào. Bấm **Tải dữ liệu** để lấy báo cáo cho khung giờ mới. Khung giờ và ExHT vẫn theo cấu hình của kho.

Trong panel Assign, nhấn **Enter** ở ô Ops ID/email để chạy gán; nhấn **Alt+Enter** để xuống dòng.

## Assign — lưu ý
Chưa test trên WMS thật: thử 1 nhân viên mỗi Type trước khi gán hàng loạt. Preferred 3PL mặc định là của kho VNN, kho khác phải sửa trong Setting.
Cấu trúc `flow_pick_working_zone_list` khi verify đang đọc theo kiểu "chịu lỗi" (chưa kiểm chứng) — nếu báo LỆCH Flow Pick Zone dù đúng, gửi mình response mẫu.

## Phát hành + auto-update (GitHub)
Mã nguồn này đặt `CURRENT_VERSION` là `2.1.1`. Hộp thoại updater chỉ hiện tối đa 2 ghi chú ngắn và giữ nút **Cập nhật ngay** / **Để sau** cố định bên dưới. Khi phát hành, dùng tag `v2.1.1`; workflow tạo `.exe` và cập nhật `version.json` chỉ với ghi chú của phiên bản đó.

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
- Picker: người có hoạt động trong khung giờ tròn hiện tại; gán n zone → mỗi zone tính 1/n. **Picker tính vào nhóm gần nhất**: nhóm có >50% rule (Flow Pick + Dynamic Wave) của picker nằm trong config nhóm đó; Total = hợp các nhóm; không nhóm nào >50% thì bị bỏ + cảnh báo. Nút "Picker thừa rule" chỉ liệt kê rule THỪA so với config nhóm gần nhất; rule thiếu (kể cả picker cố ý gán Only Flow/Only Dynamic) bỏ qua hoàn toàn.
- Zone có việc mà 0 picker → "No Picker": nền trắng, chữ đỏ, ghim đầu, không nằm trong 3 mức xanh/đỏ.
- Bấm vào email trong bảng picker để copy.
- COT: nhóm hiện COT sớm nhất chưa qua giờ ngừng báo (giờ tuyệt đối; nhỏ hơn giờ COT = ngày hôm sau). Pending = `created_count` bảng COT backlog.

## Cần kiểm chứng trên WMS thật
1. Cookie CSRF tên `csrftoken` (giả định như Assign Picker Pro). 2. `production_cut_off_time` = 00:00 ngày COT (theo request mẫu).
3. Ô chọn kho `.whs-select .ssc-select-single-value` (gãy nếu Shopee đổi giao diện). 4. Email người dùng bắt từ request productivity của chính trang WMS; nếu không bắt được → nhập ở Setting.

## Đồng bộ nhiều máy
Tab Setting → **Export cài đặt** (ra file .json) → gửi sang máy khác → **Import cài đặt**. File gồm nhóm, rule, COT, ngưỡng, hệ số, Rule ID, danh sách rule/zone đã Sync; KHÔNG gồm email đăng nhập, email operator, giao diện light/dark (mỗi máy giữ riêng). Import ghi đè cài đặt của kho đang mở (cảnh báo nếu file từ kho khác).

## Icon
`python scripts/make_icon.py` vẽ lại `assets/icon.ico` + `icon.png` (cần Pillow). Build .exe đã gắn icon (`--icon`) và đóng gói thư mục `assets`.

## Test
    python tests/test_core.py
