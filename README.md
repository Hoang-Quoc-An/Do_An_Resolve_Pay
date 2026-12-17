# ResolvePay — Trung tâm Tiếp nhận & Xử lý Khiếu nại Giao dịch Tự động bằng AI Agent
### *AI-Powered Transaction Dispute Resolution Center for Digital Wallets*

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Agentic_AI-FF6F00?style=for-the-badge&logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![vinext](https://img.shields.io/badge/vinext-React_19-20232A?style=for-the-badge&logo=react)](frontend/package.json)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector_RAG-FF4F00?style=for-the-badge)](https://www.trychroma.com/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://www.docker.com/)

## 📌 Tổng quan

ResolvePay mô phỏng ví điện tử và quy trình xử lý khiếu nại giao dịch. Khách hàng có thể chuyển tiền, thanh toán, mở khiếu nại và theo dõi kết quả. Nhân viên kiểm tra chứng cứ, yêu cầu bổ sung thông tin và xét duyệt đề xuất hoàn tiền.

### Hai luồng trả tiền

* **Hoàn tiền theo đề xuất** cần nhân viên đủ thẩm quyền phê duyệt. LangGraph điều phối điều tra và tạo đề xuất. Backend chỉ thực thi sau khi đủ chữ ký và kiểm tra lại giao dịch.
* **Chuyển trả tự nguyện** do người nhận xác nhận trong ví sau khi nhận thông báo chuyển nhầm nội bộ. Thao tác này tạo giao dịch mới và giữ nguyên giao dịch gốc.

## 🌟 Quy trình xử lý

### 1. Tiếp nhận và điều tra

* **Biểu mẫu** tại `/khieu-nai` cho phép chọn giao dịch và lý do. **Trợ lý** tại `/tro-ly` hỗ trợ hỏi đáp chính sách bằng RAG và thu thập thông tin khiếu nại. Khách xác nhận trước khi trợ lý tạo hồ sơ. Đường dẫn cũ `/chat` chuyển đến `/tro-ly`.
* Backend kiểm tra chủ giao dịch, thời hạn 60 ngày và khiếu nại trùng theo khách hàng, giao dịch và nhóm lý do. Mỗi ticket lưu phiên bản workflow đang hoạt động tại thời điểm tiếp nhận. Lý do “Khác” chuyển thẳng sang `PENDING_HUMAN_REVIEW`.
* [Đồ thị LangGraph](src/agents/graph.py) xác minh danh tính, điều tra, phân loại theo bảng quyết định, kiểm tra điều kiện phê duyệt và tạo phản hồi. Năm công cụ tra cứu chỉ đọc gồm `get_transaction_status`, `get_transaction_history`, `check_duplicate_transaction`, `check_partner_bank_status` và `check_fraud_signal`.
* Tùy kết quả, hồ sơ có thể chờ đối tác (`AWAITING_PARTNER`), cần nhân viên xem xét (`PENDING_HUMAN_REVIEW`), chờ duyệt (`PENDING_APPROVAL`) hoặc không cần xử lý tài chính (`NO_ACTION_NEEDED`).

### 2. Điều tra bổ sung và xác minh thủ công

Khi có đề xuất, nhân viên mở `/nhan-vien/ho-so/{proposalId}` để xem báo cáo. [Bộ kiểm tra bổ sung](src/services/supplement.py) đối chiếu giao dịch, bút toán, dấu vết xác nhận trên ví và kết quả từ đối tác theo từng trường hợp.

1. Khi thiếu chứng cứ, đề xuất có thể ở trạng thái `INVESTIGATING` trong khi ticket ở `PENDING_HUMAN_REVIEW`. Nhân viên có thể yêu cầu khách giải trình, đối soát lại với đối tác hoặc chuyển cấp.
2. Khách trả lời yêu cầu trong phần theo dõi ticket. Khi xác minh thủ công, nhân viên phải ghi nguồn chứng cứ và nội dung xác minh. Hệ thống kiểm tra lại dữ liệu và chính sách hoàn tiền. Nếu còn điều kiện chặn, đề xuất chưa thể được duyệt.
3. Khi đề xuất chuyển sang `AWAITING_APPROVAL`, nhân viên xét duyệt theo `recommended_tier`. Sau khi đủ chữ ký, backend kiểm tra lại `txn_snapshot` và dùng khóa chống thực thi lặp. Chỉ trạng thái `EXECUTED` xác nhận đã hoàn tiền.

### 3. Phân cấp phê duyệt

Hạn mức mặc định lấy từ [data/workflow/params.yaml](data/workflow/params.yaml). [Dịch vụ định tuyến](src/services/workflow_param_service.py) áp dụng tham số đang hoạt động nên cấp thực tế có thể cao hơn cấp tính theo số tiền.

| Cấp ban đầu | Số tiền đề xuất | Điều kiện duyệt |
|---|---:|---|
| L1 | Đến 200.000 ₫ | Chỉ áp dụng với rủi ro thấp |
| L2 | Trên 200.000 đến 500.000 ₫ | Người duyệt có quyền từ L2 |
| L3 | Trên 500.000 đến 5.000.000 ₫ | Bắt buộc ghi chú |
| L4 | Trên 5.000.000 ₫ | Hai người khác nhau, mỗi người đều phải ghi chú |

Rủi ro cao chuyển thẳng lên L4. Theo cấu hình mặc định, từ 3 khiếu nại trong 30 ngày, cấp duyệt tăng một bậc, tối đa L4. Cờ gian lận `suspected` hoặc `confirmed` yêu cầu tối thiểu L3. Rủi ro trung bình ở L1 nâng lên L2.

Bảng `staff` lưu vai trò và trạng thái của nhân viên. Lịch sử phê duyệt và chữ ký workflow tham chiếu đến `staff.staff_id` bằng khóa ngoại. Tài khoản bị vô hiệu hóa không được tự kích hoạt lại khi nạp dữ liệu mẫu. Quyền soạn và kích hoạt workflow được quản lý riêng với quyền duyệt tiền.

### 4. Chuyển nhầm nội bộ

Để thử luồng này, dùng hai ví cá nhân. Tạo giao dịch tại `/vi/chuyen-tien`, sau đó báo chuyển nhầm người hoặc sai số người nhận. Người gửi có thể đồng ý chia sẻ tên và số điện thoại (`share_sender_details`, mặc định `false`).

* Hệ thống chỉ [gửi thông báo](src/services/transfer_notice.py) khi có sự đồng ý, hồ sơ được phân loại là tranh chấp dân sự và giao dịch nội bộ đáp ứng các kiểm tra về trạng thái, rủi ro và bút toán ghi nợ/ghi có.
* Người nhận có thể đồng ý hoặc từ chối trong ví. **Đồng ý chưa làm thay đổi số dư.** Người nhận cần xác nhận riêng số tài khoản và toàn bộ số tiền gốc để chuyển trả.
* [API chuyển trả](src/api/transfer_notices.py) ghi nhận giao dịch mới có mã `RT-…`. Gửi lại cùng yêu cầu đã thành công sẽ trả về mã giao dịch đã tạo. Người gửi theo dõi phản hồi và kết quả trong chi tiết khiếu nại.

## 📐 Kiến trúc hệ thống

```mermaid
graph TB
    CUS["Khách hàng · Ví và khiếu nại"] --> UI["vinext · React 19"]
    STAFF["Nhân viên · Hồ sơ và workflow"] --> UI
    UI --> API["FastAPI · /api/v1"]
    API --> INTAKE["Biểu mẫu và trợ lý"]
    INTAKE --> RAG["Hỏi đáp chính sách"]
    RAG --> CHROMA[("ChromaDB")]
    INTAKE --> GRAPH["LangGraph · Điều tra và phân loại"]
    GRAPH -->|Đề xuất| REVIEW["Kiểm tra chứng cứ và chính sách"]
    API -->|Nhân viên xử lý| REVIEW
    REVIEW -->|Đủ điều kiện| APPROVAL["Phê duyệt L1–L4"]
    APPROVAL -->|Đủ chữ ký và kiểm tra lại| LEDGER["Sổ cái"]
    API --> WALLET["Ví · Chuyển tiền, thanh toán, chuyển trả"]
    WALLET --> LEDGER
    LEDGER --> DB[("PostgreSQL 16 hoặc SQLite")]
    GRAPH -->|Tra cứu| DB
    REVIEW --> DB
```

## 🚪 Cổng sử dụng và tài khoản demo

| Cổng | Trang chính |
|---|---|
| Khách hàng | [Đăng nhập](http://localhost:3000/xac-thuc) · [Ví](http://localhost:3000/vi) · [Thanh toán](http://localhost:3000/vi/thanh-toan) · [Khiếu nại](http://localhost:3000/khieu-nai) · [Trợ lý](http://localhost:3000/tro-ly) · [Theo dõi](http://localhost:3000/theo-doi) |
| Nhân viên | [Đăng nhập](http://localhost:3000/nhan-vien/dang-nhap) · [Hàng chờ](http://localhost:3000/nhan-vien) · [Khiếu nại](http://localhost:3000/nhan-vien/khieu-nai) · [Xem xét thủ công](http://localhost:3000/nhan-vien/xem-xet-thu-cong) · [Workflow](http://localhost:3000/nhan-vien/workflow) · [Nhật ký](http://localhost:3000/nhan-vien/audit) |

Mật khẩu mặc định cho cả hai cổng là `resolvepay-demo`. Nếu đã tùy chỉnh, dùng `CUSTOMER_PASSWORD` cho khách hàng và `STAFF_PORTAL_PASSCODE` cho nhân viên.

| Vai trò | Số điện thoại hoặc mã nhân viên | Dùng để thử |
|---|---|---|
| Khách hàng | `0901234567`, `0907654321` | Thử hai phía của giao dịch nội bộ bằng hai phiên trình duyệt riêng |
| Nhân viên L1, L2, L3 | `nv_101`, `nv_102`, `nv_103` | Duyệt đến cấp tương ứng |
| Nhân viên L4 | `nv_104`, `nv_105` | Ký lần lượt cho hồ sơ L4 |
| An ninh | `nv_sec` | Xem xét rủi ro và gian lận |
| Biên tập workflow | `nv_editor` | Đọc và soạn bản nháp |
| Quản trị workflow | `nv_wfadmin` | Quản lý bản nháp và kích hoạt phiên bản |

## ⚡ Khởi chạy nhanh

Chạy các lệnh từ thư mục chứa `Makefile` và `docker-compose.yml`. Dùng cơ sở dữ liệu riêng cho demo vì quá trình nạp mẫu có thể cập nhật lại tài khoản, số dư và giao dịch mẫu.

### Cách 1 — Docker Compose

```bash
docker compose up --build -d
docker compose ps
```

Mở [giao diện](http://localhost:3000), [Swagger UI](http://localhost:8000/docs) hoặc kiểm tra [tình trạng backend](http://localhost:8000/health). Compose tự nạp dữ liệu nền khi backend khởi động. Tệp `.env` là tùy chọn.

Để dừng và giữ dữ liệu PostgreSQL, chạy `docker compose down`.

Khi tạo volume mới, Docker dùng database và tài khoản `resolvepay` với mật khẩu demo `resolvepay-local`.
Backend lấy thông tin kết nối từ `POSTGRES_DB`, `POSTGRES_USER` và `POSTGRES_PASSWORD` trong `.env`, trừ khi có `DOCKER_DATABASE_URL`.
Nếu volume đã có dữ liệu, thay đổi `.env` không tự đổi tên database hay tài khoản. Để tiếp tục dùng dữ liệu cũ, đặt ba biến trên theo thông tin đăng nhập cũ. Sao lưu trước khi chuyển đổi và tránh dùng `down -v` vì lệnh này xóa volume.

### Cách 2 — Chạy trực tiếp trên Linux, macOS hoặc WSL

Cần Python 3.11+, Node.js **từ 22.13.0**, npm, Bash và Make. Makefile dùng đường dẫn `.venv/bin` của môi trường Unix. Trên Windows, dùng WSL hoặc Docker Compose.

```bash
make install
make demo
```

`make demo` kiểm tra môi trường, tạo `.env` và `frontend/.env.local` nếu thiếu, nạp dữ liệu mẫu rồi chạy backend và frontend. Để chạy lại mà không nạp mẫu, dùng `make run` và `make frontend` trong hai terminal riêng.

### Tạo sáu khiếu nại mẫu

Khi API đã sẵn sàng, chọn **một** lệnh tương ứng với cách khởi chạy.

```bash
# Docker Compose
docker compose exec backend python scripts/seed_demo.py

# Local với Make
make demo-data
```

[Script demo](scripts/seed_demo.py) dùng tài khoản `0901234567`, bỏ qua lỗi `DUPLICATE_TICKET` và chỉ thử duyệt hoặc từ chối khi ticket đã vào `PENDING_APPROVAL`. Script đọc mật khẩu từ biến môi trường của tiến trình. Nếu chạy local và đã đổi mật khẩu, hãy export các biến tương ứng trước khi chạy.

Kết quả dưới đây được ghi nhận trên SQLite mới nạp dữ liệu mẫu, không dùng khóa LLM. Trạng thái có thể thay đổi theo chứng cứ, lịch sử ví và phiên bản workflow.

| Giao dịch | Tình huống | Trạng thái sau khi chạy |
|---|---|---|
| `GD-3003` | Trừ hai lần, script thử duyệt nếu đủ điều kiện | `PENDING_HUMAN_REVIEW` |
| `GD-1101` | Trừ hai lần, để nhân viên xử lý | `PENDING_HUMAN_REVIEW` |
| `GD-4001` | Dịch vụ học phí chưa cung cấp, script thử từ chối nếu đủ điều kiện | `PENDING_HUMAN_REVIEW` |
| `GD-2002` | Tiền chưa về, chờ đối soát | `AWAITING_PARTNER` |
| `GD-6006` | Báo chuyển nhầm, không yêu cầu chia sẻ thông tin | `NO_ACTION_NEEDED` |
| `GD-7007` | Lý do khác | `PENDING_HUMAN_REVIEW` |

Các giao dịch trong [dữ liệu mẫu](data/seed_transactions.json) có ngày cố định. Nếu gặp `OUT_OF_CLAIM_WINDOW`, chọn giao dịch trong 60 ngày gần nhất khi thử qua giao diện hoặc API.

## 📡 Ví dụ API bằng cURL

Ví dụ dùng Bash, cURL và `jq` trên dữ liệu demo. Chạy trước khi tạo sáu khiếu nại mẫu để tránh trùng `GD-3003`. Nếu đã tạo hồ sơ, đăng nhập rồi đặt `TICKET_ID` theo kết quả script và chuyển thẳng đến bước tra cứu.

### Khách đăng nhập, tạo hồ sơ và theo dõi

```bash
API=http://localhost:8000/api/v1
CUSTOMER_TOKEN=$(curl -fsS "$API/auth/verify" -H 'Content-Type: application/json' \
  -d '{"phone_number":"0901234567","password":"resolvepay-demo"}' | jq -er '.session_token')

curl -fsS "$API/wallet/transactions" -H "Authorization: Bearer $CUSTOMER_TOKEN"

TICKET=$(curl -fsS "$API/complaints" -H "Authorization: Bearer $CUSTOMER_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"tx_id":"GD-3003","category":"tru_tien_hai_lan","reason_code":"trung_2_lan_cung_don","note":"Tôi chỉ thanh toán một lần."}')
TICKET_ID=$(jq -er '.ticket_id' <<< "$TICKET")

# Chỉ kích hoạt điều tra một lần, khi trạng thái ban đầu là NEW.
if [[ $(jq -r '.state' <<< "$TICKET") == NEW ]]; then
  curl -fsS "$API/tickets" -H 'Content-Type: application/json' \
    -d "$(jq -c '{ticket_id}' <<< "$TICKET")"
fi

# Tra cứu lại nếu tác vụ nền vẫn đang điều tra.
curl -fsS "$API/tickets/$TICKET_ID" -H "Authorization: Bearer $CUSTOMER_TOKEN"
```

### Nhân viên kiểm tra đề xuất

Chỉ thực hiện khi hồ sơ đã có đề xuất. Ví dụ dùng tài khoản L4 để đọc hồ sơ và xem `reviews`, `status` và `recommended_tier`.

```bash
STAFF_TOKEN=$(curl -fsS "$API/auth/staff/login" -H 'Content-Type: application/json' \
  -d '{"approver_id":"nv_104","passcode":"resolvepay-demo"}' | jq -er '.session_token')

PROPOSAL=$(curl -fsS "$API/tickets/$TICKET_ID/proposal" -H "Authorization: Bearer $STAFF_TOKEN")
jq '{proposal_id,status,recommended_tier}' <<< "$PROPOSAL"
PROPOSAL_ID=$(jq -er '.proposal_id' <<< "$PROPOSAL")
curl -fsS "$API/proposals/$PROPOSAL_ID/case" -H "Authorization: Bearer $STAFF_TOKEN"
```

Nếu đề xuất còn `INVESTIGATING`, xử lý yêu cầu bổ sung trên cổng nhân viên trước. Các thao tác tương ứng trong [Swagger UI](http://localhost:8000/docs) đều dùng tiền tố `/api/v1`.

| Phương thức và đường dẫn | Mục đích |
|---|---|
| `POST /proposals/{proposal_id}/request-info` | Yêu cầu điều tra bổ sung |
| `POST /tickets/{ticket_id}/supplement` | Khách trả lời theo `request_id` |
| `POST /proposals/{proposal_id}/follow-up` | Nhân viên xử lý tiếp bằng `ask`, `manual`, `partner`, `escalate` hoặc `verify` |
| `POST /proposals/{proposal_id}/approve` | Gửi `approver_id` khớp với phiên nhân viên và `note` sau khi đã kiểm tra hồ sơ |

Ví dụ gửi chữ ký đầu tiên trên **môi trường demo** sau khi đã kiểm tra chứng cứ và quyết định duyệt. Lệnh này có thể kích hoạt hoàn tiền nếu đã đủ chữ ký.

```bash
STATUS=$(curl -fsS "$API/tickets/$TICKET_ID/proposal" -H "Authorization: Bearer $STAFF_TOKEN" | jq -er '.status')
if [[ "$STATUS" == AWAITING_APPROVAL ]]; then
  curl -fsS "$API/proposals/$PROPOSAL_ID/approve" -H "Authorization: Bearer $STAFF_TOKEN" \
    -H 'Content-Type: application/json' \
    -d '{"approver_id":"nv_104","note":"Đã kiểm tra chứng cứ và chính sách hoàn tiền trong hồ sơ demo."}'
fi
```

Với L4, phản hồi `AWAITING_SECOND_APPROVAL` yêu cầu người khác đăng nhập và ký lần hai. Sau lần duyệt cuối, backend thực thi trong tác vụ nền. Tra cứu lại ticket để biết kết quả.

## 🧪 Kiểm thử và đánh giá

| Lệnh | Tác dụng |
|---|---|
| `make check` | Ruff, kiểm tra định dạng, mypy và pytest với ngưỡng độ phủ 80% |
| `make frontend-check` | ESLint, TypeScript, Vitest và build bằng vinext |
| `make smoke` | Chạy [kịch bản HTTP](scripts/e2e_smoke.py) trên API thử nghiệm riêng, từ thanh toán trùng đến xác minh, phê duyệt và đối chiếu số dư |
| `make corpus-nlu` | Tạo lại bộ dữ liệu NLU gán nhãn |
| `.venv/bin/python scripts/eval_nlu.py` | Đo độ chính xác phân loại trên [corpus NLU](data/corpus/r1_nlu_corpus.json), ngưỡng đạt 85% |

**Chỉ chạy smoke test trên cơ sở dữ liệu thử nghiệm riêng.** Kịch bản `double_click` tạo hai khoản ghi nợ 3.200.000 ₫ cho cùng một đơn hàng. Do thiếu dấu vết xác nhận trên ví, hồ sơ phải qua `PENDING_HUMAN_REVIEW`. Nhân viên xác minh hai bút toán trước khi duyệt. Script kiểm tra chỉ một khoản được hoàn, nên số dư ví thử nghiệm giảm 3.200.000 ₫ sau mỗi lần chạy thành công.

Để thử trên Linux, macOS hoặc WSL, khởi động API trên một cổng riêng từ thư mục gốc, rồi chạy `make smoke API_BASE_URL=http://127.0.0.1:8010` ở terminal thứ hai. Dừng API bằng Ctrl+C khi hoàn tất.

```bash
DATABASE_URL="sqlite:///$(mktemp -d)/smoke.db" DATABASE_SEED_ON_STARTUP=true \
  ENABLE_FAULT_INJECTION=true .venv/bin/uvicorn src.main:app --host 127.0.0.1 --port 8010
```

Các bài kiểm thử liên quan đến [chuyển trả](tests/test_api/test_transfer_notices.py), [điều tra bổ sung](tests/test_services/test_supplement.py) và [quyền nhân viên](tests/test_services/test_staff_directory.py) có thể chạy riêng bằng pytest.

## ⚙️ Cấu hình môi trường

Tham khảo [.env.example](.env.example), [cấu hình backend](src/config.py) và [Docker Compose](docker-compose.yml). Không đưa `.env` vào Git.

| Biến | Giá trị và phạm vi áp dụng |
|---|---|
| `APP_ENV` | Mặc định `development`, hỗ trợ `test` và `production` |
| `AUTH_SECRET_KEY`, `CUSTOMER_PASSWORD`, `STAFF_PORTAL_PASSCODE` | Backend từ chối khởi động ở `production` nếu bất kỳ biến nào còn giá trị demo |
| `DATABASE_URL` | Local mặc định `sqlite:///./data/app.db`. Compose dùng PostgreSQL và cho phép ghi đè bằng `DOCKER_DATABASE_URL` |
| `DATABASE_SEED_ON_STARTUP` | Backend mặc định `false`, Compose local đặt `true` |
| `LEDGER_RECONCILE_INTERVAL_SECONDS` | Nếu bỏ trống, đối soát mỗi 30 giây ở dev và 300 giây ở production. Tác vụ ghi cảnh báo khi phát hiện chênh lệch |
| `MISTRAL_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` | Không cần để khởi động. [Dịch vụ chat](src/services/llm_provider.py) lần lượt thử Mistral → OpenAI → Gemini với các nhà cung cấp có khóa |
| `MISTRAL_MODEL`, `OPENAI_MODEL`, `GEMINI_MODEL` | Mặc định trong mã là `mistral-small-2603`, `gpt-5.6-terra`, `gemini-2.5-flash`. Tệp `.env.example` đặt `GEMINI_MODEL=gemini-3.5-flash` |
| `CHROMA_PERSIST_DIR` | Mặc định `./data/chroma` |
| `NEXT_PUBLIC_API_URL`, `PUBLIC_API_URL` | Frontend local dùng biến đầu. Compose truyền biến sau vào lúc build, mặc định `http://localhost:8000`. Nếu đổi cổng, cập nhật cả URL và `CORS_ORIGINS` tương ứng |
| `ENABLE_DEBUG_INVESTIGATE`, `ENABLE_FAULT_INJECTION` | Backend và `.env.example` mặc định tắt. Compose local mặc định bật khi không khai báo, đồng thời truyền cờ cho frontend lúc build. Tắt cả hai khi triển khai thật |

Với cơ sở dữ liệu do Alembic quản lý, kiểm tra `alembic current` và `alembic heads` trước khi nâng cấp. Bản [008](alembic/versions/008_merge_staff_transfer_wallet.py) hợp nhất ba nhánh migration về khóa ngoại nhân viên, thông báo chuyển nhầm và dấu vết xác nhận ví.

## 📂 Mã nguồn và tài liệu

| Đường dẫn | Nội dung |
|---|---|
| [src/api/](src/api/) · [src/models/](src/models/) · [src/middleware/](src/middleware/) | API FastAPI, mô hình dữ liệu, xác thực và phân quyền |
| [src/agents/](src/agents/) · [src/services/](src/services/) | LangGraph, công cụ điều tra, quản lý workflow, phê duyệt, sổ cái và RAG |
| [frontend/app/](frontend/app/) · [frontend/app/features/](frontend/app/features/) · [frontend/lib/](frontend/lib/) | Trang, chức năng theo nghiệp vụ, API client và phiên đăng nhập |
| [data/workflow/](data/workflow/) · [data/workflow_versions/](data/workflow_versions/) · [data/policy_docs/](data/policy_docs/) | Tham số, phiên bản quy trình và nguồn chính sách |
| [scripts/](scripts/) · [tests/](tests/) · [frontend/tests/](frontend/tests/) | Công cụ chạy demo, đánh giá và kiểm thử |
| [ARCHITECTURE.md](ARCHITECTURE.md) · [master_plan.md](master_plan.md) · [docs/](docs/README.md) | Kiến trúc, kế hoạch và tài liệu nghiệp vụ, kỹ thuật |
