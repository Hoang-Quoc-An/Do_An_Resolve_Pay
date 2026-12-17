---
title: "Tài nguyên học tập"
weight: 10
---

## 10.1 Lộ trình học 6 tuần

Lộ trình sáu tuần kết hợp tìm hiểu LangGraph với thực hành trên ResolvePay.

### Tuần 1: Nền tảng Python và API

Mục tiêu: Hiểu FastAPI, viết được API endpoint, biết gọi LLM API.

- Học FastAPI fundamentals: routing, request/response, Pydantic models
- Làm quen với async/await trong Python
- Gọi OpenAI API cơ bản: chat completion, streaming
- Setup project structure: `app/`, `tests/`, `requirements.txt`
- Bài tập: Viết FastAPI app có 3 endpoints (GET /health, POST /chat, GET /history)

Tài liệu: FastAPI official tutorial (2-3 giờ), Python async docs (1 giờ), OpenAI API quickstart (1 giờ).

### Tuần 2: LangGraph Fundamentals

Mục tiêu: Hiểu LangGraph graph, state, nodes, edges. Build được agent đơn giản.

- Học LangGraph concepts: StateGraph, nodes, edges, conditional routing
- Build graph đầu tiên: 2-3 nodes, conditional routing
- Thử nghiệm với different state schemas (TypedDict vs Pydantic)
- Debug với LangSmith tracing
- Bài tập: Build agent có routing dựa trên intent (FAQ → retrieval, chitchat → respond directly)

Tài liệu: LangGraph Academy Module 1-2 (4-5 giờ), Lance Martin YouTube LangGraph playlist (2 giờ).

### Tuần 3: RAG và Vector Store

Mục tiêu: Hiểu RAG pipeline, load documents, embed, retrieve.

- Học document loading: PDF, web, text files
- Text splitting strategies: chunk size, overlap
- Embedding models: OpenAI embeddings, local alternatives
- Vector stores: ChromaDB (local), PGVector (production)
- RAG pipeline: retrieve → rerank → generate
- Bài tập: Build RAG agent trả lời câu hỏi từ 10 tài liệu PDF

Tài liệu: DeepLearning.AI "Building RAG Agents with LLMs" (4 giờ), LangChain RAG tutorial (2 giờ).

### Tuần 4: Agent nâng cao và Tools

Mục tiêu: Agent có tools, memory, multi-step reasoning.

- Học LangGraph tools: @tool decorator, tool calling
- Agent memory: conversation history, long-term memory
- Multi-step reasoning: ReAct pattern, planning
- Error handling trong agent: retry, fallback
- Bài tập: Build agent có 3+ tools (search, calculator, database query)

Tài liệu: LangGraph Academy Module 3-4 (4 giờ), DeepLearning.AI "AI Agents in LangGraph" (3 giờ).

### Tuần 5: DevOps, Testing, và Deploy

Mục tiêu: Dockerize, viết tests, deploy lên cloud, setup CI/CD.

- Docker: Dockerfile multi-stage, Docker Compose
- Testing: pytest, mock LLM, test coverage
- CI/CD: GitHub Actions workflow
- Deploy: Render (backend), Vercel (frontend)
- Monitoring: structured logging, LangSmith, health checks
- Bài tập: Dockerize app, đạt 60%+ test coverage, deploy lên Render

Tài liệu: Chương 7 và 8 của guidebook này, Docker official tutorial (2 giờ), pytest docs (1 giờ).

### Tuần 6: Evaluation và Chuẩn bị buổi demo

Mục tiêu: Đánh giá chất lượng agent, chuẩn bị deliverables.

- RAGAS evaluation: faithfulness, relevance, precision
- Evaluation report: metrics table, test results, user feedback
- Hoàn thiện 10 deliverables
- Pitch Deck: 10 slides, thuyết trình
- Code review: xóa bare except, thêm type hints, cleanup
- Bài tập: Nộp đủ 10 deliverables, đạt 35+/50 điểm dự kiến

Tài liệu: Chương 9 của guidebook này, RAGAS docs (2 giờ).

> 💡 **MẸO:** Lộ trình này intensity cao — ~15-20 giờ/tuần. Nếu bạn có ít thời gian, ưu tiên: Tuần 2 (LangGraph) > Tuần 3 (RAG) > Tuần 5 (DevOps) > Tuần 6 (Evaluation). Đây là thứ tự impact đến điểm số.

### Tổng kết thời gian

| Tuần | Chủ đề | Giờ học | Giờ code |
|------|--------|---------|----------|
| 1 | FastAPI + LLM API | 6 | 8 |
| 2 | LangGraph fundamentals | 6 | 10 |
| 3 | RAG + Vector Store | 6 | 10 |
| 4 | Agent nâng cao + Tools | 7 | 10 |
| 5 | DevOps + Testing + Deploy | 5 | 12 |
| 6 | Evaluation + buổi demo prep | 4 | 10 |
| **Tổng** | | **34** | **60** |

