import { useCallback, useEffect, useState, type ChangeEvent } from "react";
import { AsyncPanel, Spinner } from "../components/AsyncState";
import { toUserFacingMessage } from "../lib/api";
import {
  decide,
  draftSections,
  getFinalDocument,
  getTicket,
  listTickets,
  startApproval,
  submitRevision,
  uploadRfp,
} from "../lib/rfp";
import {
  canDecide,
  canRevise,
  decisionLabel,
  departmentLabel,
  lastComment,
  nextStep,
  signoffs,
  statusLabel,
  writerNote,
  type RfpDecision,
  type RfpSignoff,
  type RfpTicket,
} from "../lib/rfpFlow";
import "./ProposalsPage.css";

const MAX_BYTES = 10 * 1024 * 1024;

function Facts({ ticket }: { ticket: RfpTicket }) {
  const { metadata } = ticket;
  const facts: [string, string | null | undefined][] = [
    ["Location", metadata.location],
    ["Service", metadata.service_type],
    ["Scope", metadata.scope],
    ["Deadline", metadata.deadline],
    ["Budget", metadata.budget_range],
  ];
  return (
    <dl className="rfp-facts">
      {facts.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd className={value ? undefined : "rfp-missing"}>{value || "Not found in the document"}</dd>
        </div>
      ))}
    </dl>
  );
}

function SignoffRow({
  signoff,
  draft,
  note,
  decidable,
  revisable,
  busy,
  onDecide,
  onRevise,
}: {
  signoff: RfpSignoff;
  draft: string;
  note: string;
  decidable: boolean;
  revisable: boolean;
  busy: boolean;
  onDecide: (signoff: RfpSignoff, decision: RfpDecision, comment: string) => void;
  onRevise: (signoff: RfpSignoff, draft: string) => void;
}) {
  const [comment, setComment] = useState("");
  const [revision, setRevision] = useState(draft);
  return (
    <li className="rfp-signoff">
      <div className="rfp-signoff__who">
        <strong>{signoff.label}</strong>
        <span>{signoff.approver}</span>
        <span className={`rfp-badge rfp-badge--${signoff.status}`}>{decisionLabel(signoff.status)}</span>
      </div>
      {note ? <p className="rfp-note">Comment: {note}</p> : null}
      {decidable ? (
        <div className="rfp-signoff__actions">
          <label>
            Comment
            <input value={comment} maxLength={500} onChange={(event) => setComment(event.target.value)} />
          </label>
          <button type="button" disabled={busy} onClick={() => onDecide(signoff, "approved", comment)}>
            Approve
          </button>
          <button
            type="button"
            className="rfp-quiet"
            disabled={busy}
            onClick={() => onDecide(signoff, "request_changes", comment)}
          >
            Request changes
          </button>
          <button
            type="button"
            className="rfp-quiet"
            disabled={busy}
            onClick={() => onDecide(signoff, "rejected", comment)}
          >
            Reject
          </button>
        </div>
      ) : null}
      {revisable ? (
        <div className="rfp-revision">
          <label>
            Revised section
            <textarea rows={10} value={revision} onChange={(event) => setRevision(event.target.value)} />
          </label>
          <button
            type="button"
            disabled={busy || !revision.trim() || revision === draft}
            onClick={() => onRevise(signoff, revision)}
          >
            Send revision for approval
          </button>
        </div>
      ) : null}
    </li>
  );
}

const draftOf = (ticket: RfpTicket, departmentId: string) =>
  ticket.department_sections.find((section) => section.department_id === departmentId)?.draft_content ?? "";

