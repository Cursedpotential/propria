"""Check reference-only Activity inputs without mocks, network calls or source writes."""

import pytest

from casebible_index.investigation.container_placement_activities import placement_request

PLAN = "placement_" + "a" * 32
DIGEST = "b" * 64
REFERENCE = {"plan_id": PLAN, "plan_digest": DIGEST}


@pytest.mark.parametrize("stage", ["prepare", "publish"])
def test_whole_plan_steps_keep_only_frozen_reference(stage):
    """Plan-wide operations preserve the digest and never manufacture member zero."""
    command = dict(REFERENCE)
    assert placement_request(command, stage) == (PLAN, {"plan_digest": DIGEST})
    assert command == REFERENCE


@pytest.mark.parametrize("stage", ["copy", "verify"])
@pytest.mark.parametrize("index", [0, 1, 100_000])
def test_member_steps_preserve_zero_and_large_explicit_indices(stage, index):
    """The first member and large manifests use the exact caller-selected integer index."""
    assert placement_request(REFERENCE | {"member_index": index}, stage) == (
        PLAN,
        {"plan_digest": DIGEST, "member_index": index},
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("plan_id", None),
        ("plan_id", ""),
        ("plan_id", "placement_" + "a" * 31),
        ("plan_id", "placement_" + "a" * 33),
        ("plan_id", "placement_" + "A" * 32),
        ("plan_id", PLAN + "/../../other"),
        ("plan_id", PLAN + "?stage=publish"),
        ("plan_id", PLAN + "\n"),
        ("plan_digest", None),
        ("plan_digest", ""),
        ("plan_digest", "b" * 63),
        ("plan_digest", "b" * 65),
        ("plan_digest", "B" * 64),
        ("plan_digest", DIGEST + "\n"),
    ],
)
def test_rejects_ambiguous_or_injectable_plan_coordinates(field, value):
    """Invalid identities cannot be interpolated into an Activity HTTP route."""
    with pytest.raises(ValueError):
        placement_request(REFERENCE | {field: value}, "prepare")


@pytest.mark.parametrize("stage", ["copy", "verify"])
@pytest.mark.parametrize("index", [None, True, False, -1, 0.0, "0"])
def test_rejects_missing_or_coerced_member_indices(stage, index):
    """Booleans, strings and floats cannot silently select a frozen member."""
    with pytest.raises(ValueError):
        placement_request(REFERENCE | {"member_index": index}, stage)


@pytest.mark.parametrize("stage", ["prepare", "publish", "remove", "", "COPY"])
@pytest.mark.parametrize("index", [0, None])
def test_rejects_member_index_on_plan_wide_or_unknown_steps(stage, index):
    """Only copy/verify may carry an index; source removal has no Activity stage."""
    with pytest.raises(ValueError):
        placement_request(REFERENCE | {"member_index": index}, stage)


@pytest.mark.parametrize("stage", ["remove", "move", "", None, "COPY"])
def test_rejects_unknown_stage_without_member_index(stage):
    """Unrecognized stages cannot be turned into a worker request."""
    with pytest.raises(ValueError):
        placement_request(REFERENCE, stage)


@pytest.mark.parametrize(
    "field,value",
    [
        ("source", {"key": "unreviewed/source", "version": "unreviewed"}),
        ("members", [{"key": "unreviewed/source"}]),
        ("platform_url", "https://unreviewed.invalid"),
        ("destination", "outside-the-reviewed-plan"),
    ],
)
def test_rejects_payload_or_runtime_overrides(field, value):
    """A reference-only command cannot smuggle alternate source or runtime authority."""
    with pytest.raises(ValueError):
        placement_request(REFERENCE | {field: value}, "prepare")


@pytest.mark.parametrize("command", [None, [], "reference", 1])
def test_non_mapping_commands_are_typed_validation_failures(command):
    """Malformed envelopes fail validation instead of becoming retryable worker crashes."""
    with pytest.raises(ValueError):
        placement_request(command, "prepare")
