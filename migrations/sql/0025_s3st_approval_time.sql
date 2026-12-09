-- 0025 — S3-ST: an approved component revision records when it was approved (leftover PR-S3COMP-023, PROPOSED).
-- Sources: Rev 3.0 H.3 (APPROVED_FOR_DESIGN after review); migration 0016 already pairs approval with approved_by.
-- The service sets approved_by and approved_at together (components/service.py approve); this check makes the database
-- refuse an approval without its time, or a time without an approval, written by SQL. The other half of PR-S3COMP-023
-- (an OPEN revision locked and approved in one UPDATE) is not a one-line check and stays open (register OI-155).
-- Numbered 0025; revises 0024 (S3-SEL). Compatibility: EXPAND (one CHECK; every row written by the service satisfies
-- it). Forward-only (M.9).

SET ROLE peep_owner;

ALTER TABLE comp.component_revision
  ADD CONSTRAINT component_revision_approved_at_check CHECK ((approval = 'APPROVED_FOR_DESIGN') = (approved_at IS NOT NULL));

RESET ROLE;
