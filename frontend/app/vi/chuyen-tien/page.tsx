"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { AppLink } from "../../components/AppLink";
import { CustomerShell } from "../../components/CustomerShell";
import { Alert, Button, Field } from "../../components/ui";
import { createTransfer } from "../../../lib/api";
import { customerSession } from "../../../lib/session";
import { formatMoney } from "../../../lib/format";
import { ScenarioPanel } from "../../features/wallet/ScenarioPanel";

export default function TransferPage() {
  const demoEnabled = process.env.NEXT_PUBLIC_ENABLE_FAULT_INJECTION === "true";
  const [scenario, setScenario] = useState("normal");
  const router = useRouter();
  const [recipient, setRecipient] = useState("");
  const [amount, setAmount] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const value = Number(amount);
  const ready = value > 0 && recipient.trim().length > 0;

  async function submit() {
    const session = customerSession.read();
    if (!session) {
      router.push("/xac-thuc");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const result = await createTransfer(
        {
          idempotencyKey: crypto.randomUUID(),
          recipient: recipient.trim(),
          amount: value,
          ...(demoEnabled && scenario !== "normal" ? { scenario } : {}),
        },
        session.sessionToken,
        `Chuyển ${formatMoney(value)} đến ${recipient.trim()}?`,
      );
      if (!result) { setBusy(false); return; }
      router.push("/vi");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể chuyển tiền.");
      setBusy(false);
    }
  }

  return (
    <CustomerShell>
      <div className="page page-narrow">
        <div className="page-heading">
          <div>
            <AppLink className="back-link" href="/vi">
              ← Về Ví của tôi
            </AppLink>
            <span className="eyebrow">Chuyển tiền</span>
            <h1>Chuyển tiền nội bộ</h1>
            <p>Nhập số điện thoại đã đăng ký của người nhận trong hệ thống.</p>
          </div>
        </div>

        {demoEnabled && <ScenarioPanel transfer value={scenario} onChange={setScenario} />}

        <div className="form-card">
          <Field label="Số điện thoại người nhận" required hint="Ví dụ: 0907654321">
            <input
              value={recipient}
              onChange={(event) => setRecipient(event.target.value)}
              placeholder="0907654321"
              inputMode="tel"
              autoComplete="off"
            />
          </Field>
          <Field label="Số tiền" required hint={value > 0 ? formatMoney(value) : "Đơn vị: đồng"}>
            <input
              inputMode="numeric"
              value={amount}
              onChange={(event) => setAmount(event.target.value.replace(/[^\d]/g, ""))}
              placeholder="100000"
            />
          </Field>

          {error ? <Alert>{error}</Alert> : null}

          <div className="form-actions">
            <Button variant="ghost" onClick={() => router.push("/vi")}>
              Hủy
            </Button>
            <Button onClick={submit} loading={busy} disabled={!ready}>
              Xác nhận chuyển
            </Button>
          </div>
        </div>
      </div>
    </CustomerShell>
  );
}
