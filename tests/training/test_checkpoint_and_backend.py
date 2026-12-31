"""#121 Part 15 — checkpoint identity + backend availability."""

from __future__ import annotations

import json

import pytest

import app.training.backend as backend_module
from app.ai.providers.models import LLMRequest
from app.training.backend import (
    DeterministicMockBackend,
    MockCheckpointProvider,
    _hash_directory,
    _tokenize_records,
    build_backend,
    build_checkpoint_provider,
)
from app.training.dataset import TrainingRecord
from app.training.errors import CheckpointError, TrainingBackendUnavailableError


def test_model_version_is_never_ambiguous(mock_run) -> None:
    mv = mock_run.model_version
    assert mv not in ("latest", "model", "finetuned")
    assert mock_run.config.training_config_version in mv
    assert mock_run.run_spec.spec_hash[:8] in mv


def test_checkpoint_meta_records_lineage(mock_run) -> None:
    cp = mock_run.manifest.checkpoint
    assert cp.is_real_model is False
    assert cp.config_hash == mock_run.config.config_hash
    assert cp.dataset_manifest_hash == mock_run.data.dataset_manifest_hash
    assert cp.checkpoint_hash
    assert "NOT A REAL FINE-TUNED MODEL" in cp.notes


def test_mock_checkpoint_provider_rejects_a_non_mock_dir(tmp_path) -> None:
    with pytest.raises(CheckpointError):
        MockCheckpointProvider(tmp_path)

    (tmp_path / "mock_checkpoint.json").write_text(
        json.dumps({"backend": "something-else"}), encoding="utf-8"
    )
    with pytest.raises(CheckpointError):
        MockCheckpointProvider(tmp_path)


def test_mock_checkpoint_provider_is_deterministic(mock_run) -> None:
    p = MockCheckpointProvider(mock_run.checkpoint_dir)
    req = LLMRequest(prompt="## Task\ncobol_explanation\n", temperature=0.0)
    assert p.generate(req).text == p.generate(req).text
    assert p.model.startswith("mock-checkpoint:")


def test_build_backend_auto_and_real_are_available_with_the_training_stack() -> None:
    # This environment has cpu torch + transformers + peft installed, so the
    # real backend now constructs successfully (it only fails fast when a
    # required package is missing -- see the monkeypatched test below).
    backend = build_backend("auto")
    assert backend.is_real is True
    assert backend.name == "transformers-lora"
    assert build_backend("transformers-lora").is_real is True


def test_build_backend_raises_when_a_required_package_is_missing(monkeypatch) -> None:
    monkeypatch.setattr(
        backend_module,
        "_find_spec",
        lambda name: None if name == "peft" else object(),
    )
    with pytest.raises(TrainingBackendUnavailableError, match="peft"):
        build_backend("auto")


def test_build_backend_unknown_name_raises() -> None:
    with pytest.raises(
        TrainingBackendUnavailableError, match="unknown training backend"
    ):
        build_backend("wishful-thinking")


def test_build_backend_mock_is_the_only_no_op_path() -> None:
    b = build_backend("mock")
    assert isinstance(b, DeterministicMockBackend)
    assert b.is_real is False


def test_build_checkpoint_provider_real_rejects_a_non_adapter_dir(mock_run) -> None:
    # mock_run.checkpoint_dir holds only mock_checkpoint.json (DeterministicMockBackend's
    # output), never a PEFT adapter -- RealCheckpointProvider must reject it rather
    # than silently falling back to the mock path.
    with pytest.raises(CheckpointError):
        build_checkpoint_provider(mock_run.checkpoint_dir, real=True)


class _FakeTokenizer:
    """A minimal stand-in for a Hugging Face tokenizer: no network, no model.

    Encodes one character per token (so expected lengths in assertions are
    exact and easy to reason about) and reports an EOS id, matching the
    attributes/__call__ shape ``_tokenize_records`` actually uses.
    """

    eos_token_id = 999

    def __call__(self, text: str, add_special_tokens: bool = False) -> dict:
        return {"input_ids": [ord(c) for c in text]}


def _record(prompt: str, response: str) -> TrainingRecord:
    return TrainingRecord(
        example_id="ex-1",
        source_id="src-1",
        task_type="t",
        prompt=prompt,
        response=response,
    )


def test_tokenize_records_masks_the_prompt_out_of_the_loss() -> None:
    [(input_ids, labels)] = _tokenize_records(
        _FakeTokenizer(), (_record("PROMPT", "OK"),), max_sequence_length=64
    )
    assert input_ids.tolist() == [ord(c) for c in "PROMPT"] + [ord(c) for c in "OK"] + [
        999
    ]
    # every prompt position is masked (-100); every response (+ EOS) position
    # carries its real token id -- the model is only ever trained on the response.
    assert labels.tolist() == [-100] * 6 + [ord("O"), ord("K"), 999]


def test_tokenize_records_truncates_the_prompt_from_the_left_never_the_response() -> (
    None
):
    [(input_ids, labels)] = _tokenize_records(
        _FakeTokenizer(), (_record("0123456789", "OK"),), max_sequence_length=5
    )
    # budget = 5 - len("OK"+EOS)=3 -> 2 prompt tokens kept, from the END of the prompt.
    assert input_ids.tolist() == [ord("8"), ord("9"), ord("O"), ord("K"), 999]
    assert labels.tolist() == [-100, -100, ord("O"), ord("K"), 999]


def test_tokenize_records_skips_a_record_whose_response_alone_does_not_fit() -> None:
    out = _tokenize_records(
        _FakeTokenizer(), (_record("P", "TOO-LONG-RESPONSE"),), max_sequence_length=5
    )
    assert out == []


def test_hash_directory_is_deterministic_and_content_sensitive(tmp_path) -> None:
    (tmp_path / "a.txt").write_text("hello", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.txt").write_text("world", encoding="utf-8")

    first = _hash_directory(tmp_path)
    assert first == _hash_directory(tmp_path)  # deterministic

    (tmp_path / "a.txt").write_text("changed", encoding="utf-8")
    assert _hash_directory(tmp_path) != first  # content-sensitive
