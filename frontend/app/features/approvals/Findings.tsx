import type { CaseDetail } from "../../../types";
import { formatMoney } from "../../../lib/format";
import { evidenceText, fraudText, statusText, summaryText } from "../../../lib/investigation";

type Review = NonNullable<CaseDetail["reviews"]>[number];

export function Evidence({ items }: { items: string[] }) {
  if (!items.length) return <p>Hệ thống không ghi nhận bằng chứng đối chiếu nào cho hồ sơ này.</p>;
  return <>
    <ul className="staff-evidence">{[...new Set(items)].map(item => (
      <li key={item}><small>{item.startsWith("form_declared_") ? "Khách khai · Chưa xác minh" : "Hồ sơ điều tra"}</small>
        <p>{evidenceText(item)}</p></li>
    ))}</ul>
    <details><summary>Xem dữ liệu kỹ thuật</summary>{items.map((item,i) => <p key={i}><code>{item}</code></p>)}</details>
  </>;
}

export function Findings({ review }: { review: Review }) {
  const rows = review.ledger_summary ?? [];
  const confirmation = review.confirmation_state;
  const technical = [...review.facts, ...review.gaps.filter(g => /(?:TX|GD)-/.test(g))];
  const advice = rows.some(row => row.refunded) ? "Kiểm tra bút toán hoàn đã có để tránh hoàn lần thứ hai."
    : review.fraud && review.fraud !== "none" ? "Đối chiếu cảnh báo với bộ phận kiểm soát rủi ro."
    : confirmation === "distinct" ? "Đối chiếu từng lần xác nhận với lời khai và đơn hàng của khách."
    : confirmation === "unknown" ? "Tra cứu lịch sử xác nhận. Nếu thiếu dữ liệu, cần nhân viên xác minh trước khi kết luận."
    : review.partner === "delayed" || review.partner === "timeout" ? "Yêu cầu ngân hàng đối soát lại trước khi kết luận."
    : null;
  const observed = review.facts.filter(s => s.startsWith("Lịch sử:") || s.startsWith("Khớp tham chiếu"));
  const checks: [string, string][] = [];
  if (confirmation) checks.push(["Xác nhận của khách", confirmation === "same" ? "Hai giao dịch dùng chung một lần xác nhận" :
    confirmation === "distinct" ? "Hai lần xác nhận riêng biệt" : "Chưa xác định được số lần xác nhận"]);
  if (review.matched != null) checks.push(["Đối chiếu giao dịch", review.matched ? "Khớp số tiền, mã tham chiếu và bên nhận" : "Chưa khớp đủ các tiêu chí"]);
  if (review.seconds != null) checks.push(["Khoảng cách thời gian", review.seconds.toLocaleString("vi-VN") + " giây"]);
  if (review.fraud) checks.push(["Kiểm tra rủi ro", fraudText[review.fraud] ?? "Cần xác minh"]);
  if (review.partner) checks.push(["Ngân hàng giả lập", evidenceText("partner_status_" + review.partner)]);
  return <>
    {review.assessment && <p className="finding-lead">{review.assessment}</p>}
    {rows.length > 0 && <div className="finding-scroll">
      <table className="finding-table">
        <caption>Đối chiếu sổ cái</caption>
        <thead><tr><th>Thông tin</th>{rows.map((_,i) => <th key={i}>{i ? "Giao dịch đối chiếu" : "Giao dịch khiếu nại"}</th>)}</tr></thead>
        <tbody>{["Số tiền", "Trạng thái", "Ghi nợ ví khách", "Ghi có khớp bên nhận", "Bút toán hoàn tiền"].map((label, i) =>
          <tr key={label}><th scope="row">{label}</th>{rows.map((row,j) =>
            <td key={j}>{[row.amount == null ? "Chưa rõ" : formatMoney(row.amount), statusText[row.status] ?? "Cần xác minh",
              row.debits + " bút toán", row.credits + " bút toán", row.refunded ? "Đã có" : "Chưa ghi nhận"][i]}</td>)}</tr>)}</tbody>
      </table>
    </div>}
    <dl className="finding-checks">{checks.map(([label,value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
    {observed.slice(0,1).map(text => <small key={text}>{text}</small>)}
    {review.gaps.length > 0 && <div className="finding-gaps"><strong>Cần xác minh trước khi quyết định</strong>
      <ul>{review.gaps.map((gap,i) => <li key={i}>{gap.replace(/(?:TX|GD)-[A-Za-z0-9-]+/g, id => {
        const n = review.facts.filter(f => f.includes("bút toán ghi nợ")).findIndex(f => f.startsWith(id + " ·"));
        return n === 0 ? "giao dịch gốc" : n === 1 ? "giao dịch đối chiếu" : id;
      })}</li>)}</ul></div>}
    {advice && <p><strong>Gợi ý xác minh</strong> · {advice}</p>}
    {!rows.length && !review.gaps.length && <p>Chưa có bảng đối chiếu cho lần kiểm tra này. Xem dữ liệu gốc trước khi quyết định.</p>}
    <details><summary>Xem dữ liệu kỹ thuật và mã tra cứu</summary>
      <p>Yêu cầu {review.id} · Nhân viên {review.actor}</p>
      {review.related && <p>Giao dịch khách chọn · {review.related}</p>}
      {technical.map((fact,i) => <p key={i}>{fact}</p>)}
    </details>
  </>;
}

export function LogResult({ raw, action }: { raw: string; action: string }) {
  return <><p>{summaryText(raw)}</p><details><summary>Chi tiết kỹ thuật</summary><code>{action} · {raw}</code></details></>;
}
