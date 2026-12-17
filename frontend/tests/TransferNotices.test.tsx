import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import { TransferNotices } from "../app/features/wallet/TransferNotices";
import { confirmTransferReturn, getTransferNotices, replyToNotice } from "../lib/api";

vi.mock("../lib/api", () => ({ confirmTransferReturn: vi.fn(), getTransferNotices: vi.fn(), replyToNotice: vi.fn() }));
vi.mock("../app/components/AppLink", () => ({ AppLink: "a" }));

const item = {
  return_tx_id: null,
  sender: { name: "Hoàng Quốc An", account_number: "0901234567" },
  amount: 100000, tx_id: "TX-001", incoming: true, transferred_at: "2026-12-16T00:00:00Z", answer: null };

it("người nhận chỉ trả lời một lần", async () => {
  vi.mocked(getTransferNotices).mockResolvedValueOnce([item]).mockResolvedValue([{ ...item, answer: "agree" }]);
  vi.mocked(replyToNotice).mockResolvedValue({ answer: "agree" });
  render(<TransferNotices token="recipient" wallet />);
  expect(await screen.findByText("Hoàng Quốc An")).toBeInTheDocument();
  expect(screen.getByText("0901234567")).toBeInTheDocument();
  await userEvent.click(await screen.findByRole("button", { name: "Đồng ý hoàn trả" }));
  expect(replyToNotice).toHaveBeenCalledWith("recipient", "TX-001", "agree");
  expect(await screen.findByRole("status")).toHaveTextContent("chưa ghi nhận");
  expect(confirmTransferReturn).not.toHaveBeenCalled();
  vi.mocked(getTransferNotices).mockResolvedValue([{ ...item, answer: "agree", return_tx_id: "RT-1" }]);
  vi.mocked(confirmTransferReturn).mockResolvedValue({ return_tx_id: "RT-1" });
  const refresh = vi.fn();
  window.addEventListener("wallet-updated", refresh, { once: true });
  await userEvent.click(screen.getByRole("button", { name: /Xác nhận chuyển trả/ }));
  expect(confirmTransferReturn).toHaveBeenCalledWith("recipient", "TX-001", 100000, "0901234567");
  expect(await screen.findByText(/Đã chuyển trả/)).toHaveTextContent("RT-1");
  expect(refresh).toHaveBeenCalledTimes(1);
  expect(screen.queryByRole("button")).toBeNull();
});

it("không cho trả lời khi thiếu thông tin người gửi", async () => {
  vi.mocked(getTransferNotices).mockResolvedValue([{ ...item, sender: null }]);
  render(<TransferNotices token="recipient" wallet />);
  expect(await screen.findByText(/Chưa tải được thông tin người gửi/)).toBeInTheDocument();
  expect(screen.queryByRole("button")).toBeNull();
});

it("người gửi xem phản hồi, không có nút trả lời", async () => {
  vi.mocked(getTransferNotices).mockResolvedValue([{ ...item, incoming: false, sender: null, answer: "decline" }]);
  render(<TransferNotices token="sender" wallet />);
  expect(await screen.findByRole("status")).toHaveTextContent("Người nhận đã từ chối");
  expect(screen.queryByRole("button")).toBeNull();
});
