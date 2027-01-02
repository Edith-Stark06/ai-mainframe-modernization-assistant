"""
The Phase 6 controlled source corpus (#118).

Assembles :class:`SourceRecord` objects from:

* the repository's own MIT-licensed test fixtures (``repository_fixture``);
* synthetic programs written for Phase 6 (``synthetic``);
* the ``tests/golden/*.java`` pairs as reviewed / executable-verified
  ``cobol_to_java`` labels.

Provenance and licensing for every entry are documented in
``data/sources/phase6/SOURCES.md`` and ``data/sources/phase6-v2/SOURCES.md``.
No external / unverified material is included.

**Training vs evaluation corpus.** ``load_phase6_corpus`` is the full
corpus that produced both ``phase6-v1`` *and* ``benchmark-v1`` — they
overlap, which is why #121's leakage guard rejects ``phase6-v1``.
``load_training_corpus`` returns a corpus that is **source-disjoint from
the benchmark**: the three original programs the benchmark never used,
plus dedicated synthetic training-only programs. ``load_evaluation_corpus``
returns exactly the held-out programs the benchmark is built from. The
partition is::

    load_phase6_corpus()  ==  load_training_corpus()  ⊍  load_evaluation_corpus()  \\
                              (minus the v2-only synthetic additions)

and by construction::

    {r.source_id for r in load_training_corpus()} ∩ BENCHMARK_SOURCE_IDS == ∅
"""

from __future__ import annotations

from pathlib import Path

from app.dataset.builder import SourceRecord
from app.dataset.schema import Difficulty, Provenance

__all__ = [
    "BENCHMARK_SOURCE_IDS",
    "REPO_ROOT",
    "load_evaluation_corpus",
    "load_phase6_corpus",
    "load_training_corpus",
    "load_training_corpus_v3",
]

REPO_ROOT = Path(__file__).resolve().parents[2]
_SYN_DIR = REPO_ROOT / "data" / "sources" / "phase6"
_V2_SYN_DIR = REPO_ROOT / "data" / "sources" / "phase6-v2"
_V3_SYN_DIR = REPO_ROOT / "data" / "sources" / "mmim-v3"

_MIT = "MIT"

#: The source programs the frozen ``benchmark-v1`` (#119) is built from —
#: see ``app/benchmark/curated.py::_SPEC``. These are **held out
#: permanently**: no training dataset may contain them.
#: ``tests/dataset/test_benchmark_separation.py`` asserts this set equals
#: the source ids actually present in ``data/benchmark/benchmark-v1/``.
BENCHMARK_SOURCE_IDS: frozenset[str] = frozenset(
    {
        "fx_hello_world",
        "fx_move_display",
        "fx_arithmetic",
        "fx_if_else",
        "fx_call",
        "fx_eligibility",
        "fx_complex_proc",
        "fx_highly_coupled",
        "fx_acctbatch",
        "fx_unsupported",
        "fx_file_processing",
        "fx_incomplete",
        "syn_status_machine",
        "syn_limit_check",
        "syn_misleading_names",
        "syn_misleading_comments",
        "syn_ambiguous_question",
    }
)

