export type RfpDecision = "approved" | "rejected" | "request_changes";

export type RfpSection = {
  department_id: string;
  owner: string;
  draft_content: string;
  approval_status: string;
  evaluation_results?: { draft_writer?: { mode?: string; fallback_reason?: string | null } };
};

export type RfpTicket = {
  ticket_id: string;
  status: string;
  created_at?: string;
  metadata: {
    client_name?: string | null;
    location?: string | null;
    service_type?: string | null;
    scope?: string | null;
    deadline?: string | null;
    budget_range?: string | null;
    decision_log?: { department_id: string; comment?: string | null }[];
    open_questions?: string[];
  };
  department_sections: RfpSection[];
  requires_ceo_approval: boolean;
  ceo_approval: { approval_status?: string; status?: string } | null;
  discard_reason: string | null;
  error_message: string | null;
  part3_status_history?: string[];
};

export type RfpSignoff = { departmentId: string; label: string; approver: string; status: string };

const DEPARTMENTS: Record<string, string> = {
  marketing: "Marketing",
  operaciones: "Operations",
  procurement: "Procurement",
  training: "Training",
  ceo: "CEO",
};

const STATUSES: Record<string, string> = {
  analyzing: "Reading the document",
  intake_complete: "Ready to draft",
  drafting: "Drafting",
  under_evaluation: "Checking the drafts",
  needs_human_review: "Needs review",
  waiting_for_approval: "Waiting for approval",
  done: "Approved",
  discarded: "Not an RFP we can answer",
  failed: "Could not be read",
};

const DECISIONS: Record<string, string> = {
  pending: "Pending",
  approved: "Approved",
  rejected: "Rejected",
  request_changes: "Changes requested",
};

export const departmentLabel = (id: string): string => DEPARTMENTS[id] ?? id;
export const statusLabel = (status: string): string => STATUSES[status] ?? status;
export const decisionLabel = (status: string): string => DECISIONS[status] ?? status;

/** Everyone who must sign. The CEO is listed only when the contract needs it. */
export function signoffs(ticket: RfpTicket): RfpSignoff[] {
  const rows = ticket.department_sections.map((section) => ({
    departmentId: section.department_id,
    label: departmentLabel(section.department_id),
    approver: section.owner,
    status: section.approval_status || "pending",
  }));
  if (ticket.requires_ceo_approval) {
    const ceo = ticket.ceo_approval ?? {};
    rows.push({
      departmentId: "ceo",
      label: departmentLabel("ceo"),
      approver: "Mariana Restrepo",
      status: ceo.approval_status ?? ceo.status ?? "pending",
    });
  }
  return rows;
}

export type NextStep = "wait" | "draft" | "start_approval" | "approve" | "document" | "none";

export function nextStep(ticket: RfpTicket): NextStep {
  switch (ticket.status) {
    case "analyzing":
      return "wait";
    case "intake_complete":
    case "drafting":
    case "under_evaluation":
      return "draft";
    case "waiting_for_approval":
    case "needs_human_review":
      return ticket.part3_status_history?.length ? "approve" : "start_approval";
    case "done":
      return "document";
    default:
      return "none";
  }
}

/** A section can be revised when its own approver, or the CEO, asked for changes. */
export function canRevise(ticket: RfpTicket, signoff: RfpSignoff): boolean {
  if (ticket.status !== "waiting_for_approval" || signoff.departmentId === "ceo") {
    return false;
  }
  const ceo = signoffs(ticket).find((row) => row.departmentId === "ceo");
  return signoff.status === "request_changes" || ceo?.status === "request_changes";
}

/** The CEO signs last, once no department is still pending or revising. */
export function canDecide(ticket: RfpTicket, signoff: RfpSignoff): boolean {
  if (ticket.status !== "waiting_for_approval" || signoff.status !== "pending") {
    return false;
  }
  return (
    signoff.departmentId !== "ceo" ||
    ticket.department_sections.every((section) => section.approval_status === "approved")
  );
}

export function lastComment(ticket: RfpTicket, departmentId: string): string {
  const entries = (ticket.metadata.decision_log ?? []).filter((entry) => entry.department_id === departmentId);
  return entries[entries.length - 1]?.comment ?? "";
}

/** Who wrote a section, in words an approver can act on. */
export function writerNote(section: RfpSection): string {
  const writer = section.evaluation_results?.draft_writer;
  if (writer?.mode === "ai") {
    return "Written by AI. Numbers in brackets point to the sources listed at the end. Check them before approving.";
  }
  if (writer?.mode === "staff") {
    return "Revised by staff.";
  }
  if (writer?.fallback_reason) {
    return "The AI draft could not be used, so this is the standard template.";
  }
  return "Standard template, not written by AI.";
}
