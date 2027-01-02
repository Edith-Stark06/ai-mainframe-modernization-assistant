# MMIM v3 Training Corpus Expansion

## 1. Summary

`dataset_version = mmim-v3` · `generator_version = mmim-v3-gen-v1` · built by
`app/dataset/mmim_builder.py::MMIMDatasetBuilder(strict_eligibility=True)` from
`app.dataset.corpus.load_training_corpus_v3()`.

This is a **corpus-SIZE expansion**, not a bug-fix regeneration of `mmim-v2`
(see `docs/MMIM_V2_DATASET_AUDIT.md`'s `mmim-gen-v2`…`v27` history, which are
all regenerations of the *same* frozen 45-source corpus). `mmim-v3` follows
the same pattern the original `mmim-v1` (18 sources) → `mmim-v2` (45 sources)
jump did: a new, parallel `dataset_version` namespace for a larger training
corpus. **`mmim-v2`'s own corpus, dataset files, and generator version are
never modified or touched by this work** — verified directly (`git status`
shows no change under `data/dataset/mmim-v2/` or `data/sources/phase6-v2/`,
and `tests/dataset/test_mmim_v2_dataset.py`'s full 649-assertion suite,
including its exact `351`/`167`/`45`/`226-71-54` pinned literals, passes
unmodified).

`load_training_corpus_v3()` = `load_training_corpus()` (the frozen mmim-v2
corpus) + 15 new, hand-written, MIT-licensed synthetic training-only COBOL
programs (`data/sources/mmim-v3/*.cbl`), strictly additive.

## 2. Motivation

`docs/TRAINING_EVAL_PROMPT_MISMATCH.md` §8 ("Remaining gaps") identified
**more training data** as a separate, not-yet-attempted lever after two
other experiments (the training/eval prompt-template fix, and a LoRA-rank
capacity increase) both concluded `INCONCLUSIVE` against the frozen
benchmark. This work is that experiment: does training on ~41% more
examples (226 → 319 in the `train` split), with every other hyperparameter
held identical to the proven `finetune-mmim-v2-smol.yaml` config, move the
benchmark metrics that matter (`parse_failure_rate`, `pass_rate`,
`hallucination_rate`)?

## 3. The 15 new sources

Each is a small, distinct business program, hand-written for this
repository, MIT-licensed, within the analyzer's already-proven-supported
COBOL subset (`IDENTIFICATION DIVISION`/`WORKING-STORAGE SECTION`/nested
`IF`/`ELSE`/`END-IF`, `COMPUTE`, `MOVE`) — deliberately staying inside
already-exercised grammar rather than reaching for new constructs, since
this is a dataset-size experiment, not a parser-fix cycle (per the
project's "don't fix unrelated gaps found along the way" convention).

| source_id | Domain | Difficulty |
|---|---|---|
| `v3_toll_calculator` | vehicle-class toll rate | MEDIUM |
| `v3_parking_fee` | duration-tiered parking fee | MEDIUM |
| `v3_return_policy` | days-since-purchase refund percentage | MEDIUM |
| `v3_student_gpa` | GPA-to-honor-status classification | MEDIUM |
| `v3_energy_tariff` | usage-tiered electricity tariff | MEDIUM |
| `v3_loyalty_points` | purchase-amount loyalty point award | MEDIUM |
| `v3_shipping_insurance` | declared-value insurance premium tier | DIFFICULT |
| `v3_overtime_pay` | hours-worked overtime pay calculation | MEDIUM |
| `v3_rental_deposit` | credit-score rental deposit multiple | MEDIUM |
| `v3_currency_fee` | exchange-amount tiered fee | MEDIUM |
| `v3_seat_upgrade` | loyalty-miles seat upgrade tier | DIFFICULT |
| `v3_water_usage_fee` | usage-tiered water billing | MEDIUM |
| `v3_membership_discount` | membership-years renewal discount | DIFFICULT |
| `v3_claim_payout` | severity-coded claim payout tier | MEDIUM |
| `v3_attendance_bonus` | days-absent attendance bonus | EASY |

Verified directly, not assumed: no exact or normalized-whitespace duplicate
among all 60 sources (SHA-256 comparison); zero overlap with
`BENCHMARK_SOURCE_IDS`.

## 4. Build results

| Metric | mmim-v2 (frozen) | mmim-v3 |
|---|---:|---:|
| Sources | 45 | 60 |
| Total examples | 351 | 466 |
| Skipped (task-level) | 9 | 14 |
| `train` split | 226 | 319 |
| `validation` split | 71 | 55 |
| `test` split | 54 | 92 |
| Leakage errors | 0 | 0 |
| Validation errors | 0 | 0 |

6 of the 14 skips are the 15 new sources' `VALIDATION_REASONING` task
(`v3_energy_tariff`, `v3_loyalty_points`, `v3_overtime_pay`,
`v3_rental_deposit`, `v3_toll_calculator`, `v3_water_usage_fee`): each
computes its output via `COMPUTE` from a runtime input variable rather than
`MOVE`-ing a fixed literal inside each `IF` branch, so the deterministic
behavioral-test extractor correctly has no fixed expected output to assert
— the same, already-documented scope limit as several `mmim-v2` sources
(`t_temp_convert`, `fx_perform_until`, …). The other 8 skips are exactly
`mmim-v2`'s own 8 ineligible-for-the-same-reason sources (see §5 below for
why the count is 8, not 9).

