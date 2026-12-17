import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, it, vi } from "vitest";
import LoginPage from "../app/xac-thuc/page";
import { customerLogin } from "../lib/api";
import { customerSession } from "../lib/session";
import { push, setNavigation } from "./stubs/next-navigation";

vi.mock("../app/components/CustomerShell", () => ({ CustomerShell: "main" }));
vi.mock("../app/components/Toast", () => ({ useToast: () => ({ success: vi.fn() }) }));
vi.mock("../lib/session", () => ({ customerSession: { read: () => null, write: vi.fn() } }));
vi.mock("../lib/api", () => ({ customerLogin: vi.fn() }));

it("đăng nhập bằng mật khẩu và quay lại trang đang xem", async () => {
  const user = userEvent.setup();
  setNavigation({ search: "next=/vi" });
  const session = {
    customerId: "cus_777", phoneNumber: "0907654321", fullName: "Lê Anh Dũng",
    sessionToken: "session", expiresAt: "2099-01-01T00:00:00Z", accountId: "acc_777",
  };
  vi.mocked(customerLogin).mockResolvedValue(session);
  render(<LoginPage />);
  expect(screen.queryByText(/Gửi lại mã/)).toBeNull();
  const password = screen.getByLabelText(/Mật khẩu/);
  expect(password).toHaveAttribute("type", "password");
  await user.type(screen.getByPlaceholderText("0901234567"), session.phoneNumber);
  await user.type(password, "resolvepay-demo");
  await user.click(screen.getByRole("button", { name: "Đăng nhập" }));
  expect(customerLogin).toHaveBeenCalledWith(session.phoneNumber, "resolvepay-demo");
  expect(customerSession.write).toHaveBeenCalledWith(session);
  expect(push).toHaveBeenCalledWith("/vi");
});
