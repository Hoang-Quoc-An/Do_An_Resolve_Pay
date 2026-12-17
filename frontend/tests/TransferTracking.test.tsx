import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import TicketTrackingPage from "../app/theo-doi/[ticketId]/page";
import { setNavigation } from "./stubs/next-navigation";

vi.mock("../app/components/CustomerShell", () => ({ CustomerShell: "main" }));
vi.mock("../app/components/BackendStatus", () => ({ useBackendState: () => "online" }));
vi.mock("../app/components/Toast", () => ({ useToast: () => ({}) }));
vi.mock("../lib/hooks", async (original) => {
  const session = { sessionToken: "token" };
  return {
    ...(await original<typeof import("../lib/hooks")>()),
    useCustomerSession: () => session,
    useHydrated: () => true,
  };
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it.each(["declined", "returned"])("tự cập nhật đến khi %s", async (result) => {
  vi.useFakeTimers();
  setNavigation({ params: { ticketId: "TCK-123" } });
  const timestamp = "2026-12-16T12:00:00Z";
  const timeline = [{ action: "notice_sent", timestamp }];
  let stage = "waiting";
  const fetchTicket = vi.fn(async () => Response.json({
    ticket_id: "TCK-123", state: "NO_ACTION_NEEDED", category: "chuyen_nham",
    state_label: stage, transfer_status: stage, timeline, created_at: timestamp, updated_at: timestamp,
    response_message: stage === "returned" ? "100.000đ · RT-123" : null,
  }));
  vi.stubGlobal("fetch", fetchTicket);
  await act(async () => { render(<TicketTrackingPage />); });
  expect(screen.getByText("Đang cập nhật")).toBeInTheDocument();
  expect(screen.getByText("Đã gửi thông báo chuyển nhầm")).toBeInTheDocument();
  if (result === "returned") {
    stage = "agreed";
    timeline.push({ action: "notice_agree", timestamp });
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(screen.getByText("Chờ giao dịch chuyển trả")).toBeInTheDocument();
    expect(screen.queryByText(/RT-123/)).toBeNull();
  }
  stage = result;
  timeline.push({ action: result === "returned" ? "notice_returned" : "notice_decline", timestamp });
  await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
  expect(screen.getByRole("heading", { name: result })).toBeInTheDocument();
  expect(screen.getByText(result === "returned" ? "100.000đ · RT-123" : "Đã nhận phản hồi từ chối")).toBeInTheDocument();
  expect(screen.queryByText("Đang cập nhật")).toBeNull();
  const count = fetchTicket.mock.calls.length;
  await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
  expect(fetchTicket).toHaveBeenCalledTimes(count);
});
