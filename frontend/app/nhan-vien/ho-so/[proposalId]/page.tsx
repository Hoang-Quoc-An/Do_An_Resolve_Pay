"use client";

import { useParams, useRouter } from "next/navigation";
import { useCallback } from "react";
import {
  approveProposal,
  getCaseDetail,
  modifyProposalAmount,
  rejectProposal,
  requestMoreInfo,
  followUpReview,
} from "../../../../lib/api";
import { useAsyncData, useInterval } from "../../../../lib/hooks";
import type { StaffSession } from "../../../../types";
import { StaffShell } from "../../../components/StaffShell";
import { useToast } from "../../../components/Toast";
import { Alert, Button, Skeleton } from "../../../components/ui";
import { CaseDetail, type Decision } from "../../../features/approvals/CaseDetail";

const DECISION_MESSAGE: Record<Decision, string> = {
  approve: "Đã phê duyệt. Hệ thống đang tái kiểm tra trước khi chuyển tiền.",
  reject: "Đã ghi nhận quyết định từ chối.",
  more: "Đã gửi yêu cầu điều tra bổ sung.",
  modify: "Đã điều chỉnh số tiền và định tuyến lại cấp duyệt.",
};

function CaseView({ session, proposalId }: { session: StaffSession; proposalId: string }) {
  const router = useRouter();
  const toast = useToast();

  const loadCase = useCallback(
    () => getCaseDetail(proposalId, session.sessionToken),
    [proposalId, session.sessionToken],
  );
  const { data: detail, error, loading, reload } = useAsyncData(loadCase);

  useInterval(() => void reload(), detail?.reviews?.some(review => review.waiting) && !error ? 5000 : null);

  const decide = useCallback(
    async (decision: Decision, payload: { note: string; askCustomer?: boolean; newAmount?: number }) => {
      const actions: Record<Decision, () => Promise<unknown>> = {
        approve: () => approveProposal(proposalId, session, payload.note),
        reject: () => rejectProposal(proposalId, session, payload.note),
        more: () => requestMoreInfo(proposalId, session, payload.note, payload.askCustomer),
        modify: () => modifyProposalAmount(proposalId, session, payload.newAmount ?? 0, payload.note),
      };

      try {
        await actions[decision]();
      } catch (err) {
        await reload();
        throw err;
      }
      toast.success(DECISION_MESSAGE[decision]);
      await reload();
    },
    [proposalId, reload, session, toast],
  );

  if (error && !detail) {
    return (
      <div className="page">
        <Alert title="Không mở được hồ sơ">{error}</Alert>
        <div className="page-actions">
          <Button variant="secondary" onClick={() => router.push("/nhan-vien")}>
            Về hàng chờ
          </Button>
        </div>
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="page">
        <Skeleton lines={10} />
      </div>
    );
  }

  return (
    <CaseDetail
      detail={detail}
      session={session}
      loading={loading}
      onBack={() => router.push("/nhan-vien")}
      onDecision={decide}
      onFollowUp={async (requestId, action, note, source) => {
        await followUpReview(proposalId, session, requestId, action, note, source);
        await reload();
      }}
    />
  );
}

export default function StaffCasePage() {
  const params = useParams<{ proposalId: string }>();
  const proposalId = String(params?.proposalId ?? "");
  return (
    <StaffShell>{(session) => <CaseView session={session} proposalId={proposalId} />}</StaffShell>
  );
}