# (source_id, repo-relative path, difficulty, golden-java repo-relative path or None)
_FIXTURES: tuple[tuple[str, str, Difficulty, str | None], ...] = (
    ("fx_hello_world", "tests/fixtures/hello_world.cbl", Difficulty.EASY, None),
    (
        "fx_move_display",
        "tests/golden/move_display.cbl",
        Difficulty.EASY,
        "tests/golden/move_display.java",
    ),
    (
        "fx_arithmetic",
        "tests/golden/arithmetic.cbl",
        Difficulty.EASY,
        "tests/golden/arithmetic.java",
    ),
    (
        "fx_if_else",
        "tests/golden/if_else.cbl",
        Difficulty.MEDIUM,
        "tests/golden/if_else.java",
    ),
    (
        "fx_call",
        "tests/golden/call.cbl",
        Difficulty.MEDIUM,
        "tests/golden/call.java",
    ),
    (
        "fx_perform_until",
        "tests/golden/perform_until.cbl",
        Difficulty.MEDIUM,
        "tests/golden/perform_until.java",
    ),
    (
        "fx_combined",
        "tests/golden/combined_program.cbl",
        Difficulty.DIFFICULT,
        "tests/golden/combined_program.java",
    ),
    (
        "fx_eligibility",
        "tests/fixtures/phase4/eligibility_rules.cbl",
        Difficulty.MEDIUM,
        None,
    ),
    (
        "fx_simple_proc",
        "tests/fixtures/phase5/simple_procedural.cbl",
        Difficulty.MEDIUM,
        None,
    ),
    (
        "fx_complex_proc",
        "tests/fixtures/phase5/complex_procedural.cbl",
        Difficulty.DIFFICULT,
        None,
    ),
    (
        "fx_highly_coupled",
        "tests/fixtures/phase5/highly_coupled.cbl",
        Difficulty.DIFFICULT,
        None,
    ),
    (
        "fx_file_processing",
        "tests/fixtures/phase5/file_processing.cbl",
        Difficulty.ADVERSARIAL,
        None,
    ),
    (
        "fx_unsupported",
        "tests/fixtures/phase5/unsupported_syntax.cbl",
        Difficulty.ADVERSARIAL,
        None,
    ),
    (
        "fx_incomplete",
        "tests/fixtures/phase5/incomplete_parsing.cbl",
        Difficulty.ADVERSARIAL,
        None,
    ),
    (
        "fx_acctbatch",
        "workspace/2e87036d-b90e-488f-b199-3162eb7c1c7e/complex_acctbatch.cbl",
        Difficulty.DIFFICULT,
        None,
    ),
)

# (source_id, filename under data/sources/phase6/, difficulty, note)
_SYNTHETIC: tuple[tuple[str, str, Difficulty, str], ...] = (
    (
        "syn_status_machine",
        "status_machine.cbl",
        Difficulty.MEDIUM,
        "status-transition rules",
    ),
    (
        "syn_misleading_names",
        "misleading_names.cbl",
        Difficulty.ADVERSARIAL,
        "identifier WS-FRAUD-SCORE is only a loop counter",
    ),
    (
        "syn_misleading_comments",
        "misleading_comments.cbl",
        Difficulty.ADVERSARIAL,
        "a comment claims a discount rule the code never applies",
    ),
    (
        "syn_ambiguous_question",
        "ambiguous_question.cbl",
        Difficulty.ADVERSARIAL,
        "used with a question that is not answerable from the source",
    ),
    (
        "syn_limit_check",
        "limit_check.cbl",
        Difficulty.MEDIUM,
        "numeric limit-check rule",
    ),
)

