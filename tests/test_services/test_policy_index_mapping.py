from scripts.index_policy_docs import POLICY_DOCS_DIR, parse_markdown_chunks
from src.services.rag_service import _is_policy_question, _load_policies, _policy_intents


def test_registry_codes_resolve_to_distinct_sections():
    policies = _load_policies()
    sections = {
        chunk["clause_code"]: chunk["body"]
        for path in {POLICY_DOCS_DIR / policy["source_doc"] for policy in policies}
        for chunk in parse_markdown_chunks(path)
        if chunk["clause_code"]
    }
    assert sections.keys() == {p["clause_code"] for p in policies}
    assert "SOP-DUP-INTERNAL" in sections["SOP-DUP-INTERNAL"]
    assert "\nc)" in sections["TT23-15A-SLA30"]
    assert "\na)" in sections["TT23-15A-BOIHOAN5"]
    assert "\n2." in sections["TT23-15A-THOIHIEU60"]
    assert "\n7." in sections["ND13-PDPA-KHONGTIETLO"]


def test_scope_uses_word_boundaries_and_handles_reordered_terms():
    assert _is_policy_question("Ví đã báo lỗi mà số dư vẫn bị trừ, giải quyết ra sao?")
    assert _is_policy_question("Chuyen tien nham thi lam sao?")
    assert not _is_policy_question("Hướng dẫn đặt phòng khách sạn")
    assert not _is_policy_question("Có phim gì mới?")


def test_policy_intents_distinguish_causes_and_deadlines():
    assert _policy_intents("Ví xử lý khiếu nại ra sao?") == set()
    assert _policy_intents("Tra soát kéo dài mấy ngày?") == {"TT23-15A-SLA30"}
    assert _policy_intents("Khiếu nại cần xử lý thủ công thì sao?") == {"SOP-HUMAN-REVIEW"}
    assert _policy_intents("Có được xem sao kê của người thân?") == {"ND13-PDPA-KHONGTIETLO"}
    assert _policy_intents("Giao dịch bị trừ 2 lần do lỗi của ví") == {"SOP-DUP-INTERNAL"}
    assert _policy_intents("Shop tính tiền hai lần trên máy POS") == {"SOP-DUP-MERCHANT"}
    assert _policy_intents("Ví hay cửa hàng gây ra giao dịch trùng? Lỗi do ví hay shop?") == set()
    assert _policy_intents("Tôi muốn chuyển tiền cho người khác") == set()
