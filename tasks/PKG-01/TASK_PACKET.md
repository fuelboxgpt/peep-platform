# PKG-01 — Load the shipped knowledge packages at install (task packet)

| Field | Value |
|---|---|
| Stage | S2 (before UI-01) |
| Origin | Owner answer OQ-4 of CL-07b, "Install step loads them" (`tasks/CL-07b/DECISIONS.md`); started by the owner on 2026-12-07 (`DECISIONS.md` here) |
| Author | Claude (this session) |
| Review | one independent Claude review (owner instruction: one reviewer at a time); Codex at the S2 stage review |
| Status | APPROVED by the owner's card "Start package loading now" (2026-12-07, `DECISIONS.md`); rev 0.2 adds the owner's start-up rule "Start, but show a warning" |

## Problem

A local install made by CL-07b has no knowledge packages: N.2 has no publication route, and only the tests published
packages. Without packages no design can be started from the UI.

## Scope

1. `peep.knowledge.shipped.publish_shipped`: publishes every package file in `packages/fixtures/` for the local tenant,
   in dependency order (`requires`), one transaction per package. Same version + same content hash → `ALREADY_PUBLISHED`
   (nothing written); same version + other content → refused with `PACKAGE_IMMUTABLE` (S1 R-03: published packages
   never change). Command line: `python -m peep.knowledge.shipped`.
2. `peep.db.deploy.prepare` loads them after the identity bootstrap, so every container start loads new versions. Owner
   rule "Start, but show a warning": any package that cannot be loaded (refused, damaged file, missing dependency, any
   other error) is reported on the log, its dependants are not published, the others are, and the API starts; `/health`
   (`packages_complete`) and `GET /packages` (`shipped_complete`, `shipped_problems`) say the shipped set is incomplete.
3. Image: the Dockerfile copies `packages/fixtures`; `.dockerignore` no longer excludes it.
4. `GET /api/v1/packages` (NEW **N-110**, APPROVED by the owner 2026-12-07): the packages the tenant can use, each with its `label`
   and `fixture` (true when the label says FIXTURE). Read through a knowledge-module service
   (`peep.knowledge.catalogue`), cursor-paged like the other lists. Publication stays off the API.
5. Install guide: FIXTURE note, log lines, reload command. CI smoke test: six packages loaded, all flagged FIXTURE.

## Out of scope (stated)

* The FIXTURE flag on a design revision ("designs built on them are flagged") needs the revision read routes, which come
  with UI-01 (OQ-2/OQ-9). PKG-01 delivers the package-level flag that UI-01 builds on.
* SYSTEM-scope publication by a release role: the S1 packages are tenant copies (their labels say so, e.g. GC-02 for
  `sys.roots`). Loading as SYSTEM packages is a decision for the library work (OD-LIB-1, deferred).
* No package content is changed or added. No manufacturer or standard data is introduced.

## Acceptance

* Fresh database: six packages `PUBLISHED`, each after the packages it requires. Rerun: six `ALREADY_PUBLISHED`, nothing
  written. Changed content with an old version: `PACKAGE_IMMUTABLE`; its dependants not published; the others published;
  health and package list report incomplete. A damaged file and a dependency outside the directory are reported by name.
* `prepare` loads them; a second `prepare` (container restart) changes nothing.
* `GET /api/v1/packages` lists them with label and `fixture: true`; another tenant does not see them; pages are stable.
* Route map: `GET /api/v1/packages` → NEW N-110 (APPROVED); OpenAPI file regenerated; `pytest -q` passes; CI `stack` job passes
  with the extended smoke test.
