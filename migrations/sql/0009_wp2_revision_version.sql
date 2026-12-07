-- 0009 — revision version for the N.2 edit check (task UI-01a, N-115; owner answer OQ-1 "Add it in S2 with the UI",
-- tasks/CL-07b/DECISIONS.md; N-115 APPROVED 2026-12-08, tasks/UI-01/DECISIONS.md).
-- Compatibility: EXPAND (two columns added; existing rows start at version 1). Forward-only (Rev 3.0 M.9).
-- version: raised once per transaction that edits the revision's content or lifecycle (peep.revision.state_port).
-- version_tx: the transaction that last raised it, so several edits in one transaction raise it once.

SET ROLE peep_owner;
ALTER TABLE wp2.design_revision
  ADD COLUMN version bigint NOT NULL DEFAULT 1 CHECK (version >= 1),
  ADD COLUMN version_tx xid8;
RESET ROLE;
