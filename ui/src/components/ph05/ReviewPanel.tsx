// PH-05 (WT-3): I3 review and sign-off of one work product. The review form posts ReviewRoundIn (the caller is the
// reviewer), the sign-off form posts ApprovalIn (the caller is the approver). Amendment A1 (ADR-092 §2.2, A-02): the
// authors are derived by PEEP from who created or changed the work product; the reviewer names no author. Independence
// and roles are enforced by the server and the database (migrations 0028, 0029); the page warns early where it can and
// shows every refusal as PEEP gave it.
import { useState, type FormEvent } from "react";
import { APPROVAL_ROLES, DECISIONS, ph05, SEVERITIES, VERDICTS, type Approval, type ApprovalIn, type ApprovalRole,
  type Decision, type Membership, type ReviewRound, type ReviewRoundIn, type Severity, type Verdict, type VModelItem } from "../../api";
import { Value, when } from "../../common";
import { gateWords, NotIndependentNowBadge, Refusal, releaseCheckKnown, short, SignOffNotCountingBadge, signOffNotCounting,
  type Rules } from "./shared";

const ACCEPTING: Verdict[] = ["ACCEPT", "ACCEPT_WITH_OBSERVATIONS"];
const VERDICT_TEXT: Record<Verdict, string> = { ACCEPT: "Accept", ACCEPT_WITH_OBSERVATIONS: "Accept with observations",
  REWORK_REQUIRED: "Rework required", REJECT: "Reject" };
const DECISION_TEXT: Record<Decision, string> = { APPROVED: "Approved", SELF_APPROVED: "Self-approved", REJECTED: "Rejected" };
const FINDING_ID = /^FND-[0-9]{3,}$/;
const REVIEW_REF = /^REV-WP-[0-9]{2}-[0-9]{3,}-[A-Z0-9]+(-[A-Z0-9]+)*-R[0-9]+$/;

export type People = Map<string, string>;
export const who = (people: People, id: string) => people.get(id) ?? short(id);

/** `rules`: "A", "B", or "UNKNOWN" (the design's profile is UNKNOWN): the forms then offer only what Mode B accepts. */
type Props = { revisionId: string; subject: VModelItem; rules: Rules; me: string | null; members: Membership[] | null;
  rounds: ReviewRound[]; approvals: Approval[]; onChanged: () => void };

