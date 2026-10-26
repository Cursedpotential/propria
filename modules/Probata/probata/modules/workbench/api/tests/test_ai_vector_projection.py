"""Exercise map geometry and bounds independently of transport and source identity."""
import math

import pytest
from app.service.ai_vector_projection import project


def test_projection_preserves_collinear_order_and_uniform_scaling():
    first = project([[0, 0, 0], [1, 2, 3], [2, 4, 6]])
    second = project([[0, 0, 0], [10, 20, 30], [20, 40, 60]])
    assert second["points"] == first["points"]
    assert first["points"][0][0] < first["points"][1][0] < first["points"][2][0]
    assert first["explained_variance"][0] == pytest.approx(1)


def test_single_identical_and_extreme_vectors_do_not_invent_clusters():
    assert project([[3, 3]])["points"] == [[0, 0]]
    assert project([[3, 3]] * 3)["points"] == [[0, 0]] * 3
    points = project([[1e308, -1e308], [-1e308, 1e308]])["points"]
    assert all(math.isfinite(n) and abs(n) <= 0.851 for row in points for n in row)


@pytest.mark.parametrize("vectors", [[], [[1], [1, 2]], [[True]], [[float("nan")]], [[float("inf")]], [[1]] * 12, [[0] * 8193]])
def test_invalid_or_over_budget_projection_is_explicit(vectors):
    with pytest.raises(ValueError):
        project(vectors)