Determinism: rebuilding into a fresh scratch directory from the same corpus
and seed produces a byte-identical `all.jsonl`
(`sha256:4049a4e1…ea03bcc5d`), verified directly.

## 5. Side-finding (reproduced and reported, not fixed)

While diagnosing the skip list above, one discrepancy surfaced: `mmim-v2`'s
frozen `manifest.json` (generator `mmim-gen-v27`) lists
`t_inventory_reorder` as skipped for `VALIDATION_REASONING`
(`no_derivable_behavioral_tests`), but building that exact same source
through the **current** `MMIMDatasetBuilder` (same generator label,
`strict_eligibility=True`) now produces a real, 6-test
`VALIDATION_REASONING` example.

Root cause (reproduced directly, not assumed): commit `b299992`
("fix(behavioral): stop false test failures once ACCEPT programs run",
2026-09-30, `app/behavioral/extraction/extractor.py` +116 lines) changed
extraction eligibility logic in a way that incidentally makes
`t_inventory_reorder`'s compound condition
(`(NEEDS-REORDER-FLAG = 'Y') AND (SUGGESTED-ORDER-QTY < 50)`) newly
derivable. That commit landed **after** `mmim-v2`'s last regeneration and
was never followed by an `mmim-gen-v28` regeneration of `mmim-v2` — so the
on-disk `mmim-v2` dataset has silently drifted one source behind what its
own `generator_version` label would currently produce.

**This is not fixed here.** Per this repository's MMIM-cycle convention,
an independent gap discovered incidentally is reproduced and reported, not
patched inside an unrelated task — regenerating `mmim-v2` is its own
explicit, separate decision (and this expansion's `mmim-v3` build
correctly reflects *current* code for every one of its 60 sources, so
nothing about `mmim-v3`'s own correctness is affected; only the
cross-reference to `mmim-v2`'s frozen label is stale).

## 6. Quality gates

`black`, `ruff check`, `mypy app/dataset`, and the full `pytest` suite
(including the new `tests/dataset/test_mmim_v3_dataset.py` and the
unmodified `tests/dataset/test_mmim_v2_dataset.py`) were run after this
change; results are reported in the training run write-up this document
accompanies.

## 7. Training config

`configs/training/finetune-mmim-v3-smol.yaml` is byte-for-byte identical to
`configs/training/finetune-mmim-v2-smol.yaml` in every hyperparameter
(base model, LoRA rank/alpha/dropout/target modules, epochs, learning
rate, batch size, `max_sequence_length`, seed) — only `dataset_version`
and `dataset_manifest_hash` differ, isolating the dataset as the sole
changed variable for this experiment, per
`docs/TRAINING_EVAL_PROMPT_MISMATCH.md`'s one-variable-at-a-time
methodology.
