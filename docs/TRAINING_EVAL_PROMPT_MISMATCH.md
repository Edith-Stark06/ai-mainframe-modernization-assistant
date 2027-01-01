# Training/evaluation prompt-template mismatch (`p7-preproc-v2`, diagnosis of `mmim-v2-smol-run1`)

## 1. Summary

`mmim-v2-smol-run1` (the first real LoRA fine-tune of `SmolLM2-135M-Instruct`
on the `mmim-v2` corpus) evaluated as `INCONCLUSIVE`: a 0.64 parse-failure
rate against the frozen `benchmark-v1` suite (raw mode) — the model's raw
output was not valid JSON on 14 of 22 examples. This document investigates
why, identifies a real pipeline bug (training and evaluation used two
different prompt templates), fixes it, retrains (`mmim-v2-smol-run2`), and
reports the result honestly: the fix changed the model's *qualitative*
behavior but did not move the benchmark numbers. The dominant bottleneck is
model/data capacity, not the prompt mismatch — though the mismatch was a
real bug worth fixing regardless, and the fix benefits any future retrain
on more data or a larger base model.

## 2. Baseline (`run1`, before any fix)

- `reports/training-runs/mmim-v2-smol-run1/eval/summary.json`: pass rate
  0.1364, hallucination rate 0.9091, attribution precision 0.0909.
- `detailed.jsonl`: 14/22 examples have `parsed_ok: false`, each noting
  `"model output was not parseable JSON"`.
- A live, hand-built generation call (bypassing the evaluation harness,
  same prompt the harness would build) on
  `business_rule_extraction-1c72b226df65` returned prose, not JSON, and
  degenerated into an exact repeated loop:

  > "The business rules are:\n\n- WS-AGE >= 18\n- WS-STATUS = 'A'\n...\n\nThe
  > business rules are:\n\n- WS-AGE >= 18\n..." (repeats 3+ times)

  — classic small-model behavior under pure greedy decoding
  (`temperature=0.0`, `do_sample=False`) with no repetition penalty.

## 3. Root cause

Two separate, independently-fixable problems, found by reading the actual
prompt-construction code on both sides rather than assuming "the model is
too small":

**(a) Training and evaluation literally used different prompt templates.**
`app/training/dataset.py::_render_record` (before this fix) built:

```
## Task
business_rule_extraction

## Source: <id>
```cobol
<source>
```
```

— the bare task-type string, no instruction, no JSON-schema example, no
answer cue. Meanwhile `app/evaluation/prompts.py::build_prompt` (used by
every evaluation run, unchanged) builds:

```
You are a COBOL modernization analyst. Answer ONLY from the provided
material. ...

## Task
Extract the business rules. Reply with a JSON object
{"business_rules": [{"condition": "...", "actions": ["..."]}]}. ...

## COBOL source (...)
```cobol
<source>
```
## Your answer
```

