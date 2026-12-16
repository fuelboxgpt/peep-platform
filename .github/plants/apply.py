"""Reviewer's planted defects for REV-WP-05-003-UI-R2. Scratch branch only; never merged.

usage: python .github/plants/apply.py <PLANT-ID>
Each plant is one exact text replacement that must match exactly once, so a plant that did not apply fails the job
instead of being counted as "survived". CONTROL applies nothing.
"""
import pathlib
import sys

U = "ui/src/"
C = U + "components/ph05/"
PLANTS = {
    # ---- the author's D-1 .. D-8 (RESPONSE_r2.md section 4)
    "D-1": (C + "ReviewPanel.tsx", "    if (ref) body.review_ref = ref;\n",
            "    if (ref) body.review_ref = ref;\n    (body as unknown as Record<string, unknown>).author_id = subject.entity_id;\n"),
    "D-2": (C + "ReviewPanel.tsx", ": r.author_ids.map((a) => who(people, a)).join(\", \")}",
            ": r.author_ids.slice(0, 1).map((a) => who(people, a)).join(\", \")}"),
    "D-3": (C + "ReviewPanel.tsx", "const strict = rules !== \"A\";", "const strict = rules === \"B\";"),
    "D-4": (C + "RevisionProfile.tsx", "const needsRef = profile === \"GENERAL_PE\" && history !== false;",
            "const needsRef = false;"),
    "D-5": (C + "RevisionProfile.tsx", "useState<ComplianceProfile | null>(null)",
            "useState<ComplianceProfile | null>(\"GENERAL_PE\")"),
    "D-6": (C + "Assumptions.tsx", "ph05.addAssumption(rev.revision_id, body, ifMatch)",
            "ph05.addAssumption(rev.revision_id, body, \"\")"),
    "D-7": (U + "pages/Members.tsx", "const editable = canAdmin && !self;", "const editable = canAdmin;"),
    "D-8": (U + "pages/VModel.tsx", "{rules !== \"A\" && (", "{true && ("),
    # ---- the reviewer's own
    "R-01": (C + "ReviewPanel.tsx", "    if (latest) body.review_id = latest.id;\n", ""),
    "R-02": (C + "ReviewPanel.tsx", "        {r.independent\n", "        {r.independent || r.author_basis === \"DERIVED\"\n"),
    "R-03": (C + "ReviewPanel.tsx", "latest.author_ids.some((a) => a.toLowerCase() === me.toLowerCase())",
             "latest.author_ids.every((a) => a.toLowerCase() === me.toLowerCase())"),
    "R-04": (C + "ReviewPanel.tsx", "      {strict && notIndependent && (",
             "      {strict && notIndependent && latest?.author_basis === \"DECLARED\" && ("),
    "R-05": (C + "ReviewPanel.tsx", "nextRound={(latest?.round ?? 0) + 1}", "nextRound={1}"),
    "R-06": (C + "RevisionProfile.tsx", " && rationale.trim() !== \"\" && refOk;", " && refOk;"),
    "R-07": (C + "RevisionProfile.tsx", "const refOk = ref === \"\" ? !needsRef : DECISION_REF.test(ref);",
             "const refOk = ref === \"\" ? !needsRef : true;"),
    "R-08": (C + "Gate.tsx", "const list = board.release_blockers.map(parseBlocker);",
             "const list = board.release_blockers.map(parseBlocker).filter((x) => x.code);"),
    "R-09": (C + "Assumptions.tsx", "const editable = rev.state === \"DRAFT\";", "const editable = true;"),
    "R-10": (U + "pages/VModel.tsx", "{b && b.asil_level === \"SEooC\" && rev.data && ", "{b && rev.data && "),
    "R-11": (U + "pages/Members.tsx", "export const ADMIN_ROLES: Role[] = [\"APPROVER\", \"ADMINISTRATOR\"];",
             "export const ADMIN_ROLES: Role[] = [\"APPROVER\"];"),
    "R-12": (U + "pages/Members.tsx", "e.target.checked ? [...roles, r] : roles.filter((x) => x !== r)",
             "e.target.checked ? [...roles, r] : roles"),
    "R-13": (C + "shared.tsx", ": <span className=\"badge mode-unknown\">ASIL UNKNOWN</span>)}",
             ": <span className=\"badge asil\">QM</span>)}"),
    "R-14": (C + "StageBoard.tsx", "const modeB = rulesOf(board.compliance_profile) !== \"A\";",
             "const modeB = rulesOf(board.compliance_profile) === \"B\";"),
    "R-15": (U + "pages/Reviews.tsx", "{b && rules === \"A\" && <p className=\"small muted\">Mode A: self-approval",
             "{b && rules !== \"B\" && <p className=\"small muted\">Mode A: self-approval"),
    "R-16": (U + "api.ts", "{ ifMatch });\n    return true;", "{});\n    return true;"),
}


def main() -> int:
    plant = sys.argv[1]
    if plant == "CONTROL":
        print("CONTROL: nothing planted")
        return 0
    path, old, new = PLANTS[plant]
    p = pathlib.Path(path)
    text = p.read_text(encoding="utf-8")
    n = text.count(old)
    if n != 1:
        print(f"{plant}: pattern found {n} times in {path}; the plant was NOT applied", file=sys.stderr)
        return 2
    p.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
    print(f"{plant}: planted in {path}\n  - {old!r}\n  + {new!r}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