#: Training-only synthetic programs for ``phase6-v2`` (#118 rebuild).
#: Hand-written for this repository, MIT-licensed, documented in
#: ``data/sources/phase6-v2/SOURCES.md``. Each is a distinct small
#: business program (payroll, inventory, lending, grading, shipping,
#: fees, …) within the analyzer's supported COBOL subset. They exist so a
#: benchmark-disjoint training split has real source diversity — never to
#: pad a source count. source_id is ``t_<filename stem>``.
# (filename under data/sources/phase6-v2/, difficulty, note)
_TRAINING_SYNTHETIC: tuple[tuple[str, Difficulty, str], ...] = (
    (
        "payroll_net_pay.cbl",
        Difficulty.MEDIUM,
        "gross-to-net payroll with a tax bracket",
    ),
    ("reorder_point.cbl", Difficulty.MEDIUM, "inventory reorder-point decision"),
    (
        "loan_balance.cbl",
        Difficulty.DIFFICULT,
        "loan amortisation loop (PERFORM UNTIL)",
    ),
    ("grade_letter.cbl", Difficulty.MEDIUM, "score-to-letter-grade nested IF"),
    ("shipping_zone.cbl", Difficulty.MEDIUM, "weight/zone shipping cost"),
    (
        "account_validate.cbl",
        Difficulty.DIFFICULT,
        "two external CALLs then a nested accept/hold/reject decision",
    ),
    ("discount_tier.cbl", Difficulty.MEDIUM, "customer-tier discount schedule"),
    (
        "overdraft_fee.cbl",
        Difficulty.MEDIUM,
        "overdraft fee with an extra-days surcharge",
    ),
    ("temp_convert.cbl", Difficulty.EASY, "Celsius-to-Fahrenheit arithmetic"),
    ("late_fee.cbl", Difficulty.MEDIUM, "days-overdue late-fee schedule"),
    ("interest_accrue.cbl", Difficulty.DIFFICULT, "daily interest accrual loop"),
    ("bonus_calc.cbl", Difficulty.MEDIUM, "sales-tier bonus with a rating flag"),
    ("credit_limit.cbl", Difficulty.MEDIUM, "income/score credit-limit decision"),
    ("vacation_accrual.cbl", Difficulty.MEDIUM, "years-of-service vacation accrual"),
    ("stock_alert.cbl", Difficulty.MEDIUM, "price-change alert flag"),
    # Category A: Rule-Dense Business Programs (8)
    (
        "loan_underwrite.cbl",
        Difficulty.DIFFICULT,
        "multi-tier loan underwriting decision matrix",
    ),
    (
        "insurance_claim.cbl",
        Difficulty.DIFFICULT,
        "insurance claim fraud risk and tiered payout",
    ),
    (
        "tax_withhold.cbl",
        Difficulty.DIFFICULT,
        "progressive income tax withholding bracket calculation",
    ),
    (
        "pricing_tier.cbl",
        Difficulty.MEDIUM,
        "volume and tier-based pricing discount engine",
    ),
    (
        "account_eligibility.cbl",
        Difficulty.MEDIUM,
        "banking account eligibility and overdraft rules",
    ),
    (
        "payroll_deduct.cbl",
        Difficulty.MEDIUM,
        "payroll benefits, 401k match, and union deduction rules",
    ),
    (
        "credit_approval.cbl",
        Difficulty.DIFFICULT,
        "credit card risk tier scoring and APR assignment",
    ),
    (
        "inventory_reorder.cbl",
        Difficulty.MEDIUM,
        "dynamic safety stock and seasonal reorder point calculation",
    ),
    # Category B: Data Hierarchy / COBOL Data Features (6)
    (
        "customer_record.cbl",
        Difficulty.MEDIUM,
        "deep multi-tier customer profile record (01/05/10/15)",
    ),
    (
        "policy_redefines.cbl",
        Difficulty.DIFFICULT,
        "polymorphic insurance policy record using REDEFINES",
    ),
    (
        "packed_decimal.cbl",
        Difficulty.MEDIUM,
        "general ledger arithmetic using COMP and COMP-3",
    ),
    (
        "condition_names_88.cbl",
        Difficulty.MEDIUM,
        "transaction classification using level 88 condition names",
    ),
    (
        "table_indexed.cbl",
        Difficulty.DIFFICULT,
        "sales revenue matrix aggregation using OCCURS table array",
    ),
    (
        "order_hierarchy.cbl",
        Difficulty.DIFFICULT,
        "multi-tier purchase order DTO entity structure with OCCURS",
    ),
    # Category C: Multi-Program CALL Systems (5)
    (
        "mortgage_service.cbl",
        Difficulty.DIFFICULT,
        "mortgage service with external CALLs to CREDITVAL and RATECALC",
    ),
    (
        "payment_gateway.cbl",
        Difficulty.DIFFICULT,
        "payment gateway with external CALLs to TOKENGW and BANKAUTH",
    ),
    (
        "billing_engine.cbl",
        Difficulty.DIFFICULT,
        "billing engine with external CALLs to TAXENG01 and DISCENG1",
    ),
    (
        "fraud_pipeline.cbl",
        Difficulty.DIFFICULT,
        "fraud detection pipeline with multi-stage CALLs to GEOLOC01, VELOCITY, SCOREENG",
    ),
    (
        "transitive_fx.cbl",
        Difficulty.DIFFICULT,
        "FX settlement engine with external CALLs to FXRATES and FEECALC",
    ),
    # Category D: Legacy Anti-Patterns (4)
    (
        "goto_spaghetti.cbl",
        Difficulty.DIFFICULT,
        "unstructured spaghetti control flow using GO TO jumps and loops",
    ),
    (
        "dead_code_audit.cbl",
        Difficulty.MEDIUM,
        "legacy program with unreachable dead code paragraphs",
    ),
    (
        "shared_state_hazard.cbl",
        Difficulty.DIFFICULT,
        "shared global mutable state mutated across multiple routines",
    ),
    (
        "fallthrough_flow.cbl",
        Difficulty.DIFFICULT,
        "fall-through execution and PERFORM THRU control flow",
    ),
    # Category E: Batch / File Processing (4)
    (
        "batch_acct_update.cbl",
        Difficulty.DIFFICULT,
        "sequential account batch update with FILE SECTION, SELECT, FD, OPEN/READ/CLOSE",
    ),
    (
        "daily_trans_report.cbl",
        Difficulty.DIFFICULT,
        "daily transaction report generator with file I/O and risk classification",
    ),
    (
        "inventory_extract.cbl",
        Difficulty.DIFFICULT,
        "inventory status extract with file I/O and threshold evaluation",
    ),
    (
        "payroll_file_post.cbl",
        Difficulty.DIFFICULT,
        "payroll ledger batch posting with sequential file I/O and tax rules",
    ),
)

