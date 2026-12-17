import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CaseDetail } from "../app/features/approvals/CaseDetail";
import type { CaseDetail as CaseDetailData, StaffSession, StaffTier } from "../types";

function session(tier: StaffTier, roleLevel: number): StaffSession {
  return {
    approverId: `nv_10${roleLevel}`,
    fullName: `Nhân viên ${tier}`,
    role: `staff_l${roleLevel}`,
    tier,
    roleLevel,
    sessionToken: "tok",
    expiresAt: "2099-01-01T00:00:00Z",
  };
}

function caseDetail(overrides: Partial<CaseDetailData["proposal"]> = {}): CaseDetailData {
  return {
    proposal: {
      proposalId: "RP-1",
      ticketId: "TCK-1",
      amount: 3200000,
      option: "hoan_tien_giao_dich_trung",
      riskScore: "low",
      fraudFlag: "none",
      clauseCode: "SOP-DUP-INTERNAL",
      recommendedTier: "L3",
      slaDeadline: "2099-01-01T00:00:00Z",
      status: "AWAITING_APPROVAL",
      evidence: ["matched_tx_GD-3004"],
      createdAt: "2026-08-14T00:00:00Z",
      supersededProposalId: null,
      ...overrides,
    },
    ticket: {
      ticketId: "TCK-1",
      customerId: "cus_882",
      category: "tru_tien_hai_lan",
      reasonCode: "trung_2_lan_cung_don",
      classification: "trung_lap_ky_thuat",
      state: "PENDING_APPROVAL",
      note: null,
      evidence: [],
      createdAt: "2026-08-14T00:00:00Z",
    },
    policy: {
      clauseCode: "SOP-DUP-INTERNAL",
      citationInternal: "Trùng lặp kỹ thuật phía ví.",
      citationCustomer: "Giao dịch thừa sẽ được hoàn lại.",
    },
    riskFactors: [
      { level: "low", label: "Không phát hiện phản chứng tự động", detail: "Các kiểm tra đều đạt." },
    ],
    approvalChain: [],
    timeline: [],
  };
}

const noop = () => {};
const RUNNER_INTERACTION_TIMEOUT_MS = 15_000;

