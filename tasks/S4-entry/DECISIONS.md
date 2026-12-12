# S4-entry — owner decisions and instructions

| Item | Owner words / answer (date) | Recorded |
|---|---|---|
| Plan location | 2026-12-12, chat: "Execute the S4 Stage Plan (in this chat): Act as the stage planner following your repo's verified S4 rules and draft the briefs for `S4-TOPO` and `S4-NP`." (differs from S4-LOUT Q4 (a), which named a new chat with `stage-planner`) | `S4_PLAN.md` header |
| Status branch | 2026-12-12, chat: inspect `status/s2-stage-review`, "Do NOT merge it yet until I confirm" | **Merge into main** — owner, 2026-12-12 20:28 IST (chat). PR #43 opened 2026-12-12; owner merges |
| S-1 | Write the remaining S4 briefs now or each when its task starts? | **(a) each when its task starts** — owner, 2026-12-12 (card: "Accept all recommended") |
| S4-TOPO Q3 (a) | Adds a small task **S4-LDR** (OI-155 two-pass loader fix) before S4-TOPO; uses S4-FIX's ranges for OI-155 closure (DR-084) unless re-planned | plan §3 |
| T2 / N1 gates | 2026-12-12 chat: "pause to show me the T2 drawing and N1 formula for confirmation before writing code" | owner confirmation required before S4-VAR structure and before S4-NP code. Written up 2026-12-12 in `T2_N1_PROPOSAL.md`; **APPROVED by the owner 2026-12-13 01:10 IST** (rows below) |

## T2 / N1 confirmation (owner, chat, 2026-12-13 ~01:10 IST, after merging PR #44)

Owner words: "I confirm all T2-1 through T2-5 and N1-1 through N1-4 proposals as written in
`tasks/S4-entry/T2_N1_PROPOSAL.md`."

| Point | What is confirmed (as written in `T2_N1_PROPOSAL.md`) | Owner answer | Used by |
|---|---|---|---|
| T2-1 | Active NPC as a new cell `cell.anpc3l` under `inv.npc3l/active_npc`; `cell.npc3l` unchanged | **APPROVED** | S4-VAR |
| T2-2 | Active clamps S5/S6 are `pos.switch`, role CLAMP_PATH, `clamp_impl` = ACTIVE_SWITCH | **APPROVED** | S4-VAR |
| T2-3 | Active-NPC VALID states P, N, O_U, O_L, O_UL; interlocks of F.14 plus NOT(S1 AND S5), NOT(S4 AND S6); loss-balancing states prohibited in S4 | **APPROVED** | S4-VAR |
| T2-4 | T-type middle switch in anti-series with a common emitter (S2 collector on NP, S3 collector on MID, emitters at X[p]); interlocks NOT(S1 AND S4), NOT(S1 AND S3), NOT(S2 AND S4) | **APPROVED** | S4-VAR |
| T2-5 | T-type is its own topology `inv.ttype3l/common_emitter` (`cell.ttype3l`), not a variant of `inv.npc3l` | **APPROVED** | S4-VAR |
| N1-1 | Source of `np.balance_3l` 1.0.0: Pou, Pindado, Boroyevich, Rodríguez, IEEE TIE 52(6), 2005; closed form derived by Claude, checked by an independent script; "intended to follow" until checked against the paper text or a simulation (Part L) | **APPROVED** | S4-NP |
| N1-2 | TC-08 quantity: ΔV_np,pp/2 with ΔV_np,pp = m·Î·K(φ)/(ω₁·C_NP), compared with ΔV_np,max | **APPROVED** | S4-NP |
| N1-3 | Validity domain §2.3; MODEL_NOT_APPLICABLE for any modulation other than SPWM with PD carriers; OUT_OF_MODEL_RANGE outside the domain | **APPROVED** | S4-NP |
| N1-4 | Vectors from the independent script (KB-7) at the §2.4 angles plus the FIXTURE example | **APPROVED** | S4-NP |
