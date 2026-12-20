"""Calibration benchmark harness for the behavioral decision pipeline.

Config-driven benchmark runner supporting the five approved real-world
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
    """Per-task precision, recall, FPR plus that task's miss list."""

    model_config = ConfigDict(extra="forbid", strict=True)

    task: str = Field(min_length=1)
    support: int = Field(ge=0)
    true_positives: int = Field(ge=0)
    false_positives: int = Field(ge=0)
    false_negatives: int = Field(ge=0)
    true_negatives: int = Field(ge=0)
    precision: float = Field(ge=0.0, le=1.0)
    recall: float = Field(ge=0.0, le=1.0)
    fpr: float = Field(ge=0.0, le=1.0)  # false-positive rate on neutral / repair stretches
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
        return [task for task, metrics in self.tasks.items() if metrics.miss_count == 0]


def _safe_divide(numerator: float, denominator: float) -> float:
    if denominator <= 0:
        return 0.0
    return numerator / denominator


def _classify_miss(expected: list[str], predicted: list[str]) -> MissType | None:
    expected_set = set(expected)
    predicted_set = set(predicted)
    if expected_set - predicted_set:
        return "false_negative"
    if predicted_set - expected_set:
        return "false_positive"
    return None


def run_benchmark(
    fixtures: list[StretchFixture],
    predict_fn,
    *,
    dataset_filter: set[str] | None = None,
) -> BenchmarkReport:
    """Run the calibration benchmark.

    ``predict_fn(fixture) -> list[str]` returns the labels predicted for one
    stretch. It may be a fake / mocked predictor in unit tests and the real
    pipeline adapter in a live benchmark CLI.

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
        tp = fp = fn = tn = 0
        misses: list[MissEntry] = []

        for fixture in stretches:
            expected = list(fixture.expected_labels)
            predicted = list(predict_fn(fixture))
            miss_type = _classify_miss(expected, predicted)
            expected_set = set(expected)
            predicted_set = set(predicted)

            if miss_type is not None:
                detail = (
                    "expected " + ", ".join(sorted(expected_set))
                    + ", predicted " + ", ".join(sorted(predicted_set))
                ) if (expected or predicted) else "unexpected output on empty stretch"
                entry = MissEntry(
                    dataset=dataset,
                    stretch_id=fixture.stretch_id,
                    text=fixture.text,
                    expected=expected,
                    predicted=predicted,
                    miss_type=miss_type,
                    detail=detail,
                )
                misses.append(entry)
                overall_misses.append(entry)

            is_negative = fixture.is_neutral or fixture.is_repair or not expected
            if expected_set and (expected_set & predicted_set):
                tp += 1
            elif expected_set:
                fn += 1
            if predicted_set - expected_set:
                fp += 1
            if is_negative and not predicted_set:
                tn += 1

        neutral_count = sum(
            1 for f in stretches if f.is_neutral or f.is_repair or not f.expected_labels
        )
        tasks[dataset] = TaskMetrics(
            task=dataset,
            support=len(stretches),
            true_positives=tp,
            false_positives=fp,
            false_negatives=fn,
            true_negatives=tn,
            precision=_safe_divide(tp, tp + fp),
            recall=_safe_divide(tp, tp + fn),
            fpr=_safe_divide(fp, fp + tn) if neutral_count else _safe_divide(fp, fp + len(stretches)),
            misses=misses,
        )

    return BenchmarkReport(
        tasks=tasks,
        total_stretches=len(fixtures),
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
