"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";
import { customerLogin } from "../../lib/api";
import { customerSession } from "../../lib/session";
import { AppLink } from "../components/AppLink";
import { CustomerShell } from "../components/CustomerShell";
import { useToast } from "../components/Toast";
import { Alert, Button, Field } from "../components/ui";

// Bản triển khai demo bật cờ này để hiển thị tài khoản dùng thử. Ở môi trường
// thật cờ tắt và màn hình không lộ bất kỳ thông tin đăng nhập nào.
const SHOW_DEMO_HINTS = process.env.NEXT_PUBLIC_DEMO_HINTS === "true";

export default function VerifyPage() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const toast = useToast();
  // Đăng nhập từ header/trang chủ không có `next`, nên phải quay về trang chủ;
  // chỉ các trang cần xác thực mới truyền đích tiếp tục cụ thể.
  const nextPath = searchParams.get("next") || "/";

  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (customerSession.read()) router.replace(nextPath);
  }, [nextPath, router]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");

    if (!/^0\d{8,10}$/.test(phone)) {
      setError("Số điện thoại chưa đúng định dạng.");
      return;
    }
    if (!password) {
      setError("Vui lòng nhập mật khẩu.");
      return;
    }

    setSubmitting(true);
    try {
      const session = await customerLogin(phone, password);
      customerSession.write(session);
      toast.success("Đăng nhập thành công.");
      router.push(nextPath);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không đăng nhập được.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <CustomerShell>
      <div className="page page-narrow">
        <div className="page-heading">
          <div>
            <AppLink className="back-link" href="/">
              ← Về trang chủ
            </AppLink>
            <span className="eyebrow">Xác thực tài khoản</span>
            <h1>Đăng nhập vào ResolvePay</h1>
            <p>
              Xác thực giúp hệ thống chỉ hiển thị giao dịch, ví và khiếu nại thuộc đúng tài khoản của bạn.
            </p>
          </div>
        </div>

        <form className="auth-card" onSubmit={submit} noValidate>
          <Field label="Số điện thoại" required hint="Số điện thoại đã đăng ký ví ResolvePay">
            <input
              type="tel"
              inputMode="numeric"
              autoComplete="username"
              value={phone}
              onChange={(event) => setPhone(event.target.value.replace(/\D/g, ""))}
              placeholder="0901234567"
            />
          </Field>

          <Field label="Mật khẩu" required>
            <input
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="Nhập mật khẩu"
            />
          </Field>

          {error ? <Alert>{error}</Alert> : null}

          <Button type="submit" loading={submitting}>
            Đăng nhập
          </Button>
        </form>

        {SHOW_DEMO_HINTS ? (
          <aside className="demo-hint">
            <strong>Tài khoản dùng thử</strong>
            <p>
              Số điện thoại <code>0901234567</code> · mật khẩu <code>resolvepay-demo</code>
            </p>
            <Button
              variant="ghost"
              type="button"
              onClick={() => {
                setPhone("0901234567");
                setPassword("resolvepay-demo");
              }}
            >
              Điền sẵn tài khoản dùng thử
            </Button>
          </aside>
        ) : null}
      </div>
    </CustomerShell>
  );
}
