import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import TransferPage from "../app/vi/chuyen-tien/page";
import { createTransfer } from "../lib/api";
import { ScenarioPanel } from "../app/features/wallet/ScenarioPanel";

vi.mock("../app/components/CustomerShell", () => ({ CustomerShell: "main" }));
vi.mock("../app/components/AppLink", () => ({ AppLink: "a" }));
vi.mock("../lib/session", () => ({ customerSession: { read: () => ({ sessionToken: "demo" }) } }));
vi.mock("../lib/api", () => ({ createTransfer: vi.fn() }));

afterEach(() => vi.unstubAllEnvs());

it("ẩn công cụ khi tắt mô phỏng", () => {
  vi.stubEnv("NEXT_PUBLIC_ENABLE_FAULT_INJECTION", "false");
  render(<TransferPage />);
  expect(screen.queryByRole("combobox")).toBeNull();
});

it("chỉ gửi kịch bản nội bộ đã chọn", async () => {
  vi.stubEnv("NEXT_PUBLIC_ENABLE_FAULT_INJECTION", "true");
  const user = userEvent.setup();
  render(<TransferPage />);
  expect(screen.getAllByRole("option").map(option => option.getAttribute("value"))).toEqual([
    "normal", "blocked_before_debit", "failed_after_debit", "queued",
  ]);
  await user.selectOptions(screen.getByRole("combobox"), "failed_after_debit");
  await user.type(screen.getByPlaceholderText("0907654321"), "0907654321");
  await user.type(screen.getByPlaceholderText("100000"), "100000");
  await user.click(screen.getByRole("button", { name: "Xác nhận chuyển" }));
  expect(createTransfer).toHaveBeenCalledWith(expect.objectContaining({
    recipient: "0907654321", amount: 100000, scenario: "failed_after_debit",
  }), "demo", expect.stringContaining("0907654321"));
});

it("giữ riêng kịch bản thanh toán dịch vụ", () => {
  render(<ScenarioPanel value="normal" onChange={vi.fn()} />);
  expect(screen.getByRole("option", { name: "Bấm hai lần" })).toBeInTheDocument();
  expect(screen.queryByRole("option", { name: "Thất bại sau khi trừ tiền" })).toBeNull();
});