## 10.2 Khóa học DeepLearning.AI

DeepLearning.AI cung cấp các khóa học ngắn về ứng dụng AI.

### Top khóa học cho ResolvePay

| Khóa học | Chủ đề | Thời gian | Ưu tiên |
|----------|--------|-----------|---------|
| AI Agents in LangGraph | LangGraph agents, ReAct, tools | 2 giờ | CAO |
| Building RAG Agents with LLMs | RAG pipeline, retrieval, evaluation | 2 giờ | CAO |
| Prompt Engineering with LLMs | Prompt design, chain-of-thought | 1 giờ | CAO |
| Functions, Tools and Agents with LangChain | Tool use, agents, chains | 1.5 giờ | CAO |
| Multi-AI Agent Systems with CrewAI | Multi-agent collaboration | 1.5 giờ | TRUNG BÌNH |
| Evaluating and Debugging Generative AI | Evaluation methods, metrics | 1 giờ | TRUNG BÌNH |
| LangChain for LLM Application Development | LangChain basics, chains, memory | 1.5 giờ | TRUNG BÌNH |
| ChatGPT Prompt Engineering for Developers | Prompt engineering basics | 1 giờ | THẤP |
| Building Systems with the ChatGPT API | API usage, system design | 1 giờ | THẤP |
| Red Teaming LLM Applications | Security, adversarial testing | 1 giờ | BONUS |

### Cách học hiệu quả từ DeepLearning.AI

**Chiến lược học tập:**

1. **Xem video ở 1.5x speed.** Các khóa học DeepLearning.AI nói chậm, tăng tốc 1.5x tiết kiệm 33% thời gian mà vẫn hiểu.

2. **Code along.** Mỗi khóa có Jupyter notebook. Code cùng video, không chỉ xem. Sau đó, thử modify code và xem kết quả thay đổi thế nào.

3. **Áp dụng ngay.** Sau mỗi khóa, áp dụng concept vào dự án ResolvePay của bạn. Ví dụ: học xong "AI Agents in LangGraph" → thêm 1 node mới vào agent của bạn.

4. **Ghi chú vào journal.** Mỗi khóa học, ghi 3 điểm chính vào Development Journal — vừa ôn tập, vừa có material cho deliverable.

**AI Agents courses (35 khóa):** DeepLearning.AI có 35 khóa liên quan đến AI Agents, từ cơ bản đến nâng cao. Không cần học tất cả — chọn 3-4 khóa có priority CAO trong bảng trên, rồi mở rộng nếu có thời gian.

> 🔑 **ĐIỂM CHÍNH:** Bốn khóa học tham khảo cho ResolvePay: (1) AI Agents in LangGraph, (2) Building RAG Agents with LLMs, (3) Prompt Engineering with LLMs, (4) Functions, Tools and Agents with LangChain. Hoàn thành 4 khóa này trong 2 tuần đầu.

### Lộ trình học DeepLearning.AI theo tuần

- **Tuần 1:** Prompt Engineering + Building Systems with ChatGPT API (2 khóa)
- **Tuần 2:** AI Agents in LangGraph + Functions/Tools/Agents (2 khóa)
- **Tuần 3:** Building RAG Agents (1 khóa, nhưng intensive)
- **Tuần 4:** Evaluating and Debugging Generative AI (1 khóa)
- **Tuần 5-6:** Bonus courses tùy thời gian

## 10.3 Tài liệu LangGraph

LangGraph là framework chính cho ResolvePay, và tài liệu chính thức là nguồn học tập đáng tin cậy nhất. Ngoài docs, còn có nhiều tài nguyên cộng đồng chất lượng cao.

### Tài liệu chính thức

**LangGraph Documentation** (langchain-ai.github.io/langgraph/):
- Core concepts: StateGraph, nodes, edges, state, tools
- Tutorials: step-by-step guides cho common patterns
- API reference: chi tiết mọi class và function
- How-to guides: specific tasks như "add memory to agent", "human-in-the-loop"

**LangGraph Academy** (academy.langchain.com):
- Module 1: Fundamentals — StateGraph, nodes, edges
- Module 2: State management — TypedDict state, reducers
- Module 3: Tools and human-in-the-loop
- Module 4: Multi-agent systems
- Module 5: Persistence and deployment
- Mỗi module 2-3 giờ, có code exercises

### Kênh YouTube

**Lance Martin** (youtube.com/@LanceMartinAI):
- LangGraph tutorials từ cơ bản đến nâng cao
- RAG deep dives
- Agent patterns and best practices
- Cập nhật liên tục khi LangGraph release version mới
- Ưu điểm: ngắn gọn (10-20 phút/video), practical, code-first

**James Briggs** (youtube.com/@JamesBriggs):
- Vector databases and embeddings
- RAG optimization techniques
- LangChain ecosystem tutorials
- Ưu điểm: deep technical explanations, production-focused