The model was never shown, during training, the prompt shape it would be
asked to answer at evaluation time — no system preamble, no JSON-schema
instruction, no `## Your answer` cue. The old `_render_record` docstring
even flagged this as a deliberate simplification ("the evaluation prompt
is a separate concern owned by Phase 6") without anyone checking whether
the divergence would hurt transfer. It does.

**(b) No repetition control at inference.** `RealCheckpointProvider.generate()`
called `model.generate(...)` with `do_sample=bool(request.temperature)` and
no `repetition_penalty` / `no_repeat_ngram_size`. At `temperature=0.0` this
is pure greedy decoding, the exact regime that produces exact repeated
loops in small/undertrained causal LMs.

A secondary, smaller finding while fixing (a): the `mmim-v2` training
corpus covers 8 task types, only 2 of which (`business_rule_extraction`,
`cobol_to_java`) appear in the frozen benchmark at all — the other 6
(`program_understanding`, `dependency_reasoning`, `risk_classification`,
`modernization_strategy`, `transformation_planning`, `validation_reasoning`)
are MMIM-dedicated types the benchmark never exercises. `_TASK_INSTRUCTIONS`
in `app/evaluation/prompts.py` only covered the 8 Phase-6 types, so it had
to be extended with instruction text for those 6 before training code
could reuse it for every example in the corpus.

## 4. Fix (`p7-preproc-v2`)

- `app/evaluation/prompts.py`: extended `_TASK_INSTRUCTIONS` with the 6
  MMIM-dedicated task types, using their actual `expected_output` top-level
  keys (checked directly against `data/dataset/mmim-v2/all.jsonl`) so the
  instruction text doesn't invent a schema that doesn't exist.
- `app/training/dataset.py::_render_record`: now builds the training
  prompt with the *same* system preamble + per-task JSON-schema instruction
  + `## Your answer` cue as `build_prompt`, importing `_SYSTEM` and
  `_TASK_INSTRUCTIONS` from `app.evaluation.prompts` rather than
  re-deriving them, so the two can't silently drift apart again. Raises
  `ValueError` for any task type without a registered instruction, instead
  of a bare `KeyError`.
- `app/training/version.py`: `PREPROCESSING_VERSION` bumped
  `p7-preproc-v1` → `p7-preproc-v2` (the rendering changed; this invalidates
  any cached assumption about what a training record looks like).
- `app/training/backend.py::RealCheckpointProvider.generate()`: added
  `repetition_penalty=1.3`, `no_repeat_ngram_size=3`. Both are deterministic
  themselves, so they don't weaken reproducibility at `temperature=0.0`.

`ex.expected_output`'s top-level keys already matched the benchmark's
instructed schema for the two overlapping task types (e.g.
`business_rule_extraction` → `{"business_rules": [...]}` on both sides),
so the training *response* (`json.dumps(ex.expected_output, ...)`) was left
unchanged — only the *prompt* side needed aligning.

## 5. Retrain and re-evaluation (`mmim-v2-smol-run2`)

Same config (`configs/training/finetune-mmim-v2-smol.yaml`), same dataset,
same seed — only the preprocessing version changed. Registered as
`smollm2-135m-instruct-ft-finetune-mmim-v2-smol-f4d98876`.

- Training loss: `final_window_mean_loss` 1.236 (run2) vs. ~1.38 (run1) —
  marginally better, but still a high cross-entropy loss indicating the
  model is far from confidently fitting the task.
- A live generation test on the same example now produces, instead of
  prose: `'{"Business Rules": [["WS-ASYMMETRICITY"], [], {}, "", ""],
  "Rules": {...}  // The rule is missing...'` — the model now clearly
  *attempts* a JSON-shaped answer (confirming the prompt-alignment theory
  was directionally correct), but the result is syntactically invalid
  (stray `//` comments, mismatched structure) and the content is
  unrelated to the actual source.
- Benchmark result (`compare_models`, registered):

  | metric | run1 (baseline for this comparison) | run2 |
  |---|---|---|
  | pass_rate | 0.1364 | 0.0455 |
  | hallucination_rate | 0.9091 | 0.9545 |
  | parse_failure_rate | 0.6364 | 0.6364 |
  | attribution_precision | 0.0909 | 0.0909 |

  Decision: **`INCONCLUSIVE`** again, same stated reason
  ("candidate parse-failure rate 0.64 exceeds 0.25; output is not reliably
  usable"). `parse_failure_rate` is unchanged to four significant figures;
  the other metrics moved slightly against the fix, within the noise of a
  22-example benchmark.

## 6. Conclusion

The prompt-template mismatch was a real, now-fixed pipeline bug, and the
live generation tests prove it changed the model's behavior (prose →
attempted JSON). But it was not the dominant cause of the high
parse-failure rate. At `SmolLM2-135M-Instruct` + LoRA rank 8 + 226 training
examples + 3 epochs, the model does not have enough capacity or data to
reliably satisfy a non-trivial JSON-schema instruction, independent of how
well the prompt is aligned with evaluation. Both `run1` and `run2` are
registered in `models/registry.json` with status `VALIDATED` and decision
`INCONCLUSIVE`; neither is, or should be, `ADOPTED`.

## 7. Remaining gaps (deliberately not attempted here)

- **A larger base model** (`configs/training/finetune-v1.yaml` already
  pins `Qwen2.5-Coder-1.5B-Instruct`) is the standard next lever for this
  class of problem, but that config's own comments already flag it as too
  large for this development machine's ~12GB RAM (often 2-3GB free) — not
  attempted without separate hardware.
- **More LoRA capacity or epochs on the same small model** (higher
  `lora_r`, more `epochs`) is a cheaper next experiment but unlikely to
  close a ~1.2 cross-entropy-loss gap by much on this little data; not
  attempted here since it's a new, open-ended hyperparameter search rather
  than a fix for a known, diagnosed bug.
- **Chat-template formatting** (`tokenizer.apply_chat_template`) was
  considered and explicitly not changed: both training and inference
  already skip it consistently on both sides, so it is not a
  train/inference mismatch, only a possible (unconfirmed) missed
  opportunity to use the base model's native instruct formatting. Left
  for a future, separate investigation if a larger retrain is undertaken.
