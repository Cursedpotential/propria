"""Validate U05 assignment gates without PostgreSQL, credentials or app imports."""
import json
import pytest
from .u05_pg_assignment import bind_schemas, load_assignment

@pytest.fixture
def assignment(tmp_path):
    """Return explicit synthetic assignment metadata without creating secrets or targets."""
    return dict(owner="U05", owner_chat="01a13a49-2627-7e40-809e-7d71d43177b6",
                authorization="U05 retained SMS synthetic PostgreSQL verification", target_id="synthetic-test-only",
                host="u05.invalid", port=5432, database="wb_u05_synthetic", setup_role="wb_u05_setup",
                read_role="wb_u05_reader", context_schema="wb_u05_context_test", working_schema="wb_u05_working_test",
                setup_password_file=str(tmp_path / "absent-setup-secret"), read_password_file=str(tmp_path / "absent-read-secret"),
                expected_server_address="192.0.2.1")


def test_assignment_validation_is_offline(assignment, tmp_path):
    """Accept complete ownership metadata without reading the absent password references."""
    path = tmp_path / "assignment.json"
    path.write_text(json.dumps(assignment), encoding="utf-8")
    assert load_assignment(path) == assignment
    assert bind_schemas("SELECT * FROM wb_u05_context.source JOIN wb_u05_working.message", assignment) == "SELECT * FROM wb_u05_context_test.source JOIN wb_u05_working_test.message"


@pytest.mark.parametrize("patch", [
    {"owner": "U11"}, {"host": "wb-u11-release-pg-20261025"}, {"setup_role": "postgres"},
    {"read_role": "wb_u05_setup"}, {"working_schema": "wb_u05_context_test"},
    {"context_schema": "context"}, {"context_schema": "wb_u05_bad;SELECT"},
    {"authorization": ""}, {"port": True}, {"port": 0}, {"setup_password_file": "relative.env"},
    {"unexpected_default": True},
])
def test_assignment_rejects_unowned_or_ambiguous_target(assignment, tmp_path, patch):
    """Reject unsafe target metadata offline before any credentials or connections."""
    path = tmp_path / "assignment.json"
    path.write_text(json.dumps(assignment | patch), encoding="utf-8")
    with pytest.raises(ValueError):
        load_assignment(path)

