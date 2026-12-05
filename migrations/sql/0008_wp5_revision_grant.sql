-- 0008 — WP5 has no code yet and reads no revision data; its read grant on wp2.design_revision goes (task S1-R,
-- review r3 PR-S1-208; owner decision "Remove now", 2026-12-06). A WP5 consumer will use WP2's state_port.
-- Compatibility: CONTRACT (read grant removed); no table or data change. Forward-only (Rev 3.0 M.9).

SET ROLE peep_owner;
REVOKE SELECT ON wp2.design_revision FROM peep_wp5;
RESET ROLE;