#: Golden Java files verified to compile with javac (tests/golden/ + the
#: Phase 3 review report).
_JAVA_COMPILES = frozenset(
    {
        "tests/golden/move_display.java",
        "tests/golden/arithmetic.java",
        "tests/golden/if_else.java",
        "tests/golden/call.java",
        "tests/golden/perform_until.java",
        "tests/golden/combined_program.java",
    }
)


def load_phase6_corpus() -> list[SourceRecord]:
    """Return every :class:`SourceRecord` in the Phase 6 corpus."""
    records: list[SourceRecord] = []

    for source_id, rel, difficulty, java_rel in _FIXTURES:
        path = REPO_ROOT / rel
        if not path.exists():
            if source_id == "fx_acctbatch":
                from app.benchmark.suite import load_benchmark

                bench = load_benchmark("benchmark-v1")
                for be in bench.examples:
                    if be.input.source_id == source_id:
                        records.append(
                            SourceRecord(
                                source_id=source_id,
                                source=be.input.source,
                                provenance=Provenance.REPOSITORY_FIXTURE,
                                license=_MIT,
                                difficulty=difficulty,
                                notes=f"repository fixture: {rel}",
                            )
                        )
                        break
            continue
        reviewed_java = None
        java_compiles = None
        if java_rel:
            jpath = REPO_ROOT / java_rel
            if jpath.exists():
                reviewed_java = jpath.read_text(encoding="utf-8")
                java_compiles = java_rel in _JAVA_COMPILES
        records.append(
            SourceRecord(
                source_id=source_id,
                source=path.read_text(encoding="utf-8"),
                provenance=Provenance.REPOSITORY_FIXTURE,
                license=_MIT,
                difficulty=difficulty,
                reviewed_java=reviewed_java,
                java_compiles=java_compiles,
                notes=f"repository fixture: {rel}",
            )
        )

    for source_id, fname, difficulty, note in _SYNTHETIC:
        path = _SYN_DIR / fname
        if not path.exists():
            continue
        records.append(
            SourceRecord(
                source_id=source_id,
                source=path.read_text(encoding="utf-8"),
                provenance=Provenance.SYNTHETIC,
                license=_MIT,
                difficulty=difficulty,
                notes=f"synthetic (Phase 6): {note}",
            )
        )

    return sorted(records, key=lambda r: r.source_id)


def _training_synthetic_records() -> list[SourceRecord]:
    records: list[SourceRecord] = []
    for fname, difficulty, note in _TRAINING_SYNTHETIC:
        path = _V2_SYN_DIR / fname
        if not path.exists():
            continue
        records.append(
            SourceRecord(
                source_id=f"t_{Path(fname).stem}",
                source=path.read_text(encoding="utf-8"),
                provenance=Provenance.SYNTHETIC,
                license=_MIT,
                difficulty=difficulty,
                notes=f"synthetic training-only (phase6-v2): {note}",
            )
        )
    return records


def load_training_corpus() -> list[SourceRecord]:
    """The benchmark-disjoint training corpus for ``phase6-v2``.

    = the original programs the benchmark never used
      (``BENCHMARK_SOURCE_IDS`` removed from :func:`load_phase6_corpus`)
      + the dedicated synthetic training-only programs.

    Guarantees ``{r.source_id} ∩ BENCHMARK_SOURCE_IDS == ∅``.
    """
    kept = [r for r in load_phase6_corpus() if r.source_id not in BENCHMARK_SOURCE_IDS]
    records = kept + _training_synthetic_records()
    overlap = {r.source_id for r in records} & BENCHMARK_SOURCE_IDS
    if overlap:  # pragma: no cover - defensive; construction prevents this
        raise AssertionError(f"training corpus overlaps benchmark: {sorted(overlap)}")
    return sorted(records, key=lambda r: r.source_id)


