// PH-05 (WT-3, amendment A1): members and their roles (ADR-092 §2.3; OWNER-ANSWERS-R1 A-03, A-19). A member holding
// APPROVER or ADMINISTRATOR may change other members' roles, never their own; PEEP refuses a change that leaves nobody
// holding APPROVER or ADMINISTRATOR (403 ROLE_CHANGE_REFUSED). The first holder is set at install, not here.
import { Fragment, useState } from "react";
import { get, ph05, ROLES, type Membership, type Role, type SessionInfo } from "../api";
import { Crumbs, useLoad } from "../common";
import { Refusal } from "../components/ph05/shared";
import { href } from "../route";

const ROLE_TEXT: Record<Role, string> = {
  AUTHOR: "writes work products (needed for every Mode B content write)",
  REVIEWER: "records review rounds",
  SAFETY_MANAGER: "reviews, and signs off work products of ASIL A to D",
  APPROVER: "signs off work products, sets an UNKNOWN design profile, changes other members' roles",
  ADMINISTRATOR: "changes other members' roles only; not a reviewer, approver or safety role",
};

/** The roles a caller needs to change other members' roles (A-03, A-19). */
export const ADMIN_ROLES: Role[] = ["APPROVER", "ADMINISTRATOR"];

export function MembersPage() {
  const members = useLoad(() => ph05.memberships(), "memberships");
  const session = useLoad(() => get<SessionInfo>("/session"), "session");
  const me = session.data?.user_id.toLowerCase() ?? null;
  const mine = me ? (members.data ?? []).find((m) => m.user_id.toLowerCase() === me) ?? null : null;
  const canAdmin = !!mine && mine.roles.some((r) => ADMIN_ROLES.includes(r));
  return (
    <section>
      <Crumbs><a href={href.projects()}>Projects</a></Crumbs>
      <h1>Members and roles</h1>
      <p className="small muted">A member holding APPROVER or ADMINISTRATOR may change the roles of other members, never their
        own. At least one member must keep APPROVER or ADMINISTRATOR. Mode B needs at least two members who are people.</p>
      <dl className="facts">{ROLES.map((r) => <Fragment key={r}><dt className="mono">{r}</dt><dd>{ROLE_TEXT[r]}</dd></Fragment>)}</dl>
      {members.loading && !members.data && <p className="muted">Loading…</p>}
      <Refusal error={members.error} />
      {members.data && !canAdmin && (
        <p className="small" role="note">You hold neither APPROVER nor ADMINISTRATOR{mine ? "" : " (you are not in the member list)"}, so
          the roles are shown read-only.</p>
      )}
      {members.data && members.data.length === 0 && <p className="muted">PEEP lists no members.</p>}
      {members.data && members.data.length > 0 && (
        <div className="hscroll"><table className="list" aria-label="Members">
          <thead><tr><th>Member</th><th>Roles</th><th></th></tr></thead>
          <tbody>{members.data.map((m) => (
            <MemberRow key={m.user_id} m={m} self={m.user_id.toLowerCase() === me} canAdmin={canAdmin} onChanged={members.reload} />
          ))}</tbody>
        </table></div>
      )}
    </section>
  );
}

function MemberRow({ m, self, canAdmin, onChanged }: { m: Membership; self: boolean; canAdmin: boolean; onChanged: () => void }) {
  const [roles, setRoles] = useState<Role[]>(m.roles);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<Error | null>(null);
  const [done, setDone] = useState(false);
  const editable = canAdmin && !self;
  const changed = roles.length !== m.roles.length || roles.some((r) => !m.roles.includes(r));

  async function save() {
    setBusy(true);
    setError(null);
    setDone(false);
    try {
      // the complete role set, in the contract's order (MembershipRolesIn replaces the stored set)
      await ph05.setRoles(m.user_id, ROLES.filter((r) => roles.includes(r)));
      setDone(true);
      onChanged();
    } catch (err) {
      setError(err as Error);
    } finally {
      setBusy(false);
    }
  }

  return (
    <tr>
      <td><strong>{m.display_name}</strong>{self && <span className="badge">you</span>}<div className="muted small mono">{m.user_id}</div></td>
      <td>
        <div role="group" aria-label={`Roles of ${m.display_name}`}>
          {ROLES.map((r) => (
            <label className="check" key={r}>
              <input type="checkbox" checked={roles.includes(r)} disabled={!editable || busy}
                onChange={(e) => setRoles(e.target.checked ? [...roles, r] : roles.filter((x) => x !== r))} />
              <span className="mono small">{r}</span>
            </label>
          ))}
        </div>
        {self && canAdmin && <p className="small muted">Nobody changes their own roles.</p>}
        {done && <div className="result ok" role="status">Roles saved.</div>}
        <Refusal error={error} />
      </td>
      <td>{editable && (
        <span className="actions tight">
          <button disabled={busy || !changed} onClick={() => void save()}>{busy ? "Saving…" : "Save roles"}</button>
          <button className="secondary" disabled={busy || !changed} onClick={() => { setRoles(m.roles); setError(null); }}>Undo</button>
        </span>
      )}</td>
    </tr>
  );
}
