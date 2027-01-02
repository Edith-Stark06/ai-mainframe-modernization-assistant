"""Tests for the mmim-v3 dataset: a corpus-SIZE expansion of mmim-v2 (45
sources -> 60 sources), not a bug-fix regeneration. mmim-v2 (corpus, dataset
files, generator version) is untouched -- see tests/dataset/test_mmim_v2_dataset.py,
which still asserts the frozen 45/351 mmim-v2 facts unchanged.

Verifies:
- 60-source corpus, source-disjoint from benchmark-v1, strictly a superset
  of the mmim-v2 45-source corpus
- Schema conformance and provenance tracking (mmim-v3 / mmim-v3-gen-v1)
- Zero benchmark leakage (source ID, SHA, normalized SHA)
- Zero train/val/test split leakage, source-level grouping
- Zero duplicate / near-duplicate sources within the corpus itself
- Deterministic regeneration
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from app.benchmark.suite import load_benchmark
from app.dataset.corpus import (
    BENCHMARK_SOURCE_IDS,
    load_training_corpus,
    load_training_corpus_v3,
)
from app.dataset.io import read_examples
from app.dataset.leakage import detect_leakage
from app.dataset.mmim_builder import build_mmim_dataset
from app.dataset.schema import DatasetExample, GroundTruthStatus, Provenance
from app.dataset.version import (
    BENCHMARK_VERSION,
    MMIM_DATASET_VERSION_V3,
    MMIM_V3_GENERATOR_VERSION,
)

MMIM_V3_DATASET_DIR = Path("data/dataset/mmim-v3")


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _norm(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


@pytest.fixture(scope="module")
def training_corpus_v3():
    return load_training_corpus_v3()


@pytest.fixture(scope="module")
def mmim_v3_build(training_corpus_v3):
    if not (MMIM_V3_DATASET_DIR / "all.jsonl").exists():
        build_mmim_dataset(
            MMIM_V3_DATASET_DIR,
            training_corpus_v3,
            seed=42,
            dataset_version=MMIM_DATASET_VERSION_V3,
            generator_version=MMIM_V3_GENERATOR_VERSION,
            strict_eligibility=True,
            created_at="2027-01-01T00:00:00Z",
        )
    return None


@pytest.fixture(scope="module")
def mmim_all_examples(mmim_v3_build) -> list[DatasetExample]:
    return read_examples(MMIM_V3_DATASET_DIR / "all.jsonl")


@pytest.fixture(scope="module")
def mmim_splits(mmim_v3_build) -> dict[str, list[DatasetExample]]:
    return {
        "train": read_examples(MMIM_V3_DATASET_DIR / "train.jsonl"),
        "validation": read_examples(MMIM_V3_DATASET_DIR / "validation.jsonl"),
        "test": read_examples(MMIM_V3_DATASET_DIR / "test.jsonl"),
    }


@pytest.fixture(scope="module")
def manifest(mmim_v3_build) -> dict:
    import json

    return json.loads((MMIM_V3_DATASET_DIR / "manifest.json").read_text("utf-8"))


@pytest.fixture(scope="module")
def benchmark():
    return load_benchmark(BENCHMARK_VERSION)


# --------------------------------------------------------------------------
# 1. Corpus scale & isolation
# --------------------------------------------------------------------------


def test_training_corpus_v3_is_60_sources(training_corpus_v3):
    assert len(training_corpus_v3) == 60
    assert len({r.source_id for r in training_corpus_v3}) == 60


def test_training_corpus_v3_is_a_strict_superset_of_v2(training_corpus_v3):
    v2_ids = {r.source_id for r in load_training_corpus()}
    v3_ids = {r.source_id for r in training_corpus_v3}
    assert v2_ids <= v3_ids
    assert len(v3_ids - v2_ids) == 15


def test_corpus_v3_has_no_duplicate_or_near_duplicate_sources(training_corpus_v3):
    shas: dict[str, list[str]] = {}
    norm_shas: dict[str, list[str]] = {}
    for r in training_corpus_v3:
        shas.setdefault(_sha(r.source), []).append(r.source_id)
        norm_shas.setdefault(_sha(_norm(r.source)), []).append(r.source_id)
    dup_exact = {k: v for k, v in shas.items() if len(v) > 1}
    dup_norm = {k: v for k, v in norm_shas.items() if len(v) > 1}
    assert dup_exact == {}, f"exact duplicate sources: {dup_exact}"
    assert dup_norm == {}, f"normalized duplicate sources: {dup_norm}"


def test_corpus_v3_is_benchmark_disjoint(training_corpus_v3):
    assert {r.source_id for r in training_corpus_v3} & BENCHMARK_SOURCE_IDS == set()


# --------------------------------------------------------------------------
# 2. Schema conformance & provenance
# --------------------------------------------------------------------------


def test_all_examples_conform_to_schema(mmim_all_examples):
    assert len(mmim_all_examples) > 0
    for ex in mmim_all_examples:
        assert ex.example_id.strip() != ""
        assert ex.dataset_version == MMIM_DATASET_VERSION_V3
        assert ex.metadata.generator_version == MMIM_V3_GENERATOR_VERSION
        assert ex.input.source_id.strip() != ""
        assert len(ex.input.source) > 0
        assert len(ex.metadata.source_sha256) == 64
        assert ex.expected_output
        assert ex.metadata.provenance in Provenance
        assert ex.metadata.ground_truth_status in GroundTruthStatus


def test_all_source_hashes_match_content(mmim_all_examples):
    for ex in mmim_all_examples:
        assert ex.metadata.source_sha256 == _sha(ex.input.source)


def test_no_duplicate_example_ids(mmim_all_examples):
    ids = [e.example_id for e in mmim_all_examples]
    assert len(ids) == len(set(ids))


def test_every_source_contributes_at_least_one_example(manifest, training_corpus_v3):
    covered = set(manifest["source_ids"])
    assert covered == {r.source_id for r in training_corpus_v3}


def test_every_skip_is_fully_recorded(manifest):
    for entry in manifest["skipped"]:
        assert entry.get("source_id")
        assert entry.get("task_type")
        assert entry.get("reason")
        assert "parser_status" in entry or entry.get("reason") == "secret_scan_blocking"


# --------------------------------------------------------------------------
# 3. Deterministic regeneration
# --------------------------------------------------------------------------


def test_deterministic_regeneration(tmp_path, training_corpus_v3):
    corpus = training_corpus_v3[:3]
    out1 = tmp_path / "run1"
    out2 = tmp_path / "run2"

    res1, _, _, _ = build_mmim_dataset(
        out1,
        corpus,
        seed=42,
        dataset_version=MMIM_DATASET_VERSION_V3,
        generator_version=MMIM_V3_GENERATOR_VERSION,
        strict_eligibility=True,
    )
    res2, _, _, _ = build_mmim_dataset(
        out2,
        corpus,
        seed=42,
        dataset_version=MMIM_DATASET_VERSION_V3,
        generator_version=MMIM_V3_GENERATOR_VERSION,
        strict_eligibility=True,
    )

    ids1 = [e.example_id for e in res1.examples]
    ids2 = [e.example_id for e in res2.examples]
    assert ids1 == ids2
    assert res1.skipped == res2.skipped

    ex1_dumps = [e.model_dump_json() for e in res1.examples]
    ex2_dumps = [e.model_dump_json() for e in res2.examples]
    assert ex1_dumps == ex2_dumps


# --------------------------------------------------------------------------
# 4. Benchmark leakage isolation
# --------------------------------------------------------------------------


def test_zero_benchmark_source_overlap(benchmark, mmim_all_examples):
    bench_ids = {e.input.source_id for e in benchmark.examples}
    mmim_ids = {e.input.source_id for e in mmim_all_examples}
    assert bench_ids & mmim_ids == set()


def test_zero_benchmark_hash_overlap(benchmark, mmim_all_examples):
    bench_sha = {_sha(e.input.source) for e in benchmark.examples}
    mmim_sha = {_sha(e.input.source) for e in mmim_all_examples}
    assert bench_sha & mmim_sha == set()


def test_zero_benchmark_normalized_overlap(benchmark, mmim_all_examples):
    bench_norm = {_sha(_norm(e.input.source)) for e in benchmark.examples}
    mmim_norm = {_sha(_norm(e.input.source)) for e in mmim_all_examples}
    assert bench_norm & mmim_norm == set()


# --------------------------------------------------------------------------
# 5. Split leakage isolation
# --------------------------------------------------------------------------


def test_splits_are_source_disjoint(mmim_splits):
    train_sources = {e.input.source_id for e in mmim_splits["train"]}
    val_sources = {e.input.source_id for e in mmim_splits["validation"]}
    test_sources = {e.input.source_id for e in mmim_splits["test"]}

    assert train_sources & val_sources == set()
    assert train_sources & test_sources == set()
    assert val_sources & test_sources == set()


def test_leakage_detector_reports_no_errors(mmim_splits):
    report = detect_leakage(
        train=mmim_splits["train"],
        validation=mmim_splits["validation"],
        test=mmim_splits["test"],
    )
    assert report.ok is True
    assert report.error_count == 0


def test_split_counts_and_tasks(mmim_splits, mmim_all_examples):
    total = len(mmim_all_examples)
    train_count = len(mmim_splits["train"])
    val_count = len(mmim_splits["validation"])
    test_count = len(mmim_splits["test"])

    assert train_count + val_count + test_count == total
    assert train_count > 0
    assert val_count > 0
    assert test_count > 0


def test_mmim_v2_directory_untouched():
    """mmim-v2 must never be overwritten by v3's corpus expansion."""
    import json

    v2_manifest = json.loads(
        Path("data/dataset/mmim-v2/manifest.json").read_text("utf-8")
    )
    assert v2_manifest["dataset_version"] == "mmim-v2"
    assert v2_manifest["example_count"] == 351
    assert v2_manifest["source_count"] == 45


def test_v3_example_count_exceeds_v2(mmim_all_examples):
    """The whole point of mmim-v3: strictly more trainable examples than
    mmim-v2's frozen 351, from strictly more sources (60 vs 45)."""
    assert len(mmim_all_examples) > 351
    assert len({e.input.source_id for e in mmim_all_examples}) == 60
