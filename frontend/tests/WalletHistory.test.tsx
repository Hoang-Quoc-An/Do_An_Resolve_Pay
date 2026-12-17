import { act, render, screen, within } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import WalletPage from "../app/vi/page";
import { formatMoney } from "../lib/format";

vi.mock("../app/components/CustomerShell", () => ({ CustomerShell: "main" }));
vi.mock("../lib/session", () => ({ customerSession: { read: () => ({ sessionToken: "demo" }) } }));
vi.mock("next/navigation", () => {
  const router = { push: vi.fn(), replace: vi.fn() };
  return { useRouter: () => router };
});

it("hiển thị tiền nhận với dấu cộng và chỉ cho khiếu nại giao dịch đi", async () => {
  const common = { status: "SUCCESS", created_at: "2026-12-16T01:00:00Z", amount: 100000 };
  const transactions = [
    { ...common, tx_id: "TX-IN", incoming: true, money_deducted: false },
    { ...common, tx_id: "TX-OUT", incoming: false, money_deducted: true, counterparty_id: "cus_777" },
  ];
  let balance = 500000;
  vi.stubGlobal("fetch", vi.fn(async (url: string) => Response.json(
    url.includes("/wallet/transactions") ? { transactions } : { balance },
  )));
  try {
    render(<WalletPage />);
    const [credit, debit] = await screen.findAllByRole("article");
    expect(credit).toHaveTextContent("Nhận tiền chuyển khoản");
    expect(credit).toHaveTextContent("+" + formatMoney(100000));
    expect(credit).not.toHaveTextContent("chưa trừ tiền");
    expect(within(credit).queryByRole("button")).toBeNull();
    expect(debit).toHaveTextContent("-" + formatMoney(100000));
    expect(within(debit).getByRole("button", { name: /Khiếu nại/ })).toBeInTheDocument();
    balance += 100000;
    transactions.unshift({ ...common, tx_id: "RT-1", incoming: true, money_deducted: false });
    act(() => { window.dispatchEvent(new Event("wallet-updated")); });
    expect(await screen.findByText("Nhận lại tiền chuyển nhầm")).toBeInTheDocument();
    expect(screen.getByText(formatMoney(600000))).toBeInTheDocument();
  } finally {
    vi.unstubAllGlobals();
  }
});