/** The rounds and approvals of the subject, then the two forms. */
export function ReviewPanel(p: Props) {
  const people: People = new Map((p.members ?? []).map((m) => [m.user_id, m.display_name]));
  const rounds = p.rounds.filter((r) => r.subject_id === p.subject.entity_id).sort((a, b) => a.round - b.round);
  const approvals = p.approvals.filter((a) => a.subject_id === p.subject.entity_id);
  const latest = rounds.length > 0 ? rounds[rounds.length - 1] as ReviewRound : null;
  const known = releaseCheckKnown(p.rules, p.approvals);          // N-17: the design-wide answer, all sign-offs
  return (
    <>
      <h3>Review rounds</h3>
      {rounds.length === 0 ? <p className="muted">No review round recorded for this work product.</p>
        : rounds.map((r) => <Round key={r.id} r={r} people={people} latest={r === latest} known={known} />)}
      <ReviewForm {...p} nextRound={(latest?.round ?? 0) + 1} />
      <h3>Sign-off</h3>
      {approvals.length === 0 ? <p className="muted">No sign-off recorded for this work product.</p> : (
        <div className="hscroll"><table className="list" aria-label="Sign-offs">
          <thead><tr><th>Decision</th><th>Role</th><th>By</th><th>When</th><th>Rests on</th><th>Rationale</th></tr></thead>
          <tbody>
            {approvals.map((a) => (
              <tr key={a.id}>
                <td><span className={"badge st " + (a.decision === "APPROVED" ? "ok" : a.decision === "REJECTED" ? "bad" : "open")}>
                  {DECISION_TEXT[a.decision] ?? a.decision}</span>
                  {a.stale && <> <span className="badge suspect" title="The work product changed after the review this sign-off rests on">
                    ⚠ Stale</span></>}
                  {signOffNotCounting(a) && <> <SignOffNotCountingBadge /></>}</td>
                <td className="mono">{a.approval_role}</td>
                <td>{who(people, a.approver_id)}</td>
                <td className="small">{when(a.decided_at)}</td>
                <td className="small">{a.review_id ? roundName(rounds, a.review_id) : <span className="muted">no review named</span>}</td>
                <td><Value v={a.rationale} /></td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
      <SignOffForm {...p} rounds={rounds} latest={latest} known={known} />
    </>
  );
}

function roundName(rounds: ReviewRound[], id: string): string {
  const r = rounds.find((x) => x.id === id);
  return r ? `round ${r.round}` : "review " + short(id);
}

function notIndependentWhy(r: ReviewRound): string {
  if (r.author_basis === "DECLARED") return "The author was declared by the reviewer, not derived by PEEP";
  if (r.author_ids.length === 0) return "No author is recorded";
  return "The reviewer is among the authors";
}

function Round({ r, people, latest, known }: { r: ReviewRound; people: People; latest: boolean; known: boolean }) {
  const accepting = ACCEPTING.includes(r.verdict);
  return (
    <div className="card">
      <div className="actions tight">
        <strong>Round {r.round}</strong>
        {latest && <span className="badge">latest</span>}
        <span className={"badge st " + (accepting ? "ok" : r.verdict === "REJECT" ? "bad" : "open")}>{VERDICT_TEXT[r.verdict] ?? r.verdict}</span>
        {!r.independent
          ? <span className="badge st bad" title={notIndependentWhy(r)}>Not independent</span>
          : r.independent_now
            ? <span className="badge st ok" title="The reviewer is not among the authors PEEP derived">Independent (I3)</span>
            : <><span className="badge" title="The reviewer was not among the authors when the round was recorded">Independent when recorded</span>
              <NotIndependentNowBadge known={known} /></>}
        {r.review_ref && <span className="mono small">{r.review_ref}</span>}
      </div>
      <dl className="facts">
        <dt>{r.author_basis === "DECLARED" ? "Author (declared by the reviewer)" : "Authors (derived by PEEP)"}</dt>
        <dd>{r.author_ids.length === 0 ? <span className="unknown">UNKNOWN: no author recorded</span>
          : r.author_ids.map((a) => who(people, a)).join(", ")}
          {r.independent && !r.independent_now && <div className="small policy">The reviewer has since created or changed this
            work product or its ASIL and is now one of its authors (A-53): this round {known
              ? "no longer counts as independent for the Mode B release gate"
              : "would not count as independent for a Mode B release check"}. The work product needs a new review round by
            someone who is not an author.</div>}
          {r.author_basis === "DECLARED" && <div className="small policy">Recorded before PEEP derived the authors: this round
            is never independent and {gateWords(known)}. The work product needs a new review round.</div>}</dd>
        <dt>Reviewer</dt><dd>{who(people, r.reviewer_id)}</dd>
        <dt>Reviewed</dt><dd>{when(r.reviewed_at)}</dd>
        <dt>Summary</dt><dd><Value v={r.summary} /></dd>
      </dl>
      {r.findings.length === 0 ? <p className="muted small">No findings.</p> : (
        <div className="hscroll"><table className="list compact" aria-label={`Findings of round ${r.round}`}>
          <thead><tr><th>Finding</th><th>Severity</th><th>Statement</th><th>Required fix</th></tr></thead>
          <tbody>{r.findings.map((f) => (
            <tr key={f.finding_id}>
              <td className="mono">{f.finding_id}</td>
              <td><span className={"badge sev-" + f.severity.toLowerCase()}>{f.severity}</span></td>
              <td>{f.statement}</td>
              <td><Value v={f.required_fix} /></td>
            </tr>
          ))}</tbody>
        </table></div>
      )}
    </div>
  );
}

type Draft = { finding_id: string; severity: Severity | ""; statement: string; required_fix: string };

function ReviewForm({ revisionId, subject, rules, nextRound, onChanged }: Props & { nextRound: number }) {
  // nothing that is an engineering statement is pre-filled: verdict and severities start empty
  const [verdict, setVerdict] = useState<Verdict | "">("");
  const [ref, setRef] = useState("");
  const [summary, setSummary] = useState("");
  const [findings, setFindings] = useState<Draft[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [done, setDone] = useState<string | null>(null);

  const heavy = findings.some((f) => f.severity === "Blocker" || f.severity === "Major");
  const inconsistent = verdict !== "" && ACCEPTING.includes(verdict) && heavy;
  const findingsOk = findings.every((f) => FINDING_ID.test(f.finding_id) && f.severity !== "" && f.statement.trim() !== "")
    && new Set(findings.map((f) => f.finding_id)).size === findings.length;
  const refOk = ref === "" || REVIEW_REF.test(ref);
  const ready = verdict !== "" && findingsOk && refOk && !inconsistent;
  const edit = (i: number, patch: Partial<Draft>) => setFindings(findings.map((f, j) => (j === i ? { ...f, ...patch } : f)));

  async function on(e: FormEvent) {
    e.preventDefault();
    if (!ready) return;
    const body: ReviewRoundIn = { subject_kind: subject.entity_kind, subject_id: subject.entity_id, round: nextRound, verdict,
      findings: findings.map((f) => ({ finding_id: f.finding_id, severity: f.severity as Severity, statement: f.statement.trim(),
        ...(f.required_fix.trim() ? { required_fix: f.required_fix.trim() } : {}) })) };
    if (ref) body.review_ref = ref;
    if (summary.trim()) body.summary = summary.trim();
    setBusy(true);
    setError(null);
    setDone(null);
    try {
      const r = await ph05.postReview(revisionId, body);
      setDone(`Round ${r.round} recorded.`);
      setVerdict(""); setRef(""); setSummary(""); setFindings([]);
      onChanged();
    } catch (err) {
      setError(err as Error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card form wide" onSubmit={on} aria-label="Record a review round">
      <h3>Record review round {nextRound}</h3>
      <p className="small muted">You are recorded as the reviewer. PEEP stores the fingerprint of the work product as it is now
        and takes its authors from its own records of who created or changed it; you do not name them.</p>
      <div className={"banner " + (rules === "A" ? "note" : "warn")} role="note" aria-label="Independence">
        {rules === "A"
          ? "If you created or changed this work product, the round is recorded as not independent; it never satisfies an independent-review gate."
          : "Mode B: PEEP refuses the round if you created or changed this work product (REVIEW_INDEPENDENCE_VIOLATION), or if it has no recorded author (REVIEW_AUTHOR_UNKNOWN)."}
        {rules === "UNKNOWN" && " The profile of this design is UNKNOWN, so this page applies the Mode B rules; PEEP decides from the variant's history."}
      </div>
      <div className="row">
        <label className="stack"><span>Verdict</span>
          <select name="verdict" required value={verdict} onChange={(e) => setVerdict(e.target.value as Verdict | "")}>
            <option value="">Choose…</option>
            {VERDICTS.map((v) => <option key={v} value={v}>{VERDICT_TEXT[v]}</option>)}
          </select></label>
      </div>
      <label><span>Review reference (optional)</span>
        <input name="review_ref" value={ref} placeholder="REV-WP-05-003-UI-R1" aria-invalid={!refOk}
          onChange={(e) => setRef(e.target.value.trim())} /></label>
      <label><span>Summary (optional)</span>
        <textarea name="summary" rows={2} maxLength={4000} value={summary} onChange={(e) => setSummary(e.target.value)} /></label>
      {findings.map((f, i) => (
        <div className="finding-row" key={i} role="group" aria-label={`Finding ${i + 1}`}>
          <div className="row">
            <label className="stack narrow"><span>Finding id</span>
              <input value={f.finding_id} placeholder="FND-001" required aria-invalid={f.finding_id !== "" && !FINDING_ID.test(f.finding_id)}
                onChange={(e) => edit(i, { finding_id: e.target.value.trim() })} /></label>
            <label className="stack narrow"><span>Severity</span>
              <select value={f.severity} required onChange={(e) => edit(i, { severity: e.target.value as Severity | "" })}>
                <option value="">Choose…</option>
                {SEVERITIES.map((s) => <option key={s} value={s}>{s}</option>)}
              </select></label>
            <label className="stack"><span>Statement</span>
              <textarea rows={2} required maxLength={4000} value={f.statement} onChange={(e) => edit(i, { statement: e.target.value })} /></label>
          </div>
          <label className="stack"><span>Required fix (optional)</span>
            <textarea rows={1} maxLength={4000} value={f.required_fix} onChange={(e) => edit(i, { required_fix: e.target.value })} /></label>
          <div><button type="button" className="secondary" onClick={() => setFindings(findings.filter((_, j) => j !== i))}>Remove finding</button></div>
        </div>
      ))}
      <div><button type="button" className="secondary"
        onClick={() => setFindings([...findings, { finding_id: "", severity: "", statement: "", required_fix: "" }])}>Add a finding</button></div>
      {inconsistent && <div className="banner warn" role="alert">An accepting verdict cannot carry a Blocker or Major finding.
        Choose "Rework required" or "Reject", or change the findings.</div>}
      <button type="submit" disabled={busy || !ready}>{busy ? "Saving…" : "Record review round"}</button>
      {done && <div className="result ok" role="status">{done}</div>}
      <Refusal error={error} />
    </form>
  );
}

function SignOffForm({ revisionId, subject, rules, me, rounds, latest, known, onChanged }: Props & { latest: ReviewRound | null;
  known: boolean }) {
  const strict = rules !== "A";                  // Mode B, or UNKNOWN (never relaxed to Mode A)
  const [role, setRole] = useState<ApprovalRole | "">("");
  const [decision, setDecision] = useState<Decision | "">("");
  const [rationale, setRationale] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [done, setDone] = useState<string | null>(null);

  // a sign-off rests on the latest round, and only when that round accepts (ApprovalIn; ADR-089 §8)
  const basis = latest && ACCEPTING.includes(latest.verdict) ? latest : null;
  const iAmAuthor = me !== null && latest !== null && latest.author_ids.some((a) => a.toLowerCase() === me.toLowerCase());
  const notIndependent = latest !== null && ACCEPTING.includes(latest.verdict) && !latest.independent_now;
  const positive = decision === "APPROVED" || decision === "SELF_APPROVED";
  const ready = role !== "" && decision !== "" && !(strict && decision === "SELF_APPROVED");

  async function on(e: FormEvent) {
    e.preventDefault();
    if (role === "" || decision === "" || !ready) return;
    const body: ApprovalIn = { subject_kind: subject.entity_kind, subject_id: subject.entity_id, approval_role: role, decision };
    if (latest) body.review_id = latest.id;
    if (rationale.trim()) body.rationale = rationale.trim();
    setBusy(true);
    setError(null);
    setDone(null);
    try {
      const a = await ph05.postApproval(revisionId, body);
      setDone(`Sign-off recorded: ${DECISION_TEXT[a.decision] ?? a.decision}.`);
      setDecision(""); setRationale("");
      onChanged();
    } catch (err) {
      setError(err as Error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card form wide" onSubmit={on} aria-label="Sign off">
      <h3>Sign off this work product</h3>
      <p className="small muted">You are recorded as the approver.{" "}
        {latest ? <>The sign-off names review round {latest.round} ({VERDICT_TEXT[latest.verdict] ?? latest.verdict}).</>
          : <>No review round exists, so the sign-off names no review.</>}</p>
      {positive && !basis && (
        <div className="banner warn" role="alert">
          {rounds.length === 0 ? "There is no review round yet." : "The latest review round does not accept the work product."}{" "}
          An approval rests on the latest round with an accepting verdict; PEEP decides whether to take this one.
        </div>
      )}
      {strict && iAmAuthor && (
        <div className="banner warn" role="alert">You are among the authors PEEP recorded in the latest round. Mode B refuses an
          approver who created or changed the work product (REVIEW_INDEPENDENCE_VIOLATION).</div>
      )}
      {strict && notIndependent && (
        <div className="banner warn" role="alert">The latest round is not independent
          {latest?.independent ? " now (its reviewer has since become one of the authors)" : ""}
          {latest?.author_basis === "DECLARED" ? " (its author was declared by the reviewer)" : ""}. An approval resting on it{" "}
          {gateWords(known)}; the work product needs a new, independent review round.</div>
      )}
      <div className="row">
        <label className="stack"><span>Signing as</span>
          <select name="approval_role" required value={role} onChange={(e) => setRole(e.target.value as ApprovalRole | "")}>
            <option value="">Choose…</option>
            {APPROVAL_ROLES.map((r) => <option key={r} value={r}>{r}</option>)}
          </select></label>
        <label className="stack"><span>Decision</span>
          <select name="decision" required value={decision} onChange={(e) => setDecision(e.target.value as Decision | "")}>
            <option value="">Choose…</option>
            {DECISIONS.map((d) => (
              <option key={d} value={d} disabled={strict && d === "SELF_APPROVED"}>
                {DECISION_TEXT[d]}{strict && d === "SELF_APPROVED"
                  ? (rules === "B" ? " (not accepted in Mode B)" : " (not offered while the profile is UNKNOWN)") : ""}</option>
            ))}
          </select></label>
      </div>
      <label><span>Rationale (optional)</span>
        <textarea name="rationale" rows={2} maxLength={4000} value={rationale} onChange={(e) => setRationale(e.target.value)} /></label>
      <button type="submit" disabled={busy || !ready}>{busy ? "Saving…" : "Record sign-off"}</button>
      {done && <div className="result ok" role="status">{done}</div>}
      <Refusal error={error} />
    </form>
  );
}
