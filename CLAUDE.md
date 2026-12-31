# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

AGENTS.md at the repo root is the binding source for coding standards, the parser philosophy, and the pre-commit checklist (black/ruff/mypy/pytest) — read it, it is loaded automatically. This file covers what AGENTS.md doesn't: concrete commands and the architecture you need to hold in your head across multiple modules before a change makes sense.

## Commands

```bash
# Setup
pip install -e ".[dev]"            # API + Streamlit UI + test tooling
pip install -e ".[dev,training]"   # + peft/accelerate/psutil, needed only for
                                    # `scripts.training.train_model --backend transformers-lora`

# Run
uvicorn app.main:app --reload          # API, http://localhost:8000
streamlit run app/frontend/app.py      # UI (second terminal), http://localhost:8501
docker compose up --build              # both, wired together

# Pre-commit checklist (run in this order; CI runs the same four)
black .
ruff check .
mypy app
pytest

# One test / one file
pytest tests/parser/test_stage45_copybook_expansion.py
pytest tests/parser/test_stage45_copybook_expansion.py::test_expand_inlines_single_level_copy
mypy app/training/backend.py           # type-check one module while iterating

# Golden-file regeneration (after an intentional change to Java code generation;
# review the diff before committing, never hand-edit a golden file)
UPDATE_GOLDEN=1 pytest tests/golden                    # Linux/macOS
$env:UPDATE_GOLDEN="1"; pytest tests/golden             # Windows PowerShell

# Standalone COBOL frontend (lexer -> parser -> AST -> semantic -> IR), no API/DB
python -m app.compiler <source-file>

# Training pipeline (see Training subsystem below)
python -m scripts.training.train_model --config <config.yaml> --backend transformers-lora --run-id <id> --register
python -m scripts.training.evaluate_finetuned_model --run-dir reports/training-runs/<id> --real --mode raw
python -m scripts.training.compare_models.py          # see --help; compares registry entries
```

No LLM key is required to run or test anything above; `LLM_PROVIDER=none` is the default and AI-dependent endpoints return `LLM_PROVIDER_NOT_CONFIGURED` rather than failing. Tests never hit a live provider.

## Architecture: the pipeline is the product

This is not a thin wrapper that asks an LLM to read COBOL. The deterministic pipeline is the source of truth; the LLM is consulted only after it, never instead of it, and raw COBOL is never sent to it (AGENTS.md). Nearly every subpackage in `app/` is a stage of one long pipeline, and understanding a change almost always means knowing where in this chain it sits:

```
upload -> workspace scan/classify -> (fixed-format normalize -> copybook expand) ->
COBOL lexer -> parser -> AST -> semantic analysis -> IR ->
static analysis (CFG, dependencies, business rules, risk, modernization strategy) ->
RAG retrieval (provenance-tagged) -> LLM (assistant only, citation-checked) ->
Java generation -> compilation -> AI self-repair (bounded, mechanically re-verified)
```

Module map against that chain (grouped; not exhaustive — `find app -maxdepth 1 -type d` for the rest):

