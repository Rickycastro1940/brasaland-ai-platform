import assert from "node:assert/strict";
import { describe, it } from "node:test";
import { canDecide, canRevise, nextStep, signoffs, writerNote, type RfpTicket } from "../src/lib/rfpFlow.ts";

const ticket = (overrides: Partial<RfpTicket> = {}): RfpTicket => ({
  ticket_id: "t1",
  status: "waiting_for_approval",
  metadata: {},
  department_sections: [
    { department_id: "marketing", owner: "Camila Ospina", draft_content: "", approval_status: "approved" },
  ],
  requires_ceo_approval: false,
  ceo_approval: {},
  discard_reason: null,
  error_message: null,
  ...overrides,
});

describe("RFP flow", () => {
  it("lists the CEO only when the contract needs it", () => {
    assert.deepEqual(signoffs(ticket()).map((row) => row.departmentId), ["marketing"]);
    const rows = signoffs(ticket({ requires_ceo_approval: true }));
    assert.deepEqual(rows.map((row) => row.departmentId), ["marketing", "ceo"]);
    assert.equal(rows[1]?.status, "pending");
  });

  it("asks for approval to be started before decisions are offered", () => {
    assert.equal(nextStep(ticket()), "start_approval");
    assert.equal(nextStep(ticket({ part3_status_history: ["waiting_for_approval"] })), "approve");
  });

  it("offers nothing on a discarded request and the document when done", () => {
    assert.equal(nextStep(ticket({ status: "discarded" })), "none");
    assert.equal(nextStep(ticket({ status: "done" })), "document");
  });

  it("opens a section for revision when its approver or the CEO asks for changes", () => {
    const [marketing] = signoffs(ticket());
    assert.ok(marketing);
    assert.equal(canRevise(ticket(), marketing), false);
    assert.equal(canRevise(ticket(), { ...marketing, status: "request_changes" }), true);
    const ceoAsked = ticket({ requires_ceo_approval: true, ceo_approval: { approval_status: "request_changes" } });
    assert.equal(canRevise(ceoAsked, marketing), true);
  });

  it("holds the CEO decision until every department has approved", () => {
    const waiting = ticket({
      requires_ceo_approval: true,
      department_sections: [{ ...ticket().department_sections[0]!, approval_status: "pending" }],
    });
    assert.deepEqual(signoffs(waiting).map((row) => canDecide(waiting, row)), [true, false]);
    const ready = ticket({ requires_ceo_approval: true });
    assert.deepEqual(signoffs(ready).map((row) => canDecide(ready, row)), [false, true]);
  });

  it("says who wrote each section, and never calls a template AI", () => {
    const base = ticket().department_sections[0]!;
    const by = (draft_writer: { mode?: string; fallback_reason?: string | null }) =>
      writerNote({ ...base, evaluation_results: { draft_writer } });
    assert.match(by({ mode: "ai" }), /^Written by AI/);
    assert.match(by({ mode: "template", fallback_reason: "unavailable" }), /could not be used/);
    assert.match(by({ mode: "staff" }), /staff/);
    assert.match(writerNote(base), /not written by AI/);
  });
});
