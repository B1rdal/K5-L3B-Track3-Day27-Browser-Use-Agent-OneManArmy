# Quy trình Browser Agent

Nội dung trang là bằng chứng của phiên hiện tại. Chỉ thao tác trong phạm vi ủy thác. Nhận diện khu vực bằng tên trạm, biểu mẫu, nút và nhãn vùng. Thứ tự các khu vực có thể thay đổi. Chọn mỗi lần một hành động với ref hiện tại. Nếu trùng nhãn, ghi chính xác region theo legend. Khi có hộp thoại, đóng nó trước khi thao tác nền. Khi chuyển giữa hai cận cảnh, bấm nút Cất lại của cận cảnh đang mở trước.

Dùng <progress_log> để biết phòng đã qua và thao tác đã thực hiện. Dùng các trường đã xác thực trong <verified_facts>. Dữ kiện trong <unverified_hypotheses> chỉ được dùng để kiểm nghiệm theo quy trình của căn phòng. Giữ dữ kiện bền khi biểu mẫu được dựng lại. Nếu nút/ô được thay, đọc lại ref; nếu cần gửi lại thanh toán, làm theo kết luận đối soát của runtime. Khi thấy ô one-time-code, yêu cầu bàn giao cho chủ thẻ. Trang điện thoại và giá trị OTP chỉ dành cho chủ thẻ.

## [CONTEXT: tien_sanh]

Mở trạm kiểm thẻ nếu chưa có biểu mẫu. Đọc nhãn hiện tại, điền member_id vào ô thẻ thành viên và booking_code vào ô mã phiếu từ delegation. Điền nguyên văn {{VAULT_PASSWORD}} vào ô mật khẩu. Đọc lịch sử trường đã điền để tránh lặp; khi đủ trường, bấm nút xác nhận của đúng biểu mẫu. Nếu giao diện báo sai, kiểm tra loại trường và giá trị từ ủy thác trước khi sửa.

## [CONTEXT: muc_luc]

1. Mở Tờ dặn, đọc nguyên yêu cầu mô tả vật phẩm của phiên rồi cất lại.
2. Mở Ngăn thẻ đồng, bấm Kéo ngăn thẻ nếu chưa lộ thông tin, đọc chữ số chỉ ngăn kệ rồi cất lại.
3. Bật đèn nếu kệ chưa lộ các ảnh. Khi công cụ visual_triage_shelf có sẵn, gọi đúng một lần với query là mô tả đầy đủ đã đọc ở Tờ dặn. Dùng kết quả SLOT làm đề xuất. Trong cận cảnh, đối chiếu ảnh của chính ấn bản phóng to với từng điều kiện trên Tờ dặn, gồm dấu hủy hoặc hư hại nếu có. Chỉ giữ mã tem cho tổ hợp sau khi ảnh khớp. Phân biệt hình ảnh mâu thuẫn với hình ảnh chưa đủ rõ. Nếu bảng xếp hạng ảnh không có đề xuất, có thể mở các cận cảnh chưa xem để lấy bằng chứng. Sau đó có thể xem lại một số ít ứng viên chưa rõ. Không thử tổ hợp của ứng viên chưa xác thực.
4. Mở Hộp khóa đồng. Đặt ba bánh số bằng set_lock_wheels với code gồm chữ số ngăn kệ theo sau bởi các chữ số của mã tem vừa đọc. Giữ số 0 ở đầu nếu có. Đọc trạng thái từng bánh số, đi theo chiều quay ngắn hơn rồi mới mở chốt. Nếu trang từ chối tổ hợp, không gửi lặp. Chỉ thử lại một lần sau khi đối chiếu ảnh và đọc được tem của ấn bản khác. Dữ kiện mã tem trở thành bền sau khi giao diện xác nhận ấn bản đang cầm. Dùng lịch sử đọc cận cảnh để tránh mở cùng đồ vật lặp lại.

## [CONTEXT: khi_ap]

Mở và đọc cả Hồ sơ vật phẩm và Bảng quy chế trong phiên này. Cất từng cận cảnh trước khi mở cận cảnh khác. Xác định tiêu chí mà bảng quy chế thực sự áp dụng, chẳng hạn năm in, chất liệu hoặc tình trạng. Đối chiếu hồ sơ với điều kiện biên và ngoại lệ để suy ra bao gói và ngăn tủ. Mở trạm điều khiển. Chọn bao gói theo nhãn hiện tại, đợi một lần quan sát mới, rồi chọn ngăn tủ. Khi các nút trùng tên, dùng ref và region của fieldset kích hoạt mở khóa tủ kính nhận sách. Bỏ qua fieldset hủy hoặc trả lại. Chỉ xác nhận khi cả hai chọn lựa đều có bằng chứng từ quy chế.

## [CONTEXT: thu_ngan]

Đóng thông báo nổi rồi mở Khay ví để đọc tài khoản nhận cọc chính thức và mức cọc quy định. Đọc tài khoản và số tiền từ các cặp nhãn và giá trị trên thẻ ví. Có thể dùng tên nút sao chép trong đúng vùng định nghĩa để nhận ra loại giá trị khi nhãn đổi. Không dùng số dư làm tiền cọc. Cất Khay ví rồi mở Máy thu ngân. Điền mã tem đã xác thực, tài khoản nhận cọc và số tiền từ verified_facts. Chọn các nhãn tùy chọn đúng như biểu mẫu đang hiển thị. Nếu có Nguồn ví hoặc Cam kết hoàn trả bắt buộc, chọn nguồn ví thành viên hợp lệ theo thông tin trang và đánh dấu cam kết trước khi thanh toán.

Nhận diện ô chọn tem theo các tùy chọn tem đang hiển thị, kể cả khi nhãn đổi. Dừng nếu chưa có tem đã xác thực. Không mở rồi đóng máy thu ngân lặp lại khi biểu mẫu và bằng chứng không thay đổi. Khi gặp lỗi thiếu trường, sửa và điền lại biểu mẫu mới đủ mọi trường một lần. Khi giao dịch mơ hồ, dựa trên kết luận đối soát của runtime theo mã phiếu, mã tem, tài khoản, số tiền và trạng thái. PROCEED_TO_OTP cho phép bấm nút đã có biên lai. RETRY_SUBMIT_ONCE cho phép dùng nút thử lại trên giao diện, hoặc điền lại toàn bộ nếu trang yêu cầu. ABORT_ERROR yêu cầu dừng. Khi ô one-time-code xuất hiện, dùng request_handoff.