function TicketDetail({ ticket, onChange }: { ticket: RfpTicket; onChange: (ticket: RfpTicket) => void }) {
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [document, setDocument] = useState("");
  const step = nextStep(ticket);
  const id = ticket.ticket_id;

  const run = async (label: string, work: () => Promise<void>) => {
    setBusy(label);
    setError("");
    try {
      await work();
    } catch (problem) {
      setError(toUserFacingMessage(problem));
    } finally {
      setBusy("");
    }
  };
  const refresh = async () => onChange(await getTicket(id));

  const draft = () =>
    run("Drafting the sections", async () => {
      if (step === "draft") {
        await draftSections(id);
      }
      await startApproval(id);
      await refresh();
    });
  const record = (signoff: RfpSignoff, decision: RfpDecision, comment: string) =>
    run("Saving the decision", async () => {
      await decide(id, signoff, decision, comment);
      await refresh();
    });
  const revise = (signoff: RfpSignoff, revision: string) =>
    run("Sending the revision", async () => {
      await submitRevision(id, signoff.departmentId, revision);
      await refresh();
    });
  const openDocument = () =>
    run("Opening the document", async () => setDocument((await getFinalDocument(id)).markdown));

  const questions = ticket.metadata.open_questions ?? [];
  return (
    <section className="rfp-panel" aria-labelledby="rfp-detail-title">
      <header className="rfp-detail__head">
        <h3 id="rfp-detail-title">{ticket.metadata.client_name || "Client not found in the document"}</h3>
        <span className={`rfp-badge rfp-badge--${ticket.status}`}>{statusLabel(ticket.status)}</span>
      </header>
      {ticket.status === "discarded" || ticket.status === "failed" ? (
        <p>{ticket.discard_reason || "The document could not be read. Try a text-based PDF."}</p>
      ) : (
        <Facts ticket={ticket} />
      )}
      {ticket.requires_ceo_approval ? (
        <p className="rfp-note">This contract is above $50,000 a year, so the CEO must also approve it.</p>
      ) : null}
      {questions.length ? (
        <div>
          <h4>Ask the client</h4>
          <ul>
            {questions.map((question) => (
              <li key={question}>{question}</li>
            ))}
          </ul>
        </div>
      ) : null}
      {step === "draft" || step === "start_approval" ? (
        <button type="button" disabled={Boolean(busy)} onClick={draft}>
          {step === "draft" ? "Draft sections and send for approval" : "Send for approval"}
        </button>
      ) : null}
      {step === "approve" || step === "document" ? (
        <div>
          <h4>Approvals</h4>
          {signoffs(ticket).some((signoff) => signoff.status === "rejected") ? (
            <p className="rfp-note">A department rejected this request, so it will not become a final document.</p>
          ) : null}
          <ul className="rfp-signoffs">
            {signoffs(ticket).map((signoff) => (
              <SignoffRow
                key={`${signoff.departmentId}-${signoff.status}`}
                signoff={signoff}
                draft={draftOf(ticket, signoff.departmentId)}
                note={lastComment(ticket, signoff.departmentId)}
                decidable={canDecide(ticket, signoff)}
                revisable={canRevise(ticket, signoff)}
                busy={Boolean(busy)}
                onDecide={record}
                onRevise={revise}
              />
            ))}
          </ul>
        </div>
      ) : null}
      {step === "document" ? (
        <button type="button" disabled={Boolean(busy)} onClick={openDocument}>
          Open the approved document
        </button>
      ) : null}
      {busy ? <Spinner label={busy} /> : null}
      {error ? (
        <p className="rfp-error" role="alert">
          {error}
        </p>
      ) : null}
      {document ? <pre className="rfp-doc">{document}</pre> : null}
      {ticket.department_sections.some((section) => section.draft_content) ? (
        <div>
          <h4>Draft sections</h4>
          <p className="rfp-note">
            Internal drafts. Edit before sending to a client.
          </p>
          {ticket.department_sections.map((section) => (
            <details key={section.department_id}>
              <summary>{departmentLabel(section.department_id)}</summary>
              <p className="rfp-note">{writerNote(section)}</p>
              <pre className="rfp-doc">{section.draft_content}</pre>
            </details>
          ))}
        </div>
      ) : null}
    </section>
  );
}

export function ProposalsPage() {
  const [tickets, setTickets] = useState<RfpTicket[]>([]);
  const [selected, setSelected] = useState("");
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [error, setError] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState("");
  const [uploading, setUploading] = useState(false);

  const load = useCallback(async () => {
    try {
      setTickets((await listTickets()).tickets);
      setStatus("success");
    } catch (problem) {
      setError(toUserFacingMessage(problem));
      setStatus("error");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const reading = tickets.some((ticket) => ticket.status === "analyzing");
  useEffect(() => {
    if (!reading) {
      return;
    }
    const timer = window.setInterval(() => void load(), 2000);
    return () => window.clearInterval(timer);
  }, [reading, load]);

  const upload = async (event: ChangeEvent<HTMLInputElement>) => {
    const input = event.target;
    const file = input.files?.[0];
    if (!file) {
      return;
    }
    setUploadError("");
    if (file.size > MAX_BYTES) {
      setUploadError("The file is larger than 10 MB.");
      input.value = "";
      return;
    }
    setUploading(true);
    try {
      setSelected((await uploadRfp(file)).ticket_id);
      await load();
    } catch (problem) {
      setUploadError(toUserFacingMessage(problem));
    } finally {
      setUploading(false);
      input.value = "";
    }
  };

  const current = tickets.find((ticket) => ticket.ticket_id === selected);
  return (
    <div className="rfp">
      <header>
        <h2>RFP proposals</h2>
        <p className="rfp-note">Upload a catering request. Each department signs off before the document is final.</p>
      </header>
      <div className="rfp-panel">
        <label className="rfp-upload">
          Upload an RFP (PDF, Word or text, up to 10 MB)
          <input type="file" accept=".pdf,.docx,.txt,.md" disabled={uploading} onChange={upload} />
        </label>
        {uploading ? <Spinner label="Uploading" /> : null}
        {uploadError ? (
          <p className="rfp-error" role="alert">
            {uploadError}
          </p>
        ) : null}
      </div>
      <AsyncPanel status={status} loadingLabel="Loading requests" error={error} onRetry={() => void load()}>
        {tickets.length ? (
          <ul className="rfp-list">
            {tickets.map((ticket) => (
              <li key={ticket.ticket_id}>
                <button
                  type="button"
                  className="rfp-row"
                  aria-pressed={ticket.ticket_id === selected}
                  onClick={() => setSelected(ticket.ticket_id)}
                >
                  <span>{ticket.metadata.client_name || "Client not found"}</span>
                  <span className={`rfp-badge rfp-badge--${ticket.status}`}>{statusLabel(ticket.status)}</span>
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="rfp-note">No requests yet. Upload one to start.</p>
        )}
      </AsyncPanel>
      {current ? (
        <TicketDetail
          key={current.ticket_id}
          ticket={current}
          onChange={(next) =>
            setTickets((rows) => rows.map((row) => (row.ticket_id === next.ticket_id ? next : row)))
          }
        />
      ) : null}
    </div>
  );
}
