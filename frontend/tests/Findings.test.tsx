import { render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { Evidence, Findings } from "../app/features/approvals/Findings";
import { summaryText } from "../lib/investigation";

it("keeps customer declarations separate from verified evidence", () => {
  render(<Evidence items={["form_declared_service_delivered_False","matched_tx_GD-3004"]}/>);
  expect(screen.getByText("Khách khai chưa nhận dịch vụ.")).toBeVisible();
  expect(screen.getByText(/chưa chứng minh/)).toBeVisible();
  expect(screen.getByText("matched_tx_GD-3004")).not.toBeVisible();
});

it("renders structured ledger rows and missing confirmation without exposing machine codes", () => {
  render(<Findings review={{id:"AP-1", actor:"nv_1", proposal_id:"RP-1", updated_at:"2026-01-01",
    reason:"Kiểm tra",waiting:false,outcome:"PENDING_HUMAN_REVIEW",facts:["raw_id=1"], gaps:["Thiếu xác nhận"],
    ledger_summary:[{amount:500000, debits:1,credits:0,refunded:false,status:"SUCCESS"}],
    confirmation_state:"unknown"}}/>);
  expect(screen.getByText("Thành công")).toBeVisible();
  expect(screen.getByText("Chưa xác định được số lần xác nhận")).toBeVisible();
  expect(screen.getByText("Thiếu xác nhận")).toBeVisible();
  expect(screen.getByText("raw_id=1")).not.toBeVisible();
});

it("explains transaction and risk checks without interpreting unknown codes", () => {
  expect(summaryText("duplicate_confirmed=True;matched_tx_id=GD-1;time_gap_seconds=8")).toContain("8 giây");
  expect(summaryText("risk_score=low;fraud_flag=none")).toContain("rủi ro thấp");
  expect(summaryText("partner_status=failed_at_partner")).toContain("thất bại");
  expect(summaryText("unknown_code=xyz")).toContain("chi tiết kỹ thuật");
});
