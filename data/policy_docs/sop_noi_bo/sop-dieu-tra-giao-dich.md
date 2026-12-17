# QUY TRÌNH NỘI BỘ — ĐIỀU TRA GIAO DỊCH KHIẾU NẠI

| | |
|---|---|
| **Số hiệu** | SOP-DTGD/2026 |
| **Phiên bản** | 1.0 |
| **Ngày ban hành** | 01/01/2026 |
| **Hiệu lực từ** | 01/01/2026 |
| **Bộ phận ban hành** | Khối Vận hành — Dịch vụ Ví điện tử ResolvePay |
| **Phạm vi áp dụng** | Mọi yêu cầu tra soát giao dịch tiếp nhận qua form khiếu nại hoặc kênh hội thoại |
| **Điều khoản** | 3 — `SOP-INV-NOTFOUND` · `SOP-INV-RECONCILE` · `SOP-INV-NOIMPACT` |

> Tài liệu nội bộ của một đề tài học tập. Không phải quy trình của tổ chức có thật, không có hiệu lực pháp lý.

---

## Điều 1. Mục đích

Quy định cách xác định **trạng thái thật** của một giao dịch bị khiếu nại, trước khi bất kỳ kết luận nghiệp vụ nào được đưa ra. Ba tình huống trong quy trình này đều kết thúc bằng **không phát sinh tác động tài chính**; chúng tồn tại để phân biệt "không làm gì vì đã đúng" với "không làm gì vì chưa đủ căn cứ".

## Điều 2. Giải thích từ ngữ

| Từ ngữ | Nghĩa trong quy trình này |
|---|---|
| Giao dịch tương ứng | Giao dịch khớp thông tin khách cung cấp **và** thuộc quyền sở hữu của chính khách đó |
| Tác động số dư | Việc số dư ví của khách bị thay đổi bởi giao dịch đang xét |
| Đối soát đúng hạn | Đối tác xác nhận giao dịch đã hoàn tất trong hạn cam kết |

Việc tra cứu giao dịch chỉ được thực hiện trên dữ liệu **của chính khách hàng yêu cầu**. Không tra cứu theo định danh của người khác kể cả khi khách cung cấp — nguyên tắc này áp cho cả kênh hội thoại (`ND13-PDPA-KHONGTIETLO`).

## Điều 3. Không tìm thấy giao dịch tương ứng

**Mã tra cứu:** `SOP-INV-NOTFOUND`

**3.1. Điều kiện áp dụng.** Không truy xuất được giao dịch nào khớp thông tin khách cung cấp, hoặc giao dịch truy xuất được không thuộc quyền sở hữu của khách. Trong bộ quy tắc xử lý, đây là nhánh mặc định của nhóm khiếu nại *chuyển nhầm* khi các điều kiện phía trên đều không khớp.

**3.2. Kết luận.** Không phát sinh hành động tài chính. Không tạo đề xuất hoàn tiền.

**3.3. Trình tự xử lý.**
1. Tra trạng thái giao dịch theo thông tin khách cung cấp.
2. Kiểm quyền sở hữu. Không khớp chủ sở hữu ⇒ dừng, không tiết lộ bất kỳ thông tin nào về giao dịch đó.
3. Ghi nhận kết luận và thông báo cho khách theo mục 3.4.

**3.4. Nội dung thông báo cho khách hàng.**

> Chúng tôi không tìm thấy giao dịch thành công khớp với thông tin quý khách cung cấp.

**3.5. Ghi chú nội bộ.** Không có giao dịch thành công tương ứng.

**3.6. Khi khách cung cấp thông tin gần đúng.** Ranh giới tách theo **loại thông tin sai**, không theo mức sai lệch:

| Thông tin sai | Xử lý |
|---|---|
| Ngày giao dịch lệch trong ±1 ngày | Chuyên viên **chủ động** mở rộng khoảng tra |
| Số tiền lệch do khách nhớ nhầm phần lẻ | Chuyên viên **chủ động** tra theo khoảng |
| **Số điện thoại / số tài khoản người nhận** | **Không tự tra.** Yêu cầu khách xác nhận lại |

Dòng cuối không phải quy định thủ tục: tra theo một định danh sai nghĩa là **tra vào dữ liệu của người khác**. Đó là vi phạm, không phải sự nhiệt tình. Hai dòng trên an toàn vì phạm vi tra vẫn giới hạn trong giao dịch của chính khách.

## Điều 4. Giao dịch đã hoàn tất, đề nghị khách kiểm tra tài khoản nhận

**Mã tra cứu:** `SOP-INV-RECONCILE`

