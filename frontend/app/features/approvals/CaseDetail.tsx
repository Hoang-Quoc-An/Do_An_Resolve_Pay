"use client";

import { Findings, Evidence, LogResult } from "./Findings";
import { actionText } from "../../../lib/investigation";
import { useMemo, useState } from "react";
import {
  CATEGORY_LABEL,
  CLASSIFICATION_LABEL,
  decisionLabel,
  actorKind,
  formatCountdown,
  formatDateTime,
  formatMoney,
  fraudFlagLabel,
  OPTION_LABEL,
  PROPOSAL_STATUS_LABEL,
  RISK_LABEL,
} from "../../../lib/format";
import type { CaseDetail as CaseDetailData, RiskFactor, StaffSession } from "../../../types";
import { Alert, Badge, Button, Field } from "../../components/ui";

export type Decision = "approve" | "reject" | "more" | "modify";

const TIER_LEVEL: Record<string, number> = { L1: 1, L2: 2, L3: 3, L4: 4 };

const DECISION_COPY: Record<Decision, { title: string; body: string; confirm: string }> = {
  approve: {
    title: "Xác nhận phê duyệt hoàn tiền?",
    body: "Hệ thống sẽ tái kiểm tra trạng thái giao dịch trước khi chuyển tiền. Quyết định và danh tính của bạn được ghi vĩnh viễn vào nhật ký truy vết.",
    confirm: "Phê duyệt",
  },
  reject: {
    title: "Xác nhận từ chối hồ sơ?",
    body: "Khách hàng sẽ thấy yêu cầu không được chấp thuận kèm lý do bạn nhập, và có quyền đề nghị xem xét lại một lần.",
    confirm: "Từ chối",
  },
  more: {
    title: "Yêu cầu điều tra bổ sung?",
    body: "Hồ sơ quay lại chặng điều tra để thu thập thêm bằng chứng. Đề xuất hiện tại tạm dừng chờ kết quả mới.",
    confirm: "Gửi yêu cầu",
  },
  modify: {
    title: "Điều chỉnh số tiền đề xuất?",
    body: "Số tiền mới sẽ được định tuyến lại theo hạn mức. Nếu vượt thẩm quyền của bạn, hồ sơ chuyển lên cấp cao hơn thay vì được duyệt ngay.",
    confirm: "Lưu điều chỉnh",
  },
};

function riskTone(level: RiskFactor["level"]) {
  return level === "high" ? "danger" : level === "medium" ? "warning" : "success";
}

