"use client";

import { AppLink } from "../../components/AppLink";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { getTicket, submitAppeal, getRecentTransactions, sendSupplement } from "../../../lib/api";
import { useAsyncData, useCustomerSession, useHydrated, useInterval } from "../../../lib/hooks";
import { OfflineNotice, useBackendState } from "../../components/BackendStatus";
import { CustomerShell } from "../../components/CustomerShell";
import { useToast } from "../../components/Toast";
import { Alert, Button, Skeleton } from "../../components/ui";
import { isTrackingSettled, TicketProgress } from "../../features/tracking/TicketProgress";

const POLL_INTERVAL_MS = 5000;

export default function TicketTrackingPage() {
  const params = useParams<{ ticketId: string }>();
  const ticketId = String(params?.ticketId ?? "");
  const router = useRouter();
  const toast = useToast();
  const backendState = useBackendState();
  const session = useCustomerSession();
  const hydrated = useHydrated();

  useEffect(() => {
    if (hydrated && !session) {
      router.replace(`/xac-thuc?next=${encodeURIComponent(`/theo-doi/${ticketId}`)}`);
    }
  }, [hydrated, router, session, ticketId]);

  const [note, setNote] = useState("");
  const [related, setRelated] = useState("");
  const [busy, setBusy] = useState(false);
  const loadTransactions = useCallback(() => getRecentTransactions(session!.accountId, session!.sessionToken), [session]);
  const loadTicket = useCallback(
    () => getTicket(ticketId, session!.sessionToken),
    [session, ticketId],
  );
  const { data: ticket, error, loading, reload } = useAsyncData(
    session && ticketId ? loadTicket : null,
  );

  // Điều tra chạy nền, nên tiến trình được làm mới cho tới khi ticket có kết quả.
  const { data: transactions, error: txError } = useAsyncData(ticket?.supplement && session ? loadTransactions : null);
  const settled = !ticket || isTrackingSettled(ticket);
  useInterval(() => void reload(), settled || loading ? null : POLL_INTERVAL_MS);
  useEffect(() => {
    if (settled || !session) return;
    const refresh = () => void reload();
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, [settled, reload, session]);

  const appeal = useCallback(async () => {
    if (!session || !ticket) return;
    try {
      const result = await submitAppeal(ticket.ticketId, session.sessionToken);
      toast.success(`Đã gửi đề nghị xem xét lại. Hồ sơ chuyển cấp ${result.recommended_tier}.`);
      await reload();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không gửi được đề nghị xem xét lại.");
    }
  }, [reload, session, ticket, toast]);

  return (
    <CustomerShell>
      <div className="page">
        <div className="page-heading">
          <div>
            <AppLink className="back-link" href="/theo-doi">
              ← Tra cứu yêu cầu khác
            </AppLink>
            <span className="eyebrow">Theo dõi yêu cầu</span>
            <h1>Tiến trình xử lý</h1>
          </div>
        </div>

        {backendState === "offline" ? <OfflineNotice /> : null}

        {loading && !ticket ? (
          <Skeleton lines={8} />
        ) : error && !ticket ? (
          <>
            <Alert title="Không mở được yêu cầu">{error}</Alert>
            <div className="page-actions">
              <Button variant="secondary" onClick={() => router.push("/theo-doi")}>
                Nhập mã khác
              </Button>
            </div>
          </>
        ) : ticket ? (
          <>
          {ticket.supplement && session && <section className="decision-card supplement-form">
            <h2>Cần bổ sung thông tin</h2>
            <p>Hãy mô tả sự cố của giao dịch {ticket.supplement.tx} hoặc chọn giao dịch liên quan. Không nhập mật khẩu hay OTP.</p>
            <label>Giao dịch liên quan
              <select value={related} onChange={e => setRelated(e.target.value)}>
                <option value="">Không chọn giao dịch khác</option>
                {transactions?.filter(t => t.txId !== ticket.supplement?.tx).map(t =>
                  <option key={t.txId} value={t.txId}>{t.txId} · {t.amount.toLocaleString("vi-VN")} đ · {t.createdAt}</option>)}
              </select>
            </label>
            {txError && <p>Chưa tải được lịch sử. Bạn vẫn có thể gửi giải trình.</p>}
            <label>Giải trình
              <textarea rows={3} maxLength={1000} value={note} onChange={e => setNote(e.target.value)} />
            </label>
            <Button loading={busy} disabled={busy || (!note.trim() && !related)} onClick={async () => {
              if (!ticket.supplement) return;
              setBusy(true);
              try {
                await sendSupplement(ticketId, session.sessionToken, ticket.supplement.id, note, related);
                setNote(""); setRelated(""); toast.success("Đã gửi thông tin bổ sung.");
                await reload();
              } catch (err) {
                toast.error(err instanceof Error ? err.message : "Không gửi được thông tin.");
              } finally { setBusy(false); }
            }}>Gửi thông tin bổ sung</Button>
          </section>}
          <TicketProgress
            ticket={ticket}
            live={backendState === "online"}
            onAppeal={appeal}
            onRefresh={() => void reload()}
            footer={<Button onClick={() => router.push("/")}>Về trang chủ</Button>}
          />
          </>
        ) : null}
      </div>
    </CustomerShell>
  );
}