**LangChain Official** (youtube.com/@LangChain):
- Official tutorials và announcements
- LangGraph release walkthroughs
- Community showcases

### GitHub examples

**langchain-ai/langgraph** (github.com/langchain-ai/langgraph):
- Thư mục `examples/` chứa dozens of complete examples
- Examples theo pattern: ReAct agent, RAG, multi-agent, human-in-the-loop
- Mỗi example có README và requirements.txt — chạy được ngay

```bash
# Clone LangGraph repo và xem examples
git clone https://github.com/langchain-ai/langgraph.git
cd langgraph/examples
ls -la

# Chạy một example
cd rag/
pip install -r requirements.txt
python agent.py
```

**langchain-ai/langchain** (github.com/langchain-ai/langchain):
- Thư mục `templates/` chứa project templates
- `cookbook/` chứa recipes cho specific use cases
- Useful cho tìm solutions cho specific problems

> 💡 **MẸO:** Khi gặp lỗi với LangGraph, search GitHub Issues trước: `repo:langchain-ai/langgraph "error message"`. 90% lỗi phổ biến đã được hỏi và trả lời. Nếu không tìm thấy, mở issue mới — maintainers phản hồi nhanh.

## 10.4 BMAD Method

BMAD (Build Modular AI Development) là một phương pháp phát triển phần mềm AI-first, phiên bản mới nhất là BMAD-v6. BMAD sử dụng 6 AI agents chuyên biệt, mỗi agent đảm nhiệm một vai trò trong quy trình phát triển, tương tự như một development team thực tế. Hiểu BMAD giúp bạn tư duy về multi-agent systems và project management hiệu quả.

### 6 AI Agents trong BMAD-v6

| Agent | Vai trò | Analog thực tế | Khi nào dùng |
|-------|---------|----------------|-------------|
| **Mary** (Analyst) | Phân tích yêu cầu, viết PRD, user stories | Business Analyst | Đầu dự án, khi nhận brief |
| **John** (Architect) | Thiết kế kiến trúc, tech stack, system design | Solution Architect | Sau khi có PRD |
| **Winston** (Developer) | Viết code, implement features | Developer | Sau khi có architecture |
| **Amelia** (Designer) | UI/UX design, wireframes, user flow | UX Designer | Song song với development |
| **Sally** (QA) | Viết test, review code, quality assurance | QA Engineer | Song song với development |
| **Paige** (PM) | Quản lý tiến độ, priorities, deliverables | Project Manager | Xuyên suốt dự án |

### 4-phase workflow

**Phase 1: Discovery (Khám phá) — Agent Mary + Paige**
Nhóm phân tích yêu cầu, xác định người dùng và lập kế hoạch phát triển.

**Phase 2: Design (Thiết kế) — Agent John + Amelia**
John thiết kế system architecture: tech stack, data flow, API design, deployment strategy. Amelia thiết kế UI/UX: wireframes, user flows, interaction patterns. Output: Architecture document + UI mockups.

**Phase 3: Build (Xây dựng) — Agent Winston + Sally**
Winston implement code theo architecture design. Sally viết tests song song, review code, đảm bảo quality standards. Output: Working code + test suite.

**Phase 4: Deliver (Giao hàng) — Agent Paige + Sally**
Paige quản lý deliverables checklist, đảm bảo đủ 10/10. Sally chạy final evaluation, verify tất cả quality gates pass. Output: Complete deliverables package.

### Khi nào sử dụng BMAD

BMAD phù hợp khi:
- Dự án có scope rõ ràng, cần structure
- Team mới làm việc cùng nhau, cần roles phân minh
- Cần documentation đầy đủ cho buổi demo
- Muốn học multi-agent thinking pattern

BMAD không phù hợp khi:
- Prototype nhanh, thử nghiệm ý tưởng
- Solo developer, không cần role separation
- Dự án rất nhỏ (1-2 endpoints)

> ⚠️ **LƯU Ý:** BMAD là framework tư duy, không phải tool bắt buộc. Bạn không cần cài đặt gì cả. Hãy áp dụng mindset: phân tích trước khi code (Mary), thiết kế trước khi implement (John), test song song với dev (Sally), quản lý deliverables xuyên suốt (Paige).

### Áp dụng BMAD vào ResolvePay

Trong ResolvePay, bạn có thể áp dụng BMAD bằng cách:

1. **Phân tích:** Đọc đặc tả ResolvePay, xác định vấn đề, người dùng và phạm vi tính năng.
2. **Session 2 (John):** Vẽ architecture diagram, chọn tech stack, define API contracts
3. **Session 3-10 (Winston + Sally):** Implement + test song song. Mỗi feature mới = test mới
4. **Session 11-12 (Paige + Sally):** Hoàn thiện deliverables, chạy evaluation, chuẩn bị Pitch Deck