def load_evaluation_corpus() -> list[SourceRecord]:
    """The held-out programs ``benchmark-v1`` is built from (read-only)."""
    return sorted(
        (r for r in load_phase6_corpus() if r.source_id in BENCHMARK_SOURCE_IDS),
        key=lambda r: r.source_id,
    )


#: Additional training-only synthetic programs for ``mmim-v3`` (corpus-size
#: expansion, not a bug-fix regeneration of ``mmim-v2``). Hand-written for
#: this repository, MIT-licensed. Each is a small, distinct business
#: program within the analyzer's already-proven-supported COBOL subset
#: (nested IF/ELSE, COMPUTE, MOVE) chosen to avoid discovering new parser
#: gaps -- this cycle is a dataset-size experiment, not a parser-fix cycle.
#: source_id is ``v3_<filename stem>``.
# (filename under data/sources/mmim-v3/, difficulty, note)
_V3_SYNTHETIC: tuple[tuple[str, Difficulty, str], ...] = (
    ("toll_calculator.cbl", Difficulty.MEDIUM, "vehicle-class toll rate"),
    ("parking_fee.cbl", Difficulty.MEDIUM, "duration-tiered parking fee"),
    ("return_policy.cbl", Difficulty.MEDIUM, "days-since-purchase refund percentage"),
    ("student_gpa.cbl", Difficulty.MEDIUM, "GPA-to-honor-status classification"),
    ("energy_tariff.cbl", Difficulty.MEDIUM, "usage-tiered electricity tariff"),
    ("loyalty_points.cbl", Difficulty.MEDIUM, "purchase-amount loyalty point award"),
    (
        "shipping_insurance.cbl",
        Difficulty.DIFFICULT,
        "declared-value insurance premium tier",
    ),
    ("overtime_pay.cbl", Difficulty.MEDIUM, "hours-worked overtime pay calculation"),
    ("rental_deposit.cbl", Difficulty.MEDIUM, "credit-score rental deposit multiple"),
    ("currency_fee.cbl", Difficulty.MEDIUM, "exchange-amount tiered fee"),
    ("seat_upgrade.cbl", Difficulty.DIFFICULT, "loyalty-miles seat upgrade tier"),
    ("water_usage_fee.cbl", Difficulty.MEDIUM, "usage-tiered water billing"),
    (
        "membership_discount.cbl",
        Difficulty.DIFFICULT,
        "membership-years renewal discount",
    ),
    ("claim_payout.cbl", Difficulty.MEDIUM, "severity-coded claim payout tier"),
    ("attendance_bonus.cbl", Difficulty.EASY, "days-absent attendance bonus"),
)


def _v3_synthetic_records() -> list[SourceRecord]:
    records: list[SourceRecord] = []
    for fname, difficulty, note in _V3_SYNTHETIC:
        path = _V3_SYN_DIR / fname
        if not path.exists():
            continue
        records.append(
            SourceRecord(
                source_id=f"v3_{Path(fname).stem}",
                source=path.read_text(encoding="utf-8"),
                provenance=Provenance.SYNTHETIC,
                license=_MIT,
                difficulty=difficulty,
                notes=f"synthetic training-only (mmim-v3 expansion): {note}",
            )
        )
    return records


def load_training_corpus_v3() -> list[SourceRecord]:
    """The expanded benchmark-disjoint training corpus for ``mmim-v3``.

    = :func:`load_training_corpus` (the frozen 45-source ``mmim-v2``
      corpus, left entirely unmodified) + 15 new synthetic training-only
      programs (:data:`_V3_SYNTHETIC`).

    This is strictly additive: ``mmim-v2``'s own corpus, dataset files and
    generator version are never touched by this function or by anything
    that consumes it. Guarantees
    ``{r.source_id} ∩ BENCHMARK_SOURCE_IDS == ∅`` and no duplicate
    source_id.
    """
    records = load_training_corpus() + _v3_synthetic_records()
    overlap = {r.source_id for r in records} & BENCHMARK_SOURCE_IDS
    if overlap:  # pragma: no cover - defensive; construction prevents this
        raise AssertionError(f"training corpus overlaps benchmark: {sorted(overlap)}")
    ids = [r.source_id for r in records]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:  # pragma: no cover - defensive; construction prevents this
        raise AssertionError(f"duplicate source_id in mmim-v3 corpus: {sorted(dupes)}")
    return sorted(records, key=lambda r: r.source_id)
