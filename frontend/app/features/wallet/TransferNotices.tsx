"use client";

import { useCallback, useEffect, useState } from "react";
import { confirmTransferReturn, getTransferNotices, replyToNotice, type NoticeAnswer, type TransferNotice } from "../../../lib/api";
import { useAsyncData, useInterval } from "../../../lib/hooks";
import { formatMoney } from "../../../lib/format";
import { Alert, Button } from "../../components/ui";
import { AppLink } from "../../components/AppLink";

export function TransferNotices({ token, wallet }: { token: string; wallet: boolean }) {
  const load = useCallback(() => getTransferNotices(token), [token]);
  const { data, error, reload } = useAsyncData(load);
  useInterval(reload, 15000);
  useEffect(() => {
    if (!wallet) return;
    const refresh = () => void reload();
    window.addEventListener("focus", refresh);
    return () => window.removeEventListener("focus", refresh);
  }, [wallet, reload]);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");

  async function transferBack(item: TransferNotice) {
    if (!item.sender || busy) return;
    setBusy(true);
    setFailure("");
    try {
      await confirmTransferReturn(token, item.tx_id, item.amount, item.sender.account_number);
      window.dispatchEvent(new Event("wallet-updated"));
      if (typeof BroadcastChannel !== "undefined") {
        const channel = new BroadcastChannel("wallet-updates");
        channel.postMessage("refresh");
        channel.close();
      }
    } catch (err) {
      setFailure(err instanceof Error ? err.message : "Vui lòng kiểm tra lịch sử giao dịch trước khi thử lại.");
    } finally {
      await reload();
      setBusy(false);
    }
  }

  async function reply(id: string, answer: NoticeAnswer) {
    setBusy(true);
    setFailure("");
    try {
      await replyToNotice(token, id, answer);
    } catch {
      setFailure("Không ghi nhận được phản hồi mới. Vui lòng kiểm tra trạng thái bên dưới.");
    } finally {
      reload();
      setBusy(false);
    }
  }

  if (!wallet) {
    const count = data?.filter(item => item.incoming && !item.answer).length;
    return count ? (
      <div className="alert alert-info" role="status">
        <AppLink href="/vi">Bạn có {count} thông báo chuyển nhầm đang chờ phản hồi. Xem trong Ví của tôi →</AppLink>
      </div>
    ) : null;
  }
  if (error) return <Alert>Không tải được thông báo chuyển nhầm. <button className="text-button" onClick={reload}>Thử lại</button></Alert>;
  if (!data?.length) return null;
  return (
    <section className="page page-narrow" aria-label="Thông báo chuyển nhầm">
      {failure && <Alert>{failure}</Alert>}
      {data.map(item => (
        <article className="form-card" key={item.tx_id}>
          <h2>{item.incoming ? "Người gửi báo chuyển nhầm" : "Đã gửi thông báo cho người nhận"}</h2>
          {item.incoming && item.sender && (
            <dl className="detail-grid">
              <div><dt>Người gửi</dt><dd>{item.sender.name}</dd></div>
              <div><dt>Số tài khoản (SĐT đăng ký)</dt><dd>{item.sender.account_number}</dd></div>
            </dl>
          )}
          <p><strong>{formatMoney(item.amount)}</strong> · {new Date(item.transferred_at).toLocaleString("vi-VN")} · {item.tx_id}</p>
          {item.return_tx_id ? (
            <p role="status">{item.incoming ? "Đã chuyển trả" : "Đã nhận lại"} {formatMoney(item.amount)} · Mã giao dịch {item.return_tx_id}</p>
          ) : item.answer === "agree" ? (
            <>
              <p role="status">{item.incoming ? "Bạn" : "Người nhận"} đã đồng ý hoàn trả. Hệ thống chưa ghi nhận giao dịch chuyển trả cho thông báo này.</p>
              {item.incoming && item.sender && (
                <>
                  <p>Bấm xác nhận sẽ trừ {formatMoney(item.amount)} từ số dư của bạn và chuyển về tài khoản {item.sender.account_number} của {item.sender.name}. Nếu đã chuyển trả riêng, đừng bấm lại.</p>
                  <div className="form-actions">
                    <Button disabled={busy} onClick={() => transferBack(item)}>
                      Xác nhận chuyển trả {formatMoney(item.amount)}
                    </Button>
                  </div>
                </>
              )}
            </>
          ) : item.answer === "decline" ? (
            <p role="status">{item.incoming ? "Bạn" : "Người nhận"} đã từ chối hoàn trả.</p>
          ) : item.incoming && !item.sender ? (
            <Alert>Chưa tải được thông tin người gửi. Vui lòng tải lại trước khi phản hồi.</Alert>
          ) : item.incoming ? (
            <>
              <p>Bạn có đồng ý hoàn trả khoản tiền này không? Bạn chỉ có thể trả lời một lần. Nếu đồng ý, bạn sẽ xác nhận chuyển tiền ở bước tiếp theo.</p>
              <div className="form-actions">
                <Button disabled={busy} variant="ghost" onClick={() => reply(item.tx_id, "decline")}>Từ chối</Button>
                <Button disabled={busy} onClick={() => reply(item.tx_id, "agree")}>Đồng ý hoàn trả</Button>
              </div>
            </>
          ) : <p>Đang chờ phản hồi. Hệ thống không tự động thu hồi tiền.</p>}
        </article>
      ))}
    </section>
  );
}