- `ingestion/` upload + validation, `workspace/` scan/classify/inventory, `jcl/` — a full JCL lexer/AST/parser (`JOB`/`EXEC`/`DD`; `PROC`/conditional JCL captured verbatim, not interpreted) wired to `POST /workspaces/{id}/jcl/analyze` and to `workspace/jcl_correlation.py` (which program a job step invokes).
- `parser/` the COBOL compiler frontend: `lexer/`, `syntax/` (recursive-descent), `semantic/`, plus `parser/resolver/copybook.py` (`CopybookExpander` — inlines `COPY ... REPLACING`, pseudo-text form only, before lexing). **Both JCL parsing and copybook expansion are implemented and live**, despite older prose elsewhere claiming otherwise — if a doc and the code disagree, trust `ROADMAP.md` (kept current with `[x]`/scope notes per task) over `README.md` (has drifted before; fixed once, can drift again) over your own assumption.
- `ir/` the language-independent intermediate representation between semantic analysis and code generation.
- `analysis/` orchestrates parsing + static analysis into one `AnalysisService.analyze_file` result; `modernization/` business rules, control flow, risk, cloud-readiness, strategy — all evidence-cited, never a bare numeric score.
- `backend/` Java code generation from IR; `java_modernization/` the Phase 9 pipeline (generate -> compile with structured diagnostics -> bounded AI self-repair) producing a Java **candidate**, never a claim of correctness.
- `knowledge/`, `rag/` provenance-tagged chunking/retrieval over the deterministic analysis; `grounded/` chat that verifies every citation against retrieved context and answers "cannot be determined" rather than fabricate; `advisor/` nine task-scoped operations that keep `DETERMINISTIC_FACT` / `RETRIEVED_KNOWLEDGE` / `AI_RECOMMENDATION` visibly separate.
- `behavioral/` Phase 10 equivalence checking (COBOL vs. generated Java, real execution, PASS/FAIL/INCONCLUSIVE — never inferred); `quality_loop/` the bounded repair loop that ties generate/compile/test/compare together.
- `dataset/`, `benchmark/`, `evaluation/`, `training/` — see below.
- `frontend/` Streamlit UI; its own design system (`frontend/design/tokens.py`, `styles.py`, `ui.py`) is WCAG 2.1 AA-tested (`tests/frontend/test_design_tokens.py`) — never hardcode a color or spacing value in a view, use the existing `ui.*` helpers and tokens so dark mode and contrast guarantees hold.

This recurring split — a deterministic/evidenced layer the system will assert, versus an AI-derived layer that is always labeled and never silently promoted to fact — is the single idea to carry between `advisor/`, `grounded/`, `behavioral/`, and the training subsystem's `is_real_model`/registry status. Don't blur it when adding a feature.

## Training subsystem (`app/training/`, `app/dataset/`, `app/benchmark/`, `app/evaluation/`)

Answers one question per run — did fine-tuning measurably beat the baseline? — and is built to never let the answer be fabricated:

- `app/benchmark/` is a frozen, hash-verified evaluation set, used for evaluation only. `app/dataset/` generates training data from Phase 1-5 analysis and enforces benchmark-disjoint splits (`BenchmarkLeakageError` if a training example overlaps the frozen benchmark).
- `app/training/backend.py` has two backends, and they are not interchangeable: `DeterministicMockBackend`/`MockCheckpointProvider` are explicit, loudly-labeled non-models for pipeline dry-runs (notes always say "NOT A REAL FINE-TUNED MODEL"); `TransformersLoRABackend`/`RealCheckpointProvider` do a real manual-loop LoRA fine-tune (no `datasets`/`Trainer`, to keep CPU memory bounded) and only exist if `torch`/`transformers`/`peft` are actually importable. Never make the mock path look real or the real path silently fall back to mock.
- A `TrainingManifest` (`app/training/reproducibility.py`) records a reproducible *run specification* (seed, dataset hash, config hash, benchmark-exclusion list) — it explicitly does not claim bit-for-bit reproducible weights across machines/framework versions, and says so in its own `reproducibility.not_guaranteed` field.
- `models/registry.json` (`app/training/registry.py`) has a strict status lifecycle: `TRAINED -> VALIDATED/CANDIDATE/REJECTED -> ADOPTED`. `ADOPTED` is **never** set automatically or as a side effect of training/evaluation — only by an explicit, separate decision step. If you train a model, that's it — evaluating and deciding its fate are separate, deliberate commands (`scripts/training/evaluate_finetuned_model.py`, `scripts/training/compare_models.py`), not something `train_model.py` does for you.
- `configs/training/*.yaml` pin an exact dataset hash and base model; CPU/memory-constrained hardware needs a small base model (`finetune-mmim-v2-smol.yaml` uses `SmolLM2-135M-Instruct`) — don't assume the larger configs (`finetune-v1*.yaml`, `Qwen2.5-Coder-1.5B-Instruct`) are runnable on a laptop.

## Multi-generation git history

Module docstrings carry task numbers from at least two different numbering schemes in this repo's history (`#stage45`, `#118`-`#131`, "Phase N") — they're sequential within their own scheme, not a single global order. When a docstring says "task #stageNN" or "#NNN", that's provenance, not something to reconcile against the other scheme.