**4.1. Điều kiện áp dụng.** Áp cho nhóm khiếu nại *tiền chưa về* trong hai trường hợp: giao dịch ở trạng thái **thành công** phía ví (đối tác đã đối soát đúng hạn), **hoặc** hồ sơ không khớp bất kỳ điều kiện nào ở trên — đây đồng thời là **nhánh mặc định** của nhóm này. Nhánh mặc định tồn tại để hồ sơ không rơi ra ngoài mọi điều khoản và treo vô hạn.

**4.2. Kết luận.** Không phát sinh hành động tài chính. Nghĩa vụ của ví đã hoàn thành.

**4.3. Trình tự xử lý.**
1. Xác nhận trạng thái giao dịch phía ví.
2. Đối chiếu trạng thái phía đối tác nếu giao dịch đi qua đối tác.
3. Cung cấp cho khách mã tham chiếu để làm việc với đơn vị nhận.

**4.4. Nội dung thông báo cho khách hàng.**

> Giao dịch đã thành công phía chúng tôi. Quý khách vui lòng kiểm tra lại tài khoản nhận.

**4.5. Ghi chú nội bộ.** Giao dịch đã settle đúng hạn.

**4.6. Hướng dẫn khách sau khi kết luận.** Cung cấp mã giao dịch, thời điểm, số tiền và mã tham chiếu đối soát (nếu giao dịch đi qua đối tác) để khách làm việc với đơn vị nhận.

Câu chữ:

> *"Quý khách vui lòng cung cấp mã giao dịch này khi liên hệ ngân hàng hoặc đơn vị nhận để họ tra cứu. Nếu sau 03 ngày làm việc vẫn chưa nhận được tiền, quý khách gửi lại yêu cầu và chúng tôi sẽ tra soát với đối tác."*

**Mốc mở yêu cầu mới:** 03 ngày làm việc kể từ khi nhận kết luận này — hoặc **ngay lập tức** nếu khách có thông tin mới (ví dụ đơn vị nhận xác nhận bằng văn bản là chưa nhận được). Thời hiệu đề nghị tra soát vẫn là **tối thiểu 60 ngày** kể từ ngày giao dịch (`TT23-15A-THOIHIEU60`), nên mốc 03 ngày không làm khách mất quyền.

## Điều 5. Giao dịch thất bại, không có tác động số dư

**Mã tra cứu:** `SOP-INV-NOIMPACT`

**5.1. Điều kiện áp dụng.** Giao dịch ở trạng thái thất bại **và** số tiền chưa bị trừ khỏi ví khách.

**5.2. Kết luận.** Không phát sinh hành động tài chính. Không có gì để hoàn.

**5.3. Trình tự xử lý.**
1. Xác nhận trạng thái thất bại.
2. **Đối chiếu sổ cái** để xác nhận không có bút toán ghi nợ nào cho giao dịch này. Trạng thái thất bại một mình không đủ — phải kiểm sổ.
3. Thông báo cho khách theo mục 5.4.

Bước 2 là bước phân biệt điều này với [Điều 3 của SOP đối soát đối tác](sop-doi-soat-doi-tac.md) (`SOP-ROLLBACK-TREO`). Nhầm hai điều này nghĩa là hoặc bỏ sót một khoản phải hoàn, hoặc hoàn một khoản chưa từng bị trừ.

**5.4. Nội dung thông báo cho khách hàng.**

> Giao dịch không thành công và số tiền chưa bị trừ khỏi ví của quý khách.

**5.5. Ghi chú nội bộ.** Không có tác động số dư.

**5.6. Khoản tạm giữ chưa được giải phóng.** Khách thấy **số dư khả dụng** giảm trong khi **số dư thực** chưa đổi. Đây là khoản tạm giữ, không phải khoản đã trừ.

Quy tắc phân biệt, không có ngoại lệ: **khoản tiền chỉ được coi là đã trừ khi có bút toán ghi nợ trong sổ cái.** Khoản tạm giữ không phải bút toán ghi nợ, nên hồ sơ này thuộc Điều 5 (không có tác động số dư), **không** thuộc Điều 3 của [quy trình đối soát đối tác](sop-doi-soat-doi-tac.md).

Khoản tạm giữ **tự hết hạn** theo tham số vận hành `hold_expiry_minutes` — tra giá trị hiện hành ở bảng tham số, không ghi cứng vào đây. Chuyên viên **không thao tác tay** để giải phóng sớm.

Câu chữ:

> *"Số tiền này đang được tạm giữ cho giao dịch chưa hoàn tất, chưa bị trừ khỏi ví của quý khách. Khoản tạm giữ sẽ tự động được giải phóng và số dư khả dụng trở lại bình thường."*