export function CaseDetail({
  detail,
  session,
  loading = false,
  onBack,
  onDecision,
  onFollowUp,
}: {
  detail: CaseDetailData;
  session: StaffSession;
  loading?: boolean;
  onBack: () => void;
  onFollowUp?: (id: string, action: string, note: string, source?: string) => Promise<void>;
  onDecision: (decision: Decision, payload: { note: string; askCustomer?: boolean; newAmount?: number }) => Promise<void>;
}) {
  const { proposal, ticket, policy, riskFactors, approvalChain, timeline } = detail;

  const [source, setSource] = useState("");
  const [followNote, setFollowNote] = useState("");
  const beyondAuthority = session.roleLevel < (TIER_LEVEL[proposal.recommendedTier] ?? 4);
  const reviews = (detail.reviews ?? []).filter(r => r.proposal_id === proposal.proposalId).slice().reverse();
  const latest = reviews[0];
  const alreadySigned = proposal.status === "AWAITING_SECOND_APPROVAL" &&
    [...approvalChain].reverse().find(entry => entry.decision === "APPROVED")?.approverId === session.approverId;
  const nextStep = beyondAuthority ? "Hồ sơ thuộc cấp duyệt cao hơn. Bạn có quyền xem."
    : alreadySigned ? "Đã duyệt 1/2. Bạn đã hoàn thành lượt đầu. Hãy chờ một người khác có đủ thẩm quyền."
    : proposal.status === "AWAITING_SECOND_APPROVAL" ? "Một nhân viên khác cần kiểm tra và duyệt lượt hai."
    : proposal.status === "INVESTIGATING" && latest?.waiting ? "Chờ khách phản hồi trên trang theo dõi hoặc chuyển sang xem xét thủ công."
    : proposal.status === "INVESTIGATING" && ticket.state === "PENDING_HUMAN_REVIEW" ? latest?.blockers?.length
      ? "Chưa thể duyệt. Xem lý do bên dưới và kiểm tra lại dữ liệu hoặc mở hồ sơ xem xét thủ công."
      : "Ghi nguồn và kết quả xác minh để trình duyệt lại. Chỉ phân loại lại nếu loại khiếu nại bị sai."
    : proposal.status === "AWAITING_APPROVAL" ? latest?.gaps.length ? "Cấp duyệt cần làm rõ các điểm còn thiếu trước khi quyết định." : "Đối chiếu bằng chứng với chính sách và ghi căn cứ quyết định."
    : PROPOSAL_STATUS_LABEL[proposal.status];
  const [askCustomer, setAskCustomer] = useState(false);
  const [note, setNote] = useState("");
  const [newAmount, setNewAmount] = useState(String(proposal.amount));
  const [modal, setModal] = useState<Decision | null>(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const resolved = !["AWAITING_APPROVAL", "AWAITING_SECOND_APPROVAL"].includes(proposal.status);
  const locked = beyondAuthority || resolved || loading;

  const sla = useMemo(() => formatCountdown(proposal.slaDeadline), [proposal.slaDeadline]);
  const amountNumber = Number(newAmount.replace(/\D/g, ""));
  const amountChanged = amountNumber > 0 && amountNumber !== proposal.amount;

  function ask(decision: Decision) {
    setError("");
    if (!note.trim()) {
      setError("Ghi chú là bắt buộc: đây là căn cứ giải trình cho quyết định của bạn.");
      return;
    }
    if (decision === "modify" && !amountChanged) {
      setError("Nhập số tiền khác với đề xuất hiện tại trước khi điều chỉnh.");
      return;
    }
    setModal(decision);
  }

  async function confirm() {
    if (!modal) return;
    setSubmitting(true);
    try {
      await onDecision(modal, {
        note,
        ...(modal === "more" ? { askCustomer } : {}),
        newAmount: modal === "modify" ? amountNumber : undefined,
      });
      setModal(null);
      setNote("");
      setAskCustomer(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thực hiện được thao tác.");
      setModal(null);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="page case-page">
      <div className="case-topline">
        <button type="button" className="back-link" onClick={onBack}>
          ← Hàng chờ phê duyệt
        </button>
        <span className={sla.overdue ? "sla-overdue" : sla.urgent ? "sla-urgent" : undefined}>
          Hạn xử lý: <strong>{sla.label}</strong>
          {proposal.slaDeadline ? <small> · {formatDateTime(proposal.slaDeadline)}</small> : null}
        </span>
      </div>

      <div className="page-heading">
        <div>
          <span className="eyebrow">Hồ sơ quyết định</span>
          <h1>{ticket.category ? CATEGORY_LABEL[ticket.category] ?? "Xem xét khiếu nại" : "Xem xét khiếu nại"}</h1>
          <p>
            Yêu cầu {ticket.ticketId} · khách hàng {ticket.customerId ?? "—"} ·{" "}
            {ticket.category ? (CATEGORY_LABEL[ticket.category] ?? ticket.category) : "—"}
          </p>
        </div>
        <Badge
          tone={
            proposal.status === "EXECUTED" || proposal.status === "APPROVED"
              ? "success"
              : proposal.status === "REJECTED" || proposal.status === "EXECUTION_FAILED"
                ? "danger"
                : "info"
          }
        >
          {PROPOSAL_STATUS_LABEL[proposal.status]}
        </Badge>
      </div>

      {beyondAuthority ? (
        <div className="authority-banner" role="status">
          <span className="authority-icon" aria-hidden="true">
            !
          </span>
          <div>
            <strong>Hồ sơ vượt thẩm quyền phê duyệt của bạn</strong>
            <p>
              Bạn đang ở cấp {session.tier}. Hồ sơ {formatMoney(proposal.amount)} yêu cầu cấp{" "}
              {proposal.recommendedTier}. Hồ sơ vẫn nằm trong hàng chờ của cấp{" "}
              {proposal.recommendedTier} và không cần bạn chuyển tiếp.
            </p>
            <small>Bạn có thể xem toàn bộ hồ sơ để nắm tình huống, nhưng không thao tác được.</small>
          </div>
        </div>
      ) : null}

      <section className="staff-brief">
        <div><span className="eyebrow">Tóm tắt hồ sơ</span>
          <h2>{OPTION_LABEL[proposal.option] ?? "Đề xuất xử lý"} · {formatMoney(proposal.amount)}</h2>
          <p>Rủi ro {RISK_LABEL[proposal.riskScore].toLowerCase()} · Cấp duyệt {proposal.recommendedTier}</p>
        </div>
        <div><strong>Việc cần làm</strong><p>{nextStep}</p></div>
      </section>
      {reviews.map((review, index) => {
        const initial = review.action === "initial";
        if (initial && (index !== 0 || review.superseded || proposal.status !== "INVESTIGATING")) return null;
        return (
          <section className={initial ? "decision-card" : "decision-card supplement-report"} key={review.id}>
            {initial ? (
              <ul>{[...new Set([...(review.blockers ?? []), ...review.gaps])].map(reason =>
                <li key={reason}>{reason}</li>
              )}</ul>
            ) : <>
              <h2>{review.verified ? "Đã xác minh thủ công" : "Đối chiếu bổ sung"} · {formatDateTime(review.updated_at)}</h2>
              <blockquote className="customer-note">{review.reason}</blockquote>
              {review.initial_facts && <details><summary>Dữ liệu gốc trước khi khách phản hồi</summary>
                {[...review.initial_facts, ...(review.initial_gaps ?? [])].map((text, i) => <p key={i}>{text}</p>)}
              </details>}
              {review.reply && <p><strong>Khách giải trình</strong> · {review.reply}</p>}
              {review.related && <p>Khách đã chọn giao dịch để đối chiếu.</p>}
              {review.policy && <p><strong>Kết quả áp dụng quy tắc {review.policy.rule}</strong> · {review.policy.reason}</p>}
              {review.source && <p>Nguồn xác minh · {review.source} · {review.actor}</p>}
              {review.verified && <p>Đã ghi nhận căn cứ xác minh. Việc xác minh không tính là một lượt duyệt.</p>}
              <Findings review={review} />
            </>}
            {review.blockers?.length ? <strong>Đang chặn duyệt. Nhập ghi chú hoặc chuyển cấp không gỡ được các điều kiện bắt buộc.</strong> : null}
            {index === 0 && !review.superseded && review.proposal_id === proposal.proposalId && proposal.status === "INVESTIGATING" && !beyondAuthority && onFollowUp &&
              ["INVESTIGATING", "PENDING_HUMAN_REVIEW"].includes(ticket.state ?? "") && <>
                {!review.waiting && !review.blockers?.length && <Field label={ticket.category === "hoan_tien" && proposal.amount >= 5000000 ? "Nguồn xác minh thủ công · bắt buộc ghi xác nhận của nhà cung cấp" : "Nguồn xác minh thủ công"}>
                  <input value={source} maxLength={300} placeholder="Ví dụ: biên bản đối soát số 12 của nhà cung cấp" onChange={e => setSource(e.target.value)} />
                </Field>}
                <Field label="Kết quả xác minh hoặc lý do xử lý tiếp">
                  <textarea value={followNote} maxLength={1000} onChange={e => setFollowNote(e.target.value)} />
                </Field>
                <div className="page-actions">
                  {(review.waiting ? ["manual"] : [
                    ...(!review.blockers?.length ? ["verify"] : []), "partner", "ask",
                    ...(proposal.recommendedTier !== "L4" ? ["escalate"] : []),
                  ]).map(action =>
                    <Button key={action} variant="secondary" disabled={!followNote.trim() || (action === "verify" && !source.trim()) || submitting || loading} onClick={async () => {
                      setSubmitting(true); setError("");
                      try { await onFollowUp(review.id, action, followNote, action === "verify" ? source : undefined); setFollowNote(""); setSource(""); }
                      catch (err) { setError(err instanceof Error ? err.message : "Không xử lý được yêu cầu."); }
                      finally { setSubmitting(false); }
                    }}>{action === "verify" ? "Xác nhận đủ căn cứ và trình duyệt lại" : action === "ask" ? "Yêu cầu khách bổ sung" : action === "manual" ? "Dừng chờ và xem xét thủ công" : action === "partner" ? "Kiểm tra lại dữ liệu" : "Trình cấp cao hơn"}</Button>)}
                </div>
              </>}
            {review.action === "escalate" && <strong>Đã chuyển cấp để xem xét các điểm chưa rõ.</strong>}
            {index === 0 && review.proposal_id === proposal.proposalId && ["INVESTIGATING", "PENDING_HUMAN_REVIEW", "PENDING_APPROVAL"].includes(ticket.state ?? "") && (review.waiting ? <p>Đang chờ khách phản hồi trên trang theo dõi khiếu nại.</p>
              : review.outcome === "PENDING_HUMAN_REVIEW" && ticket.state === "PENDING_HUMAN_REVIEW"
                ? <a className="back-link" href={"/nhan-vien/khieu-nai/" + ticket.ticketId}>Mở hồ sơ xem xét thủ công →</a>
                : <p>Đã trình duyệt lại. Đối chiếu kết quả với yêu cầu trước khi quyết định.</p>)}
          </section>
        );
      })}

      {resolved && proposal.status !== "INVESTIGATING" && !beyondAuthority ? (
        <Alert tone="info" title="Hồ sơ đã có quyết định">
          Trạng thái hiện tại là “{PROPOSAL_STATUS_LABEL[proposal.status]}”. Không thể thao tác thêm
          trên hồ sơ này.
        </Alert>
      ) : null}

      <div className="case-layout">
        <div className="decision-column">
          <section className="decision-card conclusion-card">
            <span className="decision-index" aria-hidden="true">
              01
            </span>
            <div>
              <h2>Phân loại ban đầu</h2>
              {ticket.classification && !CLASSIFICATION_LABEL[ticket.classification] &&
                <details><summary>Mã phân loại</summary><code>{ticket.classification}</code></details>}
              <p className="decision-lead">
                {ticket.classification
                  ? (CLASSIFICATION_LABEL[ticket.classification] ?? "Cần kiểm tra phân loại trong hồ sơ gốc")
                  : "Hệ điều tra chưa đưa ra phân loại"}
              </p>
              <div className="inline-facts">
                <span>
                  Phương án đề xuất:{" "}
                  <strong>{OPTION_LABEL[proposal.option] ?? "Xem đề xuất trong hồ sơ gốc"}</strong>
                </span>
                <span>
                  Rủi ro: <strong>{RISK_LABEL[proposal.riskScore]}</strong>
                </span>
                <span>
                  Cờ gian lận: <strong>{fraudFlagLabel(proposal.fraudFlag)}</strong>
                </span>
              </div>
              {ticket.note ? <blockquote className="customer-note">“{ticket.note}”</blockquote> : null}
            </div>
          </section>

          <div className="decision-pair">
            <section className="decision-card">
              <span className="decision-index" aria-hidden="true">
                02
              </span>
              <div>
                <h2>Bằng chứng hệ thống</h2>
                <Evidence items={[...new Set([...proposal.evidence, ...ticket.evidence])]} />
              </div>
            </section>

            <section className="decision-card">
              <span className="decision-index" aria-hidden="true">
                03
              </span>
              <div>
                <h2>Căn cứ chính sách</h2>
                {policy.clauseCode ? (
                  <>
                    <details><summary>Mã điều khoản</summary><code>{policy.clauseCode}</code></details>
                    <p>{policy.citationInternal ?? "Không tra được nội dung điều khoản."}</p>
                    {policy.citationCustomer ? (
                      <details>
                        <summary>Câu chữ gửi khách hàng</summary>
                        <p>{policy.citationCustomer}</p>
                      </details>
                    ) : null}
                  </>
                ) : (
                  <p className="muted-note">Hồ sơ chưa gắn mã điều khoản chính sách.</p>
                )}
              </div>
            </section>
          </div>

          <section className="decision-card counter-card">
            <span className="decision-index" aria-hidden="true">
              04
            </span>
            <div>
              <h2>Phản chứng và rủi ro cần cân nhắc</h2>
              <ul className="risk-list">
                {riskFactors.map((factor) => (
                  <li key={factor.label}>
                    <Badge tone={riskTone(factor.level)}>{factor.label}</Badge>
                    <p>{factor.label === "Tín hiệu gian lận" ? fraudFlagLabel(proposal.fraudFlag) : factor.detail}</p>
                  </li>
                ))}
              </ul>
            </div>
          </section>

          <section className="proposal-card">
            <div>
              <span>Đề xuất từ hệ thống</span>
              <h2>{OPTION_LABEL[proposal.option] ?? "Xem đề xuất trong hồ sơ gốc"}</h2>
              <strong>{formatMoney(proposal.amount)}</strong>
            </div>
            <div className="proposal-meta">
              <span>
                Cấp duyệt yêu cầu <b>{proposal.recommendedTier}</b>
              </span>
              <span>
                Phê duyệt của người <b>bắt buộc</b>
              </span>
              {proposal.supersededProposalId ? (
                <span>
                  Thay thế <b>{proposal.supersededProposalId}</b>
                </span>
              ) : null}
            </div>
          </section>

          <section className="review-card">
            <h2>Quyết định của bạn</h2>
            <Field
              label="Ghi chú người duyệt"
              required
              hint="Ghi rõ căn cứ. Nội dung này được lưu vào nhật ký truy vết cùng danh tính của bạn."
            >
              <textarea
                rows={4}
                value={note}
                onChange={(event) => setNote(event.target.value)}
                disabled={locked}
                placeholder="Ví dụ: đã đối chiếu hai giao dịch cùng mã tham chiếu, xác nhận trùng lặp kỹ thuật."
              />
            </Field>

            <details className="modify-amount">
              <summary>Điều chỉnh số tiền hoàn</summary>
              <Field label="Số tiền mới" hint="Số tiền mới sẽ được định tuyến lại theo hạn mức phê duyệt.">
                <input
                  inputMode="numeric"
                  value={newAmount}
                  onChange={(event) => setNewAmount(event.target.value)}
                  disabled={locked}
                />
              </Field>
              <Button variant="secondary" onClick={() => ask("modify")} disabled={locked}>
                Lưu số tiền điều chỉnh
              </Button>
            </details>

            {error ? <Alert>{error}</Alert> : null}

            <div className="decision-actions">
              <Button onClick={() => ask("approve")} disabled={locked || alreadySigned}>
                Phê duyệt
              </Button>
              <Button variant="danger" onClick={() => ask("reject")} disabled={locked}>
                Từ chối
              </Button>
              <Button variant="secondary" onClick={() => ask("more")} disabled={locked}>
                Yêu cầu bổ sung
              </Button>
            </div>
          </section>
        </div>

        <aside className="timeline-card">
          <h2>Lịch sử hồ sơ</h2>

          {approvalChain.length ? (
            <ol className="approval-chain">
              {approvalChain.map((entry) => (
                <li key={entry.approvalId}>
                  <time>{formatDateTime(entry.decidedAt)}</time>
                  <strong>
                    {decisionLabel(entry.decision)} · cấp {entry.tier}
                  </strong>
                  <p>
                    {entry.approverId}
                    {entry.note ? ` — ${entry.note}` : ""}
                  </p>
                  {entry.amountAfter !== null && entry.amountBefore !== null ? (
                    <small>
                      {formatMoney(entry.amountBefore)} → {formatMoney(entry.amountAfter)}
                    </small>
                  ) : null}
                </li>
              ))}
            </ol>
          ) : (
            <p className="muted-note">Chưa có lượt phê duyệt nào trên hồ sơ này.</p>
          )}

          <h3>Quá trình xử lý</h3>
          <ol className="timeline-list">
            {timeline
              .slice()
              .reverse()
              .map((event) => (
                <li key={event.logId}>
                  <time>{formatDateTime(event.timestamp)}</time>
                  <strong>{actionText(event.action)}</strong>
                  <LogResult raw={event.outputSummary} action={event.action} />
                  <small>{actorKind(event.actor)}</small>
                </li>
              ))}
            {!timeline.length ? <li className="muted-note">Chưa có sự kiện nào được ghi.</li> : null}
          </ol>
          <p className="timeline-note">
            Mọi bước đều được ghi thêm mà không sửa, không xóa, đủ để dựng lại toàn bộ quyết định khi cần giải trình.
          </p>
        </aside>
      </div>

      {modal ? (
        <div className="modal-backdrop" role="presentation">
          <section className="modal" role="dialog" aria-modal="true" aria-labelledby="modal-title">
            <span className={`modal-mark modal-${modal}`} aria-hidden="true">
              {modal === "approve" ? "✓" : modal === "reject" ? "×" : "→"}
            </span>
            <h2 id="modal-title">{DECISION_COPY[modal].title}</h2>
            <p>{DECISION_COPY[modal].body}</p>
            {modal === "modify" ? (
              <p className="modal-amount">
                {formatMoney(proposal.amount)} → <strong>{formatMoney(amountNumber)}</strong>
              </p>
            ) : null}
            <blockquote>“{note}”</blockquote>
            {modal === "more" && <label>
              <input type="checkbox" checked={askCustomer} onChange={e => setAskCustomer(e.target.checked)} />
              {" "}Chờ khách giải trình hoặc chọn giao dịch liên quan. Ghi chú nội bộ sẽ được giữ kín.
            </label>}
            <div className="modal-actions">
              <Button variant="ghost" onClick={() => setModal(null)} disabled={submitting}>
                Quay lại
              </Button>
              <Button
                variant={modal === "reject" ? "danger" : "primary"}
                onClick={confirm}
                loading={submitting}
              >
                {DECISION_COPY[modal].confirm}
              </Button>
            </div>
          </section>
        </div>
      ) : null}
    </div>
  );
}
