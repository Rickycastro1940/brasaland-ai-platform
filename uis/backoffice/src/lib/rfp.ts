import { apiRequest } from "./api";
import type { RfpDecision, RfpSignoff, RfpTicket } from "./rfpFlow";

const ticketPath = (id: string) => `/rfp/tickets/${encodeURIComponent(id)}`;

export const listTickets = () => apiRequest<{ tickets: RfpTicket[] }>("/rfp/tickets");
export const getTicket = (id: string) => apiRequest<RfpTicket>(ticketPath(id));
export const draftSections = (id: string) =>
  apiRequest<RfpTicket>(`${ticketPath(id)}/generate-response`, { method: "POST" });
export const startApproval = (id: string) =>
  apiRequest<RfpTicket>(`${ticketPath(id)}/start-approval`, { method: "POST" });
export const getFinalDocument = (id: string) =>
  apiRequest<{ markdown: string }>(`${ticketPath(id)}/final-document`);

export function uploadRfp(file: File): Promise<{ ticket_id: string }> {
  const body = new FormData();
  body.append("file", file);
  return apiRequest<{ ticket_id: string }>("/rfp/tickets", { method: "POST", body });
}

export function decide(
  id: string,
  signoff: RfpSignoff,
  decision: RfpDecision,
  comment: string,
): Promise<RfpTicket> {
  return apiRequest<RfpTicket>(`${ticketPath(id)}/approvals`, {
    method: "POST",
    body: JSON.stringify({
      department_id: signoff.departmentId,
      approver: signoff.approver,
      decision,
      comment: comment.trim() || null,
    }),
  });
}

export function submitRevision(id: string, departmentId: string, draft: string): Promise<RfpTicket> {
  return apiRequest<RfpTicket>(`${ticketPath(id)}/sections/${encodeURIComponent(departmentId)}/revision`, {
    method: "POST",
    body: JSON.stringify({ draft_content: draft }),
  });
}