describe("thẩm quyền phê duyệt", () => {
  it("cho phép thao tác khi cấp nhân viên đủ thẩm quyền", () => {
    render(
      <CaseDetail
        detail={caseDetail()}
        session={session("L3", 3)}
        onBack={noop}
        onDecision={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Phê duyệt" })).toBeEnabled();
    expect(screen.queryByText(/vượt thẩm quyền/i)).not.toBeInTheDocument();
  });

  it("chặn thao tác và nói rõ lý do khi hồ sơ vượt cấp", () => {
    render(
      <CaseDetail
        detail={caseDetail()}
        session={session("L1", 1)}
        onBack={noop}
        onDecision={vi.fn()}
      />,
    );

    expect(screen.getByText(/vượt thẩm quyền phê duyệt của bạn/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Phê duyệt" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Từ chối" })).toBeDisabled();
  });

  it("cấp cao hơn vẫn duyệt được hồ sơ cấp thấp", () => {
    render(
      <CaseDetail
        detail={caseDetail()}
        session={session("L4", 4)}
        onBack={noop}
        onDecision={vi.fn()}
      />,
    );

    expect(screen.getByRole("button", { name: "Phê duyệt" })).toBeEnabled();
  });

  it("khóa hồ sơ đã có quyết định", () => {
    render(
      <CaseDetail
        detail={caseDetail({ status: "EXECUTED" })}
        session={session("L4", 4)}
        onBack={noop}
        onDecision={vi.fn()}
      />,
    );

    expect(screen.getByText(/hồ sơ đã có quyết định/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Phê duyệt" })).toBeDisabled();
  });
});

describe("ghi chú bắt buộc", () => {
  it("không mở hộp xác nhận khi chưa nhập ghi chú", async () => {
    const onDecision = vi.fn();
    const user = userEvent.setup();
    render(
      <CaseDetail
        detail={caseDetail()}
        session={session("L3", 3)}
        onBack={noop}
        onDecision={onDecision}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Phê duyệt" }));

    expect(screen.getByText(/ghi chú là bắt buộc/i)).toBeInTheDocument();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(onDecision).not.toHaveBeenCalled();
  });

  it("gửi quyết định kèm ghi chú sau khi người duyệt xác nhận", async () => {
    const onDecision = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(
      <CaseDetail
        detail={caseDetail()}
        session={session("L3", 3)}
        onBack={noop}
        onDecision={onDecision}
      />,
    );

    await user.type(screen.getByLabelText(/ghi chú người duyệt/i), "Đã đối chiếu hai giao dịch trùng.");
    await user.click(screen.getByRole("button", { name: "Phê duyệt" }));

    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText(/xác nhận phê duyệt/i)).toBeInTheDocument();

    await user.click(within(dialog).getByRole("button", { name: "Phê duyệt" }));

    expect(onDecision).toHaveBeenCalledWith("approve", {
      note: "Đã đối chiếu hai giao dịch trùng.",
      newAmount: undefined,
    });
  }, RUNNER_INTERACTION_TIMEOUT_MS);

  it("người duyệt hủy được ở bước xác nhận", async () => {
    const onDecision = vi.fn();
    const user = userEvent.setup();
    render(
      <CaseDetail
        detail={caseDetail()}
        session={session("L3", 3)}
        onBack={noop}
        onDecision={onDecision}
      />,
    );

    await user.type(screen.getByLabelText(/ghi chú người duyệt/i), "ghi chú");
    await user.click(screen.getByRole("button", { name: "Từ chối" }));
    await user.click(screen.getByRole("button", { name: "Quay lại" }));

    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(onDecision).not.toHaveBeenCalled();
  }, RUNNER_INTERACTION_TIMEOUT_MS);
});

describe("hồ sơ quyết định", () => {
  it("hiển thị bằng chứng và căn cứ chính sách thật, không phải chỗ giữ chỗ", () => {
    render(
      <CaseDetail
        detail={caseDetail()}
        session={session("L3", 3)}
        onBack={noop}
        onDecision={vi.fn()}
      />,
    );

    expect(screen.getByText("matched_tx_GD-3004")).toBeInTheDocument();
    expect(screen.getByText("SOP-DUP-INTERNAL")).toBeInTheDocument();
    expect(screen.getByText("Trùng lặp kỹ thuật phía ví.")).toBeInTheDocument();
  });

  it("luôn hiện mục phản chứng ngay trên hàng nút quyết định", () => {
    render(
      <CaseDetail
        detail={caseDetail()}
        session={session("L3", 3)}
        onBack={noop}
        onDecision={vi.fn()}
      />,
    );

    expect(screen.getByText(/phản chứng và rủi ro cần cân nhắc/i)).toBeInTheDocument();
    expect(screen.getByText("Không phát hiện phản chứng tự động")).toBeInTheDocument();
  });

  it("nói rõ khi hồ sơ chưa có bằng chứng thay vì bịa dữ liệu", () => {
    const detail = caseDetail();
    detail.proposal.evidence = [];
    render(
      <CaseDetail detail={detail} session={session("L3", 3)} onBack={noop} onDecision={vi.fn()} />,
    );

    expect(screen.getByText(/không ghi nhận bằng chứng đối chiếu nào/i)).toBeInTheDocument();
  });

  it("chỉ ra hồ sơ khiếu nại lại thay thế đề xuất nào", () => {
    render(
      <CaseDetail
        detail={caseDetail({ supersededProposalId: "RP-CU" })}
        session={session("L3", 3)}
        onBack={noop}
        onDecision={vi.fn()}
      />,
    );

    expect(screen.getByText("RP-CU")).toBeInTheDocument();
  });
});


describe("xác minh thủ công sau điều tra", () => {
  it("chỉ hiển thị báo cáo sau khi nhân viên yêu cầu điều tra", () => {
    const detail = manualCase(false);
    const report = detail.reviews![0];
    const initial = { ...report, id: "R0", action: "initial", reason: "Đối chiếu trước khi trình duyệt" };
    detail.reviews = [initial];
    const props = { session: session("L4", 4), onBack: noop, onDecision: vi.fn(), onFollowUp: vi.fn() };
    const { rerender } = render(<CaseDetail {...props} detail={{ ...caseDetail({ status: "AWAITING_APPROVAL" }), reviews: [initial] }} />);
    expect(screen.queryByRole("heading", { name: /Đối chiếu ban đầu|Đối chiếu bổ sung/ })).toBeNull();
    expect(screen.queryByText(initial.reason)).toBeNull();
    rerender(<CaseDetail {...props} detail={detail} />);
    expect(screen.getByText("Cần kiểm tra")).toBeInTheDocument();
    const recheck = screen.getByRole("button", { name: "Kiểm tra lại dữ liệu" });
    expect(recheck).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/Kết quả xác minh hoặc/), { target: { value: "Kiểm tra lại" } });
    expect(recheck).toBeEnabled();
    expect(screen.queryByRole("heading", { name: /Đối chiếu ban đầu|Đối chiếu bổ sung/ })).toBeNull();
    rerender(<CaseDetail {...props} detail={{ ...detail, reviews: [initial, report] }} />);
    expect(screen.getByRole("heading", { name: /Đối chiếu bổ sung/ })).toBeInTheDocument();
    expect(screen.queryByText(initial.reason)).toBeNull();
  });

  function manualCase(blocked: boolean) {
    const detail = caseDetail({ recommendedTier: "L4", status: "INVESTIGATING" });
    detail.ticket.state = "PENDING_HUMAN_REVIEW";
    detail.reviews = [{ id: "R1", proposal_id: "RP-1", actor: "nv_103", reason: "Xác minh",
      waiting: false, updated_at: "2026-12-14T01:02:03Z", facts: [], gaps: ["Cần kiểm tra"],
      blockers: blocked ? ["Đã hoàn tiền"] : [], outcome: "PENDING_HUMAN_REVIEW" }];
    return detail;
  }

  it("L4 xác minh có nguồn và căn cứ, không cần phân loại lại", async () => {
    const follow = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<CaseDetail detail={manualCase(false)} session={session("L4",4)} onBack={noop} onDecision={vi.fn()} onFollowUp={follow}/>);
    expect(screen.getByRole("button",{name:"Phê duyệt"})).toBeDisabled();
    const verify = screen.getByRole("button",{name:/Xác nhận đủ căn cứ/});
    expect(verify).toBeDisabled();
    await user.type(screen.getByLabelText(/Nguồn xác minh thủ công/),"Merchant");
    await user.type(screen.getByLabelText(/Kết quả xác minh hoặc/),"Khớp");
    await user.click(verify);
    expect(follow).toHaveBeenCalledWith("R1","verify","Khớp","Merchant");
  }, RUNNER_INTERACTION_TIMEOUT_MS);

  it("không cho xác nhận thay điều kiện bắt buộc", () => {
    render(<CaseDetail detail={manualCase(true)} session={session("L4",4)} onBack={noop} onDecision={vi.fn()} onFollowUp={vi.fn()}/>);
    expect(screen.queryByRole("button",{name:/Xác nhận đủ căn cứ/})).not.toBeInTheDocument();
    expect(screen.getByRole("button",{name:"Phê duyệt"})).toBeDisabled();
  });

  it("khóa lượt duyệt thứ hai của cùng nhân viên", () => {
    const detail = caseDetail({recommendedTier:"L4",status:"AWAITING_SECOND_APPROVAL"});
    detail.approvalChain = [{approvalId:"A1",proposalId:"RP-1",tier:"L4",approverId:"nv_104",decision:"APPROVED",
      note:"ok", amountBefore:null,amountAfter:null,decidedAt:"2026-12-14T01:02:03Z"}];
    render(<CaseDetail detail={detail} session={session("L4",4)} onBack={noop} onDecision={vi.fn()}/>);
    expect(screen.getByRole("button",{name:"Phê duyệt"})).toBeDisabled();
    expect(screen.getByText(/Đã duyệt 1\/2/)).toBeVisible();
  });
});
