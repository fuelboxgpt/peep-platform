# S1-R — result of the fixes after the final check (answer to `REVIEW_claude_r4.md`)

The final check (owner decision after round 3) found one regression made by the round 3 fix pass (PR-S1-301) and
three observations. All are fixed here. Suite: 709 passed; ruff clean on `src`, `tests`, `migrations`.

| Finding | Fix | Proof (each test fails with its fix removed — checked by reverting) |
|---|---|---|
| PR-S1-301 MINOR (regression of round 3) | The system run (`run_checks`) now reports CV-03 ERROR on a net whose member terminals come from net templates of different domains — the same source CV-04 uses for potentials, so it is computed from the final structure, whatever the binding order. A clash between nets whose terminals state no domain is reported again, in `validate_structure` and P5. | `test_301_a_domain_clash_through_a_binding_is_reported_by_the_system_run_and_listed_in_p5` (reviewer's case: DC links with swapped net domains, no potentials) |
| PR-S1-302 | Unified-net attributes are merged field by field: the smallest stated value per field; a value stated by only one merged net is kept. | `test_301_…` also asserts the unified rails keep potentials P and N (fails with the whole-triple rule) |
| PR-S1-303 | P5's `bind:` filter is tested (`test_202` compares P5's list across orders); the extra sys refresh in `declare_not_connected` is tested (`test_201` checks stored = fresh before `validate_structure`); `_p3` docstring corrected. | Both tests fail with their part removed |
| PR-S1-304 | DR-049 item 5 now records only the outcome ("same fingerprint") as the owner's decision and the mechanism as an implementation choice, with the corrected reason; title and Source row cover rounds 2 and 3. | Text |

PR-S1-204 (copy verification does not see merged markers) stays an accepted observation (RESULT_r3).

## Author self-check (tasks/README.md)

1. Requirements vs sources: each fix traced to `REVIEW_claude_r4.md`.
2. Claims vs code: re-read against the diff; DR-049's reason now matches the code (CV-03 and CV-04 both from templates).
3. Tests through the public path (`bind_ports`, `declare_not_connected`, `validate_structure`; P5's own function).
4. Owner decisions word for word: item 5 separates the owner's outcome from my mechanism.
5. Defect classes swept: every conflict `_unify` writes to a `bind:` scope (CV-03, CV-04) is now also reported by the
   system run; no other code writes `bind:` findings.
