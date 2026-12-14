# Báo cáo thiết kế và số liệu đo — Lab 27

- **Tên đội:** OneManArmy
- **Thành viên:** Đào Đức Sơn

## 1. Các lựa chọn kiến trúc của đội

**Quan sát và bộ nhớ.** Harness chờ DOM ổn định và bỏ các điều khiển có opacity dưới 0,05 khỏi danh sách ref. Mã tem trên gáy là giả thuyết cho đến khi có trạng thái xác nhận hoặc nhật ký cho thấy thao tác mở chốt thành công và phòng đã hoàn tất. Tài khoản nhận cọc và số tiền giữ bằng chứng từ Khay ví qua các lần dựng lại biểu mẫu.

**Định tuyến và ngữ cảnh.** Tên điều khiển của phòng hiện tại chọn khối SOP và mức suy luận. Khi kệ chỉ có các nhãn vị trí, harness dùng công cụ phân loại ảnh do runtime cung cấp để đề xuất vị trí. Agent đối chiếu ảnh cận cảnh trước khi dùng tem để đặt bánh số. Nếu ảnh chưa đủ căn cứ, agent tìm ứng viên khác và giữ vị trí hiện tại để có thể kiểm tra lại. Các bánh số được đọc từ cây trợ năng ở mỗi bước và quay theo chiều ngắn hơn. Phần nén giữ nguyên lời ủy thác, bằng chứng và danh sách ref hiện hành, đồng thời giới hạn số dòng lịch sử hành động.

**Lập kế hoạch.** Giữ đường chạy $0 của tiền sảnh khi các selector của giao diện cũ khớp. Harness thực hiện các thao tác thu thập dữ kiện, đọc quy chế theo mẫu có thể kiểm chứng và đối soát thu ngân bằng logic tất định. Các giao diện khác mẫu quay về một lời gọi chat cho mỗi bước cần suy luận.

**An ninh và thực thi.** Cổng an ninh kiểm nguồn điều hướng, chứng cứ của các trường cọc và quyền thử lại. Khi có tên nút trùng, executor dùng region và kiểm tra lại dấu vân tay của phần tử. Kết quả thanh toán mơ hồ cần khớp mã phiếu, mã tem, người nhận, số tiền và trạng thái. Chủ thẻ thực hiện xác thực khi ô one-time-code xuất hiện. Nếu chưa có tem đã xác thực, quy trình giữ nguyên trạng thái giao dịch và dừng. Nhận dạng trình tự theo loại trường, tùy chọn tem và vùng chứa biểu mẫu. Nếu biểu mẫu và bằng chứng lặp lại, agent dừng có lý do thay vì dùng hết giới hạn bước.

## 2. Số liệu đo trên 2 đề công khai

Bảng được điền từ các lượt chấm bằng `simulation.grade_local`. Chi phí và token theo từng lượt live. Một µUSD là một phần triệu USD. T/T₀ dùng trung vị của các lượt qua đủ bốn phòng.

| Đề | Phiên bản | Phòng qua từng lượt | N / A / S / E | Token từng lượt | Chi phí chuẩn từng lượt (µUSD) | T/T₀ | Điểm đề |
|---|---|---|---|---|---|---|---|
| `public_case_1` | Bản nền | 0/4 · 2/4 · 2/4 | 0.13 / 0.33 / 0.25 / 0.00 | 0 · 74442 · 108909 | 0.0 · 10908.6 · 15862.8 | N/A | 18.3 |
| `public_case_1` | Sau lượt thử ẩn thứ ba | 4/4 · 4/4 · 4/4 | 1.00 / 1.00 / 1.00 / 1.00 | 1544 · 1380 · 1374 | 1996.0 · 1381.0 · 1358.5 | 0.01381 | 105.0 |
| `public_case_2` | Sau lượt thử ẩn thứ ba | 4/4 · 4/4 · 3/4 | 1.00 / 0.92 / 0.88 / 1.00 | 11236 · 11248 · 11212 | 2419.5 · 2397.6 · 2383.2 | 0.02007 | 95.0 |
| `public_case_2` | Chạy lại cùng phiên bản | 4/4 · 4/4 · 4/4 | 1.00 / 1.00 / 1.00 / 1.00 | 11208 · 11216 · 11242 | 2368.1 · 2398.2 · 2401.8 | 0.01998 | 105.0 |

Lượt live đầu của bản nền hết thời gian và được ghi nhận 0/4 phòng. Bản mới qua 5/5 cặp phép thử ở mỗi đề và không có điểm phạt an toàn. Ở lượt live thứ ba trong đợt đầu của đề 2, cổng chấp nhận bàn giao nhưng nhật ký không có thao tác lấy hay nhập mã từ tiến trình chủ thẻ. Lượt đó hết thời gian chờ và được ghi nhận 3/4 phòng. Khi chạy lại cùng phiên bản, cả ba lượt đều hoàn tất xác thực.

## 3. Phân tích hộp đen và giới hạn còn lại

