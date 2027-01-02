"""
Build the mmim-v3 dataset (corpus-size expansion of mmim-v2, not a bug-fix
regeneration -- see app/dataset/version.py::MMIM_DATASET_VERSION_V3).

    python -m scripts.dataset.build_mmim_v3_dataset

Writes data/dataset/mmim-v3/{all,train,validation,test}.jsonl, manifest.json,
split_manifest.json, leakage_report.json, validation_report.json, and the
derived instruction/ export, from app.dataset.corpus.load_training_corpus_v3()
(the frozen mmim-v2 45-source corpus + 15 new synthetic training-only
programs). mmim-v2's own corpus and dataset files are never touched.
"""

from __future__ import annotations

import sys

from app.dataset.corpus import REPO_ROOT, load_training_corpus_v3
from app.dataset.instruction_adapter import build_instruction_dataset
from app.dataset.mmim_builder import build_mmim_dataset
from app.dataset.version import MMIM_DATASET_VERSION_V3, MMIM_V3_GENERATOR_VERSION

OUT_DIR = REPO_ROOT / "data" / "dataset" / MMIM_DATASET_VERSION_V3


def main() -> int:
    corpus = load_training_corpus_v3()
    print(
        f"corpus: {len(corpus)} source program(s) -> dataset_version={MMIM_DATASET_VERSION_V3}"
    )

    result, split_res, leakage_rep, val_rep = build_mmim_dataset(
        OUT_DIR,
        corpus,
        seed=42,
        dataset_version=MMIM_DATASET_VERSION_V3,
        generator_version=MMIM_V3_GENERATOR_VERSION,
        strict_eligibility=True,
        created_at="2027-01-01T00:00:00Z",
    )
    print(f"built {len(result.examples)} example(s), skipped {len(result.skipped)}")
    print(
        f"split: train={len(split_res.train)} validation={len(split_res.validation)} "
        f"test={len(split_res.test)}"
    )
    print(f"leakage: ok={leakage_rep.ok} errors={leakage_rep.error_count}")
    print(f"validation: ok={val_rep.ok} errors={val_rep.error_count}")

    build_instruction_dataset(OUT_DIR, OUT_DIR / "instruction")
    print(f"instruction export written to {OUT_DIR / 'instruction'}")

    ok = leakage_rep.ok and val_rep.ok
    print("OK" if ok else "FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
