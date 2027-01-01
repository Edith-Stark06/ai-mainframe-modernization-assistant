"""
Training backends (#121 Part 6) and checkpoint-evaluation providers
(#121 Part 9).

Real fine-tuning needs a compatible framework + base-model weights +
(realistically) a GPU. When that is present, :class:`TransformersLoRABackend`
runs an actual LoRA fine-tune. When it is **not** present the pipeline
does not fabricate a model — :func:`build_backend` with ``auto`` raises
:class:`TrainingBackendUnavailableError`, and the only other option,
:class:`DeterministicMockBackend`, is explicitly a *test fixture*: it
writes a checkpoint descriptor (no weights) so the rest of the pipeline
— manifest, evaluation plumbing, comparison, decision — can be exercised
end to end. Its output is never a real fine-tuned model and is never
committed or registered as ``ADOPTED``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, runtime_checkable

from app.ai.providers.base import LLMProvider
from app.ai.providers.models import LLMRequest, LLMResponse
from app.training.config import TrainingConfig
from app.training.dataset import ResolvedTrainingData, TrainingRecord
from app.training.errors import CheckpointError, TrainingBackendUnavailableError

if TYPE_CHECKING:
    import torch

__all__ = [
    "TrainingOutcome",
    "TrainingBackend",
    "DeterministicMockBackend",
    "TransformersLoRABackend",
    "build_backend",
    "MockCheckpointProvider",
    "RealCheckpointProvider",
    "build_checkpoint_provider",
    "MOCK_CHECKPOINT_FILE",
    "MOCK_WARNING",
]

MOCK_CHECKPOINT_FILE = "mock_checkpoint.json"
MOCK_WARNING = (
    "NOT A REAL FINE-TUNED MODEL. This descriptor is produced by the "
    "deterministic mock training backend to exercise the #121 pipeline "
    "without a GPU or model weights. It must never be evaluated or "
    "registered as an actual fine-tuned checkpoint."
)


@dataclass(frozen=True)
class TrainingOutcome:
    checkpoint_dir: Path
    checkpoint_hash: str
    backend: str
    is_real_model: bool
    metrics: dict[str, float]
    notes: str


@runtime_checkable
class TrainingBackend(Protocol):
    name: str
    is_real: bool

    def train(
        self,
        config: TrainingConfig,
        data: ResolvedTrainingData,
        output_dir: Path,
        run_id: str,
    ) -> TrainingOutcome: ...


def _canonical_hash(obj: object) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


class DeterministicMockBackend:
    """A NON-TRAINING fixture backend. Deterministic; produces no weights."""

    name = "deterministic-mock"
    is_real = False

    def train(
        self,
        config: TrainingConfig,
        data: ResolvedTrainingData,
        output_dir: Path,
        run_id: str,
    ) -> TrainingOutcome:
        output_dir.mkdir(parents=True, exist_ok=True)
        # The checkpoint identity is a function of *what was trained*
        # (config + data + seed), not the run label — so re-running the
        # same config/data yields the same checkpoint hash.
        identity = {
            "backend": self.name,
            "config_hash": config.config_hash,
            "config_version": config.training_config_version,
            "base_model": config.base_model,
            "seed": config.random_seed,
            "dataset_version": data.dataset_version,
            "dataset_manifest_hash": data.dataset_manifest_hash,
            "training_split": data.split,
            "training_example_count": data.example_count,
            "training_source_ids": list(data.source_ids),
            "excluded_benchmark_sources": list(data.excluded_benchmark_sources),
            "record_ids": [r.example_id for r in data.records],
        }
        checkpoint_hash = _canonical_hash(identity)
        descriptor = {
            "warning": MOCK_WARNING,
            "run_id": run_id,
            "checkpoint_hash": checkpoint_hash,
            **identity,
        }
        path = output_dir / MOCK_CHECKPOINT_FILE
        path.write_text(
            json.dumps(descriptor, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        # a deterministic pseudo "final loss" derived from the fingerprint,
        # clearly labelled as synthetic in ``notes``.
        pseudo_loss = round(0.5 + (int(checkpoint_hash[:8], 16) % 1000) / 4000.0, 4)
        return TrainingOutcome(
            checkpoint_dir=output_dir,
            checkpoint_hash=checkpoint_hash,
            backend=self.name,
            is_real_model=False,
            metrics={"synthetic_final_loss": pseudo_loss, "steps": 0},
            notes=MOCK_WARNING,
        )


class TransformersLoRABackend:
    """Real LoRA fine-tuning via Hugging Face ``transformers`` + ``peft``.

    Constructing it fails fast with
    :class:`TrainingBackendUnavailableError` when the training stack or a
    resolvable base model is missing.

    :meth:`train` writes a self-contained PEFT adapter checkpoint (the base
    model's own weights are never modified or re-saved, so the checkpoint
    directory stays small): ``adapter_config.json`` + the adapter weights
    (via :meth:`~peft.PeftModel.save_pretrained`), plus a saved copy of the
    tokenizer so :func:`build_checkpoint_provider` can load the checkpoint
    for inference without any training-time context. ``checkpoint_hash`` is
    a sha256 over every file actually written to the checkpoint directory —
    a real, content-addressed identity, unlike
    :class:`DeterministicMockBackend`'s config/data-derived one.

    A manual training loop is used deliberately instead of
    ``transformers.Trainer``/HF ``datasets``: every :class:`TrainingRecord`
    is a single (prompt, response) pair of its own length, ``batch_size`` is
    expected to be 1 on CPU-constrained hardware (padding a batch >1 would
    need a collator this module does not add), and gradient accumulation
    over individual examples needs nothing beyond a plain optimizer step
    counter. Only the response tokens receive a training signal — the
    prompt tokens are present in ``input_ids`` but masked out of ``labels``
    (set to ``-100``) — so the loss never rewards reproducing the question.
    """

    name = "transformers-lora"
    is_real = True

    def __init__(self) -> None:
        missing = [
            m for m in ("torch", "transformers", "peft") if _find_spec(m) is None
        ]
        if missing:
            raise TrainingBackendUnavailableError(
                "real fine-tuning needs " + ", ".join(missing) + " — not "
                "installed. Install the training extra and provide a base "
                "model, or use --backend mock for a pipeline dry-run "
                "(which does NOT produce a real model)."
            )

    def train(
        self,
        config: TrainingConfig,
        data: ResolvedTrainingData,
        output_dir: Path,
        run_id: str,
    ) -> TrainingOutcome:
        if config.method != "lora":
            raise TrainingBackendUnavailableError(
                f"TransformersLoRABackend only implements method='lora' "
                f"(config {config.training_config_version!r} asks for "
                f"{config.method!r}); no other method is wired to a real "
                f"backend yet."
            )

        import math
        import random

        import torch
        from peft import LoraConfig, get_peft_model
        from transformers import AutoModelForCausalLM, AutoTokenizer, get_scheduler

        from app.training.reproducibility import utc_now_iso

        torch.manual_seed(config.random_seed)

        tokenizer = AutoTokenizer.from_pretrained(config.tokenizer)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        base_model = AutoModelForCausalLM.from_pretrained(
            config.base_model, dtype=torch.float32
        )
        lora_config = LoraConfig(
            r=config.lora_r or 8,
            lora_alpha=config.lora_alpha or 16,
            lora_dropout=config.lora_dropout or 0.0,
            target_modules=(
                list(config.lora_target_modules)
                if config.lora_target_modules
                else ["q_proj", "v_proj"]
            ),
            bias="none",
            task_type="CAUSAL_LM",
        )
        model = get_peft_model(base_model, lora_config)
        model.train()

        tokenized = _tokenize_records(
            tokenizer, data.records, config.max_sequence_length
        )
        if not tokenized:
            raise TrainingBackendUnavailableError(
                "no trainable example survived tokenization — every "
                "TrainingRecord produced an empty response after truncation "
                f"to max_sequence_length={config.max_sequence_length}"
            )

        trainable_params = [p for p in model.parameters() if p.requires_grad]
        optimizer = torch.optim.AdamW(
            trainable_params,
            lr=config.learning_rate,
            weight_decay=config.weight_decay or 0.0,
        )

        accum = config.gradient_accumulation_steps
        total_micro_steps = max(round(len(tokenized) * config.epochs), 1)
        total_optimizer_steps = max(math.ceil(total_micro_steps / accum), 1)
        scheduler = get_scheduler(
            name=config.lr_scheduler or "constant",
            optimizer=optimizer,
            num_warmup_steps=round(
                total_optimizer_steps * (config.warmup_ratio or 0.0)
            ),
            num_training_steps=total_optimizer_steps,
        )

        rng = random.Random(config.random_seed)
        order = list(range(len(tokenized)))
        losses: list[float] = []
        processed = 0
        micro_step = 0
        optimizer.zero_grad()
        while processed < total_micro_steps:
            epoch_order = order[:]
            rng.shuffle(epoch_order)
            for idx in epoch_order:
                if processed >= total_micro_steps:
                    break
                input_ids, labels = tokenized[idx]
                outputs = model(
                    input_ids=input_ids.unsqueeze(0), labels=labels.unsqueeze(0)
                )
                (outputs.loss / accum).backward()
                losses.append(outputs.loss.item())
                processed += 1
                micro_step += 1
                if micro_step % accum == 0 or processed >= total_micro_steps:
                    torch.nn.utils.clip_grad_norm_(trainable_params, max_norm=1.0)
                    optimizer.step()
                    scheduler.step()
                    optimizer.zero_grad()

        output_dir.mkdir(parents=True, exist_ok=True)
        model.save_pretrained(str(output_dir))
        tokenizer.save_pretrained(str(output_dir))

        tail = losses[-min(len(losses), max(len(tokenized), 1)) :]
        metrics = {
            "mean_loss": round(sum(losses) / len(losses), 6),
            "final_window_mean_loss": round(sum(tail) / len(tail), 6),
            "micro_steps": float(processed),
            "optimizer_steps": float(total_optimizer_steps),
        }
        checkpoint_hash = _hash_directory(output_dir)
        notes = (
            f"Real LoRA fine-tune via Hugging Face transformers+peft (CPU). "
            f"base_model={config.base_model} run_id={run_id} "
            f"finished_at={utc_now_iso()}"
        )
        return TrainingOutcome(
            checkpoint_dir=output_dir,
            checkpoint_hash=checkpoint_hash,
            backend=self.name,
            is_real_model=True,
            metrics=metrics,
            notes=notes,
        )


def _tokenize_records(
    tokenizer: object,
    records: tuple[TrainingRecord, ...],
    max_sequence_length: int,
) -> list[tuple["torch.Tensor", "torch.Tensor"]]:
    """Tokenize every record into ``(input_ids, labels)`` for causal-LM
    fine-tuning, masking the prompt out of the loss (``labels = -100``
    wherever ``input_ids`` holds a prompt token) so the model is only
    ever trained to produce the response, never to reproduce the prompt.

    When ``len(prompt) + len(response) + 1`` (for EOS) exceeds
    *max_sequence_length*, the **prompt** is truncated from its left end
    — keeping the tail of the COBOL source/question and the entire
    response — since the response is the only supervision signal. A
    record whose response alone does not fit is skipped outright (never
    truncated mid-JSON), so a too-long example yields fewer training
    examples rather than a corrupted target.
    """
    import torch

    out: list[tuple[torch.Tensor, torch.Tensor]] = []
    eos_id = getattr(tokenizer, "eos_token_id", None)
    for record in records:
        prompt_ids = tokenizer(record.prompt, add_special_tokens=False)["input_ids"]  # type: ignore[operator]
        response_ids = list(
            tokenizer(record.response, add_special_tokens=False)["input_ids"]  # type: ignore[operator]
        )
        if eos_id is not None:
            response_ids.append(eos_id)
        if len(response_ids) >= max_sequence_length:
            continue
        budget = max_sequence_length - len(response_ids)
        if len(prompt_ids) > budget:
            prompt_ids = prompt_ids[-budget:]
        input_ids = list(prompt_ids) + response_ids
        labels = [-100] * len(prompt_ids) + response_ids
        out.append(
            (
                torch.tensor(input_ids, dtype=torch.long),
                torch.tensor(labels, dtype=torch.long),
            )
        )
    return out


def _hash_directory(directory: Path) -> str:
    """sha256 over every file under *directory*: a real, content-addressed
    checkpoint identity (relative path + file content, both hashed)."""
    parts: list[str] = []
    for path in sorted(directory.rglob("*")):
        if path.is_file():
            parts.append(path.relative_to(directory).as_posix())
            parts.append(hashlib.sha256(path.read_bytes()).hexdigest())
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def _find_spec(name: str) -> object | None:
    import importlib.util

    try:
        return importlib.util.find_spec(name)
    except (ImportError, ValueError):  # pragma: no cover
        return None


def build_backend(name: str = "auto") -> TrainingBackend:
    if name == "mock":
        return DeterministicMockBackend()
    if name in ("transformers-lora", "hf-lora"):
        return TransformersLoRABackend()
    if name == "auto":
        return TransformersLoRABackend()  # raises if unavailable — never mock
    raise TrainingBackendUnavailableError(
        f"unknown training backend {name!r} (use auto | transformers-lora | mock)"
    )


# ---------------------------------------------------------------------------
# checkpoint -> evaluation provider
# ---------------------------------------------------------------------------


class MockCheckpointProvider(LLMProvider):
    """Evaluate a *mock* checkpoint. NOT a real fine-tuned model.

    It confirms the directory holds a mock descriptor and then delegates
    generation to the Phase 6 :class:`HeuristicDemoProvider` — a
    deterministic, clearly-labelled non-LLM stand-in. This exists so the
    end-to-end pipeline test can produce a real, comparable benchmark
    report structure without a GPU or model service. Its scores are not a
    real fine-tuning result.
    """

    def __init__(self, checkpoint_dir: str | Path) -> None:
        path = Path(checkpoint_dir) / MOCK_CHECKPOINT_FILE
        if not path.exists():
            raise CheckpointError(
                f"{path} not found — MockCheckpointProvider only evaluates "
                f"checkpoints produced by DeterministicMockBackend"
            )
        descriptor = json.loads(path.read_text(encoding="utf-8"))
        if descriptor.get("backend") != DeterministicMockBackend.name:
            raise CheckpointError(f"{path} is not a mock checkpoint descriptor")
        self._hash = str(descriptor.get("checkpoint_hash", ""))
        if not self._hash:
            raise CheckpointError(f"{path} has no checkpoint_hash")
        self.model = f"mock-checkpoint:{self._hash[:8]}"

    def generate(self, request: LLMRequest) -> LLMResponse:
        from app.evaluation.demo_model import answer_from_prompt

        return LLMResponse(
            text=answer_from_prompt(request.prompt), model=self.model, usage=None
        )


class RealCheckpointProvider(LLMProvider):
    """Load a real PEFT/LoRA checkpoint (written by
    :class:`TransformersLoRABackend`) for benchmark evaluation / chat.

    The base model to re-attach the adapter to is read from the
    checkpoint's own ``adapter_config.json`` (``base_model_name_or_path``)
    rather than taken from any caller argument, so evaluation can never
    silently pair a checkpoint with the wrong base weights.
    """

    def __init__(self, checkpoint_dir: str | Path) -> None:
        directory = Path(checkpoint_dir)
        adapter_config_path = directory / "adapter_config.json"
        if not adapter_config_path.exists():
            raise CheckpointError(
                f"{adapter_config_path} not found — RealCheckpointProvider only "
                f"loads a PEFT adapter checkpoint produced by TransformersLoRABackend"
            )
        adapter_config = json.loads(adapter_config_path.read_text(encoding="utf-8"))
        base_model_name = adapter_config.get("base_model_name_or_path")
        if not base_model_name:
            raise CheckpointError(
                f"{adapter_config_path} has no base_model_name_or_path"
            )

        import torch
        from peft import PeftModel
        from transformers import AutoModelForCausalLM, AutoTokenizer

        tokenizer_source = (
            str(directory)
            if (directory / "tokenizer_config.json").exists()
            else base_model_name
        )
        tokenizer = AutoTokenizer.from_pretrained(tokenizer_source)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token

        base_model = AutoModelForCausalLM.from_pretrained(
            base_model_name, dtype=torch.float32
        )
        model = PeftModel.from_pretrained(base_model, str(directory))
        model.eval()

        self._torch = torch
        self._tokenizer = tokenizer
        self._model = model
        self.model = f"lora-checkpoint:{_hash_directory(directory)[:8]}"

    def generate(self, request: LLMRequest) -> LLMResponse:
        inputs = self._tokenizer(
            request.prompt, return_tensors="pt", truncation=True, max_length=2048
        )
        with self._torch.no_grad():
            output_ids = self._model.generate(
                **inputs,
                max_new_tokens=request.max_tokens or 256,
                do_sample=bool(request.temperature),
                temperature=request.temperature or 1.0,
                pad_token_id=self._tokenizer.pad_token_id,
                # This small model degenerates into exact repeated loops
                # under plain greedy decoding (do_sample=False); both
                # knobs are deterministic themselves, so they don't
                # weaken reproducibility at temperature=0.0.
                repetition_penalty=1.3,
                no_repeat_ngram_size=3,
            )
        generated = output_ids[0][inputs["input_ids"].shape[1] :]
        text = str(self._tokenizer.decode(generated, skip_special_tokens=True))
        return LLMResponse(text=text, model=self.model, usage=None)


def build_checkpoint_provider(
    checkpoint_dir: str | Path, *, real: bool = False
) -> LLMProvider:
    if real:
        return RealCheckpointProvider(checkpoint_dir)
    return MockCheckpointProvider(checkpoint_dir)