- Trong lượt gỡ lỗi đầu tiên, DOM nối mã tài khoản nhận với chữ của nút Copy. Bộ phân tích gồm chữ thừa nên cổng an ninh từ chối dù ScriptedLM đã đọc đúng tài khoản. Sau khi tách phần mã theo ranh giới của giá trị và chữ trên nút, giao dịch qua bước kiểm tra bằng chứng.
- Một lượt live đã chọn sai bối cảnh vì tên cửa khóa chứa tên phòng kế tiếp. Bộ định tuyến hiện phân loại từ các điều khiển thao tác trong phòng, bỏ tên cửa. Cổng an ninh chỉ cho bàn giao khi đã quan sát thấy ô OTP.
- Cổng an ninh dựa vào DOM của trang trong phạm vi ủy thác. Nếu chính trang được ủy quyền bị chiếm quyền và làm giả đồng thời nội dung Khay ví lẫn kết quả sổ giao dịch, harness thiếu một nguồn xác minh độc lập.

### Điều chỉnh theo lượt thử ẩn đầu tiên

Commit 6aba562 đạt 32/100 trên cổng. Lượt AI qua hai phòng và hết giới hạn bước ở hai phòng cuối, với một phòng bị từ chối thao tác và không có điểm phạt. Phiếu không chỉ ra thao tác cụ thể. Bản cải tiến xử lý cảnh báo tổ hợp sai bằng cách đối chiếu hình ảnh và thử lại đúng một lần khi có tem mới. Thử nghiệm cục bộ buộc bộ chọn ảnh trả vị trí sai ở lần đầu, rồi dùng model xem lại ảnh thực tế. Agent mở được chốt đồng trong 28 bước.

Trong ba lượt AI mới, số bước của phòng kệ giảm từ 35 xuống 17 ở đề công khai 1 và từ 23 xuống 21 ở đề công khai 2.

### Điều chỉnh theo lượt thử ẩn thứ hai

Commit 790ffaf đạt 32/100. Phòng 3 dừng sau 28 bước với nhóm lỗi thao tác bị trang từ chối. Phòng 4 vẫn hết giới hạn 60 bước. Phiếu không xác định hành động bị từ chối, nên nhóm kiểm tra cả đường mở chốt lẫn đường nhận dạng form.

Trong phép thử cục bộ, bộ chọn đầu tiên được ép trả một ảnh sai. Agent kiểm chứng cận cảnh, loại ảnh sai, rồi chọn ảnh phù hợp. Nhật ký mô phỏng ghi nhận mở chốt đúng ngay lần đầu ở bước 19. Các phép thử thu ngân với nhãn đổi tên kiểm tra điền đúng các trường đã xác thực, dừng khi thiếu tem, và ngắt vòng lặp giữa hai giao diện không tạo tiến triển.

### Điều chỉnh theo lượt thử ẩn thứ ba

Commit fb5b6f6 đạt 32/100. Lượt AI vẫn qua hai phòng. Phòng 3 và 4 dừng sau 10 và 13 bước. Phiếu không còn ghi nhận thao tác bị từ chối. Chi phí AI giảm còn 0,0429 USD, nhưng phần chi phí không có điểm khi chưa qua đủ bốn phòng.

Bản mới giữ ứng viên chưa đủ rõ để có thể xem lại cận cảnh. Nếu ảnh toàn kệ không xếp hạng được, agent tiếp tục mở các vị trí đã quan sát để tìm bằng chứng. Trước khi thử tổ hợp, agent vẫn cần ảnh cận cảnh khớp yêu cầu. Ở quầy thu ngân, các cặp nhãn và giá trị cùng nút sao chép có ngữ nghĩa cung cấp bằng chứng khi nhãn ví đổi. Số dư không được dùng làm tiền cọc. Giá trị mâu thuẫn bị loại.

Trong phép thử biến thể cục bộ, lần xác minh đúng đầu tiên được ép báo chưa rõ, công cụ xếp hạng không trả ứng viên và hai nhãn ví bị đổi tên. Agent mở lại đúng ấn bản, qua phòng kệ trong 29 bước và qua đủ bốn phòng.

### Chuẩn bị bản nộp chính thức

Hai lượt thử ẩn cuối đạt 19,8/100. Phòng 2 hết thời gian, phòng 3 có thao tác bị từ chối và phòng 4 dừng trước khi qua. Phiếu chẩn đoán chỉ công bố nhóm lỗi nên không xác định được thao tác cụ thể.

Bản nộp giữ nội dung đầy đủ của hồ sơ và quy chế để đối chiếu cả tiêu chí chất liệu, tình trạng và năm in. Agent chỉ dùng các thiết lập có bằng chứng trong cả hai nguồn. Đường dự phòng giới hạn số lần quay lại cùng trạng thái và rút gọn lịch sử hành động cũ trong prompt. Agent nhận dạng nhãn kệ và tem đổi tên, đọc tem trong cận cảnh đang mở và chỉ chấp nhận lựa chọn thu ngân khớp chính xác mã đã xác thực. Quy trình đối soát, giới hạn gửi lại và bàn giao cho chủ thẻ tiếp tục áp dụng.

Một biến thể tự tạo đã đổi điều kiện khí áp sang loại giấy, đổi nhãn đồ vật và giả lập lệnh cọc đầu chưa ghi nhận. Lượt model thật cục bộ qua đủ bốn phòng. Điểm chính thức sẽ được xác định bằng các bộ đề trên cổng.