Không nói con số phút cụ thể trong câu trả lời: tham số này sửa được qua giao diện quản trị, và một câu chữ ghim con số sẽ sai ngay lần chỉnh đầu tiên.

## Điều 6. Căn cứ tham chiếu nội bộ

Quy trình này diễn giải nghĩa vụ tra soát của tổ chức cung ứng dịch vụ trung gian thanh toán thành thao tác cụ thể. **Trích dẫn cho khách hàng ở các mục 3.4, 4.4, 5.4 không viện dẫn số hiệu văn bản pháp luật** — chúng là câu chữ nội bộ, không phải trích dẫn quy phạm.

## Điều tra bổ sung khi đang chờ duyệt

Nhân viên có thẩm quyền ghi lý do. Hệ thống đối chiếu sổ cái, lịch sử hoàn tiền và tín hiệu gian lận. Tùy yêu cầu, hệ thống kiểm tra giao dịch trùng hoặc đối soát qua ngân hàng giả lập. Không suy diễn rằng tiền chưa bị trừ chỉ vì thiếu bút toán.

Nhân viên có thể yêu cầu khách giải trình hoặc chọn giao dịch khác của chính mình trên trang theo dõi. Ghi chú nội bộ được giữ kín. Hội thoại vẫn khóa. Nhân viên có thể dừng chờ và chuyển xem xét thủ công.

Khi còn điểm chưa rõ hoặc khách cung cấp lời giải trình, nhân viên đối chiếu báo cáo với hồ sơ, có thể đối soát lại, trình cấp cao hơn hoặc xử lý theo quy trình xem xét thủ công. Chuyển cấp không xác nhận đủ bằng chứng. Khi trình duyệt lại, giữ đề xuất gốc và áp dụng lại yêu cầu duyệt, kể cả hai lượt độc lập tại L4. Không tự động chi tiền trong bước điều tra.

### Đối chiếu xác nhận với sổ cái

Với giao dịch mới qua giao diện ví, mã xác nhận có hiệu lực 5 phút, gắn với phiên và nội dung yêu cầu. Một lần xác nhận trong phiên chỉ cho biết hệ thống đã nhận yêu cầu tương ứng. Đây chưa phải bằng chứng xác thực độc lập bằng OTP.

Khi điều tra trừ hai lần, đối chiếu mã xác nhận, yêu cầu gốc, nhật ký ghi sổ, bên nhận, thời gian và lịch sử hoàn tiền. Hai xác nhận riêng, thiếu nhật ký hoặc lời khai mâu thuẫn cần nhân viên xem xét. Không tự tạo lại lịch sử xác nhận cho giao dịch cũ. AI chỉ nhận tín hiệu đối chiếu đã rút gọn khi đánh giá bằng chứng và không được xóa điểm còn thiếu.

### Kết luận sau điều tra bổ sung

Áp dụng lại phiên bản quy trình gắn với hồ sơ khi có kết quả mới. So sánh điều khoản, giao dịch, phương án và hạn mức hoàn với đề xuất đang xét. Nếu dữ liệu không còn cho phép hoàn, khóa đề xuất cũ và giữ báo cáo để kiểm tra. Chẳng hạn khi đối tác cập nhật từ thất bại sang xử lý đúng hạn, không tiếp tục duyệt theo kết quả thất bại trước đó.

Chuyển cấp giữ nguyên các điểm cần làm rõ. Người nhận có thể yêu cầu giải trình, kiểm tra lại dữ liệu hoặc ghi nguồn và kết quả xác minh thủ công. Xác minh thủ công chỉ giải quyết thông tin có thể bổ sung, chẳng hạn thiếu lịch sử xác nhận. Với dịch vụ từ 5 triệu đồng, phải ghi căn cứ xác nhận từ đơn vị cung cấp. Nếu đã hoàn tiền, chưa chứng minh được ghi nợ, có cảnh báo gian lận hoặc quy tắc không còn cho phép hoàn, không thể thay điều kiện bắt buộc bằng ghi chú.

Chỉ phân loại lại khi loại khiếu nại ban đầu sai. Khi nhân viên xác nhận đủ căn cứ, hệ thống mở lại bước duyệt và giữ lịch sử xác minh. Với L4, xác minh không thay thế lượt duyệt nào. Hai người có thẩm quyền khác nhau phải duyệt. Khoản tiền lớn được xử lý qua cấp duyệt và mức rủi ro, riêng giá trị cao không đủ để kết luận gian lận trong luồng hoàn tiền.
