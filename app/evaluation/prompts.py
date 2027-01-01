"""
Versioned prompt templates for the #120 baseline evaluation.

``PROMPT_VERSION`` (from :mod:`app.dataset.version`) is recorded in every
report so results are reproducible and comparable across runs.

Structured tasks are instructed to answer with a single JSON object; QA
tasks are asked to include a ``citations`` array so source attribution
can be scored.

``_TASK_INSTRUCTIONS`` also covers the MMIM-dedicated task types (used
by the mmim-v2 training corpus but never by the frozen benchmark, which
only exercises the 8 Phase 6 task types above) so that
:mod:`app.training.dataset` can import this single dict and render
every training example with the exact prompt shape the model will see
at evaluation time — see that module's ``_render_record`` for why this
matters.
"""

from __future__ import annotations

from app.benchmark.models import BenchmarkExample
from app.dataset.schema import TaskType
from app.dataset.version import PROMPT_VERSION

__all__ = ["PROMPT_VERSION", "build_prompt"]

_SYSTEM = (
    "You are a COBOL modernization analyst. Answer ONLY from the provided "
    "material. If the material does not support an answer, say so explicitly "
    "rather than guessing. Never invent identifiers, dependencies, business "
    "rules, risks, or source line numbers."
)

_TASK_INSTRUCTIONS = {
    TaskType.COBOL_EXPLANATION: (
        "Explain what this program does: its paragraphs, its data flow, any "
        "external calls, and any construct the analysis could not represent. "
        "Answer in prose."
    ),
    TaskType.BUSINESS_RULE_EXTRACTION: (
        "Extract the business rules. Reply with a JSON object "
        '{"business_rules": [{"condition": "...", "actions": ["..."]}]}. '
        'If there are none, reply {"business_rules": []}.'
    ),
    TaskType.RISK_IDENTIFICATION: (
        "Identify the modernization risks. Reply with a JSON object "
        '{"risks": [{"category": "...", "severity": "LOW|MEDIUM|HIGH|CRITICAL"}]}.'
    ),
    TaskType.MODERNIZATION_RECOMMENDATION: (
        "Recommend a modernization strategy. Reply with a JSON object "
        '{"primary": {"strategy": "REHOST|REFACTOR|REPLATFORM|REWRITE|'
        'STRANGLER_MODERNIZATION|SERVICE_EXTRACTION|PHASED_MIGRATION", '
        '"prerequisites": ["..."]}}.'
    ),
    TaskType.COBOL_TO_STRUCTURED: (
        "Produce a structured representation. Reply with a JSON object "
        '{"ast": {"procedure_division": {"paragraphs": [{"name": "..."}]}}, '
        '"cfg_summary": {...}}.'
    ),
    TaskType.COBOL_TO_JAVA: (
        "Translate this program to Java. Reply with a JSON object "
        '{"java": "<full Java source>"}.'
    ),
    TaskType.MODERNIZATION_QA: (
        "Answer the question. If it asks about business rules, reply "
        '{"answer": {"business_rules": [{"rule_id": "...", "condition": "..."}]}}. '
        'Otherwise answer as JSON with an "answer" field.'
    ),
    TaskType.SOURCE_GROUNDED_QA: (
        "Answer the question ONLY from the source. Reply with a JSON object "
        '{"answer": {...}, "citations": [{"line": <n>, "claim_terms": ["..."]}]}. '
        "If the answer is not determinable from the source, reply "
        '{"answer": {"determinable": false}}.'
    ),
    # MMIM-dedicated task types (mmim-v2 training corpus only; never in
    # the frozen benchmark). Key names match each type's actual
    # ``expected_output`` top-level keys in data/dataset/mmim-v2/all.jsonl.
    TaskType.PROGRAM_UNDERSTANDING: (
        "Produce a structural summary of this program. Reply with a JSON "
        'object {"program_id": "...", "paragraphs": [...], "variables": '
        '[...], "external_calls": [...], "control_flow": {...}}.'
    ),
    TaskType.DEPENDENCY_REASONING: (
        "Analyze the program's internal PERFORM and external CALL "
        'dependencies. Reply with a JSON object {"internal_performs": '
        '[...], "external_calls": [...], "dependencies": [...], '
        '"coupling": {...}}.'
    ),
    TaskType.RISK_CLASSIFICATION: (
        "Classify the modernization risks. Reply with a JSON object "
        '{"highest_severity": "LOW|MEDIUM|HIGH|CRITICAL", "risk_count": '
        '<n>, "risks": [...]}.'
    ),
    TaskType.MODERNIZATION_STRATEGY: (
        "Recommend a 7Rs modernization strategy. Reply with a JSON "
        'object {"primary": {"strategy": "..."}, "recommendations": '
        "[...]}."
    ),
    TaskType.TRANSFORMATION_PLANNING: (
        "Produce a target Java architecture and transformation plan. "
        'Reply with a JSON object {"primary_strategy": "...", '
        '"components": [...], "data_model": {...}}.'
    ),
    TaskType.VALIDATION_REASONING: (
        "Derive a deterministic behavioral validation test suite. Reply "
        'with a JSON object {"validation_status": "...", "test_count": '
        '<n>, "tests": [...]}.'
    ),
}


def build_prompt(example: BenchmarkExample, context: str) -> str:
    task = example.task_type
    question = example.input.context.get("question")
    q_line = f"\n## Question\n{question}\n" if question else ""
    return (
        f"{_SYSTEM}\n\n"
        f"## Task\n{_TASK_INSTRUCTIONS[task]}\n"
        f"{q_line}\n"
        f"{context}\n"
        f"## Your answer\n"
    )
