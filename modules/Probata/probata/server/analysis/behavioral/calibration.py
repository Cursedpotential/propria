"""Calibration benchmark harness for the behavioral decision pipeline.

Config-driven benchmark runner supporting the five approved
multi-turn calibration datasets plus owner-reviewed stretch fixtures:

    CGA, lad-multiturn-adversarial, diplomacy_detection,
    real_life_trial_deception, MELD

Per task it computes precision, recall and false-positive rate on neutral /
repair stretches, and always emits an explicit per-miss list. Per owner rule:
measure by misses, never aggregate agreement alone -- a run with zero misses is
the only acceptable aggregate story.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

APPROVED_DATASETS = frozenset({
    "CGA",
    "lad-multiturn-adversarial",
    "diplomacy_detection",
    "real_life_trial_deception",
    "MELD",
})

DATASET_ENV = "BEHAVIORAL_CALIBRATION_DATASETS"  # JSON list overriding the approved set

MissType = Literal["false_positive", "false_negative"]


class StretchFixture(BaseModel):
    """One calibration stretch: source text plus the labels expected of it."""

    model_config = ConfigDict(extra="forbid", strict=True)

    dataset: str = Field(min_length=1)
    stretch_id: str = Field(min_length=1)
    text: str = Field(min_length=1)
    expected_labels: list[str] = Field(default_factory=list)
    is_neutral: bool = False
    is_repair: bool = False

    @model_validator(mode="after")
    def dataset_must_be_approved(self) -> "StretchFixture":
        if self.dataset not in APPROVED_DATASETS and self.dataset != "owner_fixture":
            raise ValueError(
                "dataset "
                + self.dataset
                + " is not an approved calibration dataset (approved: "
                + ", ".join(sorted(APPROVED_DATASETS))
                + "; use 'owner_fixture' for owner-reviewed stretches)"
            )
        return self


class MissEntry(BaseModel):
    """One measured miss: the stretch, what was expected, what was predicted."""

    model_config = ConfigDict(extra="forbid", strict=True)

    dataset: str
    stretch_id: str
    text: str
    expected: list[str]
    predicted: list[str]
    miss_type: MissType
    detail: str = ""


class TaskMetrics(BaseModel):
    """Per-label precision and recall, with a separate rate for control stretches."""

    model_config = ConfigDict(extra="forbid", strict=True)

    task: str = Field(min_length=1)
    support: int = Field(ge=0)
    abstentions: int = Field(ge=0)
    true_positives: int = Field(ge=0)
    false_positives: int = Field(ge=0)
    false_negatives: int = Field(ge=0)
    control_stretches: int = Field(ge=0)
    control_abstentions: int = Field(ge=0)
    false_positive_controls: int = Field(ge=0)
    true_negatives: int = Field(ge=0)
    precision: float = Field(ge=0.0, le=1.0)
    recall: float = Field(ge=0.0, le=1.0)
    fpr: float | None = Field(ge=0.0, le=1.0)
    misses: list[MissEntry] = Field(default_factory=list)

    @property
    def miss_count(self) -> int:
        return len(self.misses)


class BenchmarkReport(BaseModel):
    """Full benchmark report: per-task metrics and the aggregate per-miss list."""

    model_config = ConfigDict(extra="forbid", strict=True)

    tasks: dict[str, TaskMetrics]
    total_stretches: int = Field(ge=0)
    overall_misses: list[MissEntry] = Field(default_factory=list)

    @property
    def total_misses(self) -> int:
        return len(self.overall_misses)

    @property
    def clean_tasks(self) -> list[str]:
        """Tasks with zero misses (the only acceptable aggregate story)."""
        return [task for task, metrics in self.tasks.items()
                if metrics.miss_count == 0 and metrics.abstentions == 0]


def _safe_divide(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return numerator / denominator


def run_benchmark(
    fixtures: list[StretchFixture],
    predict_fn,
    *,
    dataset_filter: set[str] | None = None,
) -> BenchmarkReport:
    """Run the calibration benchmark.

    ``predict_fn(fixture) -> list[str] | None`` returns the labels predicted for
    one stretch. A return of None records an abstention.

    Returns a :class:`BenchmarkReport` with per-task precision, recall, FPR on
    neutral / repair stretches, and an explicit per-miss list (never aggregated
    away).
    """

    groups: dict[str, list[StretchFixture]] = {}
    for fixture in fixtures:
        if dataset_filter is not None and fixture.dataset not in dataset_filter:
            continue
        groups.setdefault(fixture.dataset, []).append(fixture)

    tasks: dict[str, TaskMetrics] = {}
    overall_misses: list[MissEntry] = []

    for dataset in sorted(groups):
        stretches = groups[dataset]
        tp = fp = fn = abstentions = 0
        control_count = control_abstentions = control_false_positives = 0
        misses: list[MissEntry] = []

        for fixture in stretches:
            expected = list(fixture.expected_labels)
            outcome = predict_fn(fixture)
            abstained = outcome is None
            predicted = list(outcome) if outcome is not None else []
            abstentions += abstained
            expected_set = set(expected)
            predicted_set = set(predicted)
            missing = expected_set - predicted_set
            unexpected = predicted_set - expected_set
            tp += len(expected_set & predicted_set)
            fp += len(unexpected)
            fn += len(missing)
            if fixture.is_neutral or fixture.is_repair or not expected_set:
                control_count += 1
                control_abstentions += abstained
                control_false_positives += bool(unexpected)

            differences: tuple[tuple[MissType, set[str]], ...] = (
                ("false_negative", missing), ("false_positive", unexpected),
            )
            for miss_type, labels in differences:
                if not labels:
                    continue
                entry = MissEntry(
                    dataset=dataset,
                    stretch_id=fixture.stretch_id,
                    text=fixture.text,
                    expected=expected,
                    predicted=predicted,
                    miss_type=miss_type,
                    detail=("abstained; missing " if abstained else "") + ", ".join(sorted(labels)),
                )
                misses.append(entry)
                overall_misses.append(entry)

        decided_controls = control_count - control_abstentions
        tasks[dataset] = TaskMetrics(
            task=dataset,
            support=len(stretches),
            abstentions=abstentions,
            true_positives=tp,
            false_positives=fp,
            false_negatives=fn,
            control_stretches=control_count,
            control_abstentions=control_abstentions,
            false_positive_controls=control_false_positives,
            true_negatives=decided_controls - control_false_positives,
            precision=_safe_divide(tp, tp + fp),
            recall=_safe_divide(tp, tp + fn),
            fpr=control_false_positives / decided_controls if decided_controls else None,
            misses=misses,
        )

    return BenchmarkReport(
        tasks=tasks,
        total_stretches=sum(len(stretches) for stretches in groups.values()),
        overall_misses=overall_misses,
    )


def approved_datasets() -> frozenset[str]:
    """Return the approved calibration dataset names."""
    return frozenset(APPROVED_DATASETS)


def load_dataset_filter(env: dict[str, str] | None = None) -> set[str] | None:
    """Optional config override of the dataset whitelist (JSON list of names)."""
    source = os.environ if env is None else env
    raw = (source.get(DATASET_ENV) or "").strip()
    if not raw:
        return None
    try:
        values = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{DATASET_ENV} must be a JSON array of dataset names") from exc
    if not isinstance(values, list):
        raise ValueError(f"{DATASET_ENV} must be a JSON array of dataset names")
    return {str(v) for v in values}
