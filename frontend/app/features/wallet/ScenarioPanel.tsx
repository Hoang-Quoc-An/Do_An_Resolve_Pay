"use client";

/** Deliberately opt-in demo aid; callers do not render it unless their public flag is enabled. */
export function ScenarioPanel({ value, onChange, transfer = false }: {
  value: string;
  onChange: (value: string) => void;
  transfer?: boolean;
}) {
  const options = transfer ? [
    ["normal", "Chuyển tiền bình thường"],
    ["blocked_before_debit", "Thất bại trước khi trừ tiền"],
    ["failed_after_debit", "Thất bại sau khi trừ tiền"],
    ["queued", "Đã trừ tiền, đang chờ xử lý"],
  ] : [["normal", "Bình thường"], ["timeout_after_debit", "Quá thời gian sau khi trừ tiền"], ["blocked_before_debit", "Chặn trước khi trừ"], ["double_click", "Bấm hai lần"], ["hold_unreleased", "Giữ tiền chưa giải tỏa"]];
  return <aside className="alert alert-info" aria-label="Công cụ mô phỏng">
    <strong>Công cụ mô phỏng — tạo dữ liệu thử nghiệm</strong>
    <p>Chọn kịch bản lỗi để tạo giao dịch thử nghiệm. Chế độ bình thường không gắn cờ mô phỏng.</p>
    <select aria-label="Kịch bản mô phỏng" value={value} onChange={(event) => onChange(event.target.value)}>
      {options.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
    </select>
  </aside>;
}
