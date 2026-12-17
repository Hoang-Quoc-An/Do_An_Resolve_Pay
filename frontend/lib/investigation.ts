import { CLASSIFICATION_LABEL, describeAction, formatMoney, staffStateLabel } from "./format";

const labels: Record<string, string> = {
  tx_status_FAILED: "Giao dịch thất bại.",
  money_deducted_true: "Hệ thống ghi nhận ví đã bị trừ tiền.",
  money_deducted_false: "Hệ thống chưa ghi nhận khoản trừ tiền.",
  internal_dup_confirmed: "Hệ thống tìm thấy giao dịch khớp tiêu chí trùng nội bộ. Cần đối chiếu sổ cái.",
  merchant_dup_confirmed: "Có giao dịch khớp tiêu chí trùng phía đơn vị bán hàng. Cần xác minh với đơn vị này.",
  partner_status_delayed: "Ngân hàng đối tác đang xử lý chậm.",
  partner_status_on_time: "Ngân hàng đối tác báo xử lý đúng hạn.",
  partner_status_failed_at_partner: "Ngân hàng đối tác báo giao dịch thất bại.",
  partner_status_timeout: "Ngân hàng đối tác chưa phản hồi.",
  form_declared_service_delivered_true: "Khách khai đã nhận dịch vụ.",
  form_declared_service_delivered_false: "Khách khai chưa nhận dịch vụ.",
  form_declared_merchant_type_hoc_phi: "Khách chọn thanh toán học phí.",
  form_declared_merchant_type_hoa_don_dich_vu: "Khách chọn thanh toán hóa đơn dịch vụ.",
  form_declared_merchant_type_nap_dien_thoai: "Khách chọn nạp tiền điện thoại.",
  form_declared_merchant_type_ung_dung_ben_thu_ba: "Khách chọn ứng dụng bên thứ ba.",
  form_declared_merchant_type_khac: "Khách chọn dịch vụ khác.",
};
export const statusText: Record<string, string> = {
  SUCCESS: "Thành công", FAILED: "Thất bại", PROCESSING: "Đang xử lý", PENDING: "Đang chờ",
  DRAFT: "Đã lập dự thảo đề xuất", AWAITING_APPROVAL: "Chờ duyệt", REVERSED: "Đã đảo giao dịch",
};
export const fraudText: Record<string, string> = {
  none: "Chưa phát hiện dấu hiệu gian lận", suspected: "Có dấu hiệu nghi ngờ gian lận", confirmed: "Đã xác nhận gian lận",
};
export function evidenceText(raw: string): string {
  const key = raw.trim().replace(/_(True|False)$/, suffix => suffix.toLowerCase());
  if (Object.hasOwn(labels, key)) return labels[key];
  if (key.startsWith("matched_tx_")) return "Tìm thấy giao dịch khác để đối chiếu. Điều này chưa chứng minh ví bị trừ hai lần.";
  if (key.startsWith("partner_reference_")) return "Đã có mã tham chiếu để tra soát với đối tác.";
  return summaryText(raw);
}

export function actionText(action: string) {
  const title = describeAction(action);
  return /[_=]|^[A-Z.]+$/.test(title) ? "Ghi nhận bước xử lý" : title;
}

export function summaryText(raw: string) {
  const parts = Object.fromEntries(raw.split(";").map(item => item.trim().split("=", 2)));
  const result: string[] = [];
  const transition = raw.match(/([A-Z_]+)\s*(?:->|→)\s*([A-Z_]+)/);
  if (transition && staffStateLabel(transition[2]) !== transition[2]) result.push("Chuyển sang bước " + staffStateLabel(transition[2]).toLowerCase() + ".");
  if (parts.proposal_id && !parts.status) result.push("Đã liên kết hồ sơ với đề xuất xử lý.");
  const duplicate = parts.duplicate_confirmed?.toLowerCase();
  if (duplicate === "true") {
    result.push("Tìm thấy giao dịch khớp tiêu chí trùng.");
    if (Number(parts.duplicate_amount) > 0) result.push("Số tiền " + formatMoney(Number(parts.duplicate_amount)) + ".");
    if (/^\d+(\.\d+)?$/.test(parts.time_gap_seconds)) result.push("Cách nhau " + parts.time_gap_seconds + " giây.");
  } else if (duplicate === "false") result.push("Không tìm thấy giao dịch khớp tiêu chí trùng.");
  if (parts.status && Object.hasOwn(statusText, parts.status)) result.push(statusText[parts.status] + ".");
  else if (parts.status && staffStateLabel(parts.status) !== parts.status) result.push(staffStateLabel(parts.status));
  if (parts.fraud_flag && Object.hasOwn(fraudText, parts.fraud_flag)) result.push(fraudText[parts.fraud_flag] + ".");
  const risk = new Map([["low","thấp"],["medium","trung bình"],["high","cao"]]).get(parts.risk_score);
  if (risk) result.push("Mức rủi ro " + risk + ".");
  if (parts.partner_status) result.push(labels["partner_status_" + parts.partner_status] ?? "Chưa rõ kết quả đối soát.");
  if (/^\d+$/.test(parts.result_count)) result.push("Tìm thấy " + parts.result_count + " giao dịch.");
  if (parts.error_code) result.push(new Map([["TX_NOT_FOUND","Không tìm thấy giao dịch."],["PARTNER_TIMEOUT","Đối tác chưa phản hồi."],["NOT_OWNER","Giao dịch không thuộc khách hàng này."]]).get(parts.error_code) ?? "Không hoàn tất được bước kiểm tra.");
  if (parts.state && staffStateLabel(parts.state) !== parts.state) result.push(staffStateLabel(parts.state));
  if (parts.classification && Object.hasOwn(CLASSIFICATION_LABEL, parts.classification)) result.push(CLASSIFICATION_LABEL[parts.classification]);
  if (parts.workflow_version_id) result.push("Đã đối chiếu quy tắc trong phiên bản quy trình của hồ sơ.");
  if (result.length) return result.join(" ");
  if (Object.hasOwn(CLASSIFICATION_LABEL, raw)) return CLASSIFICATION_LABEL[raw];
  return /[_={}\[\]]|^[A-Z0-9-]+$/.test(raw) || !raw.trim() ? "Xem chi tiết kỹ thuật để kiểm tra kết quả gốc." : raw;
}
