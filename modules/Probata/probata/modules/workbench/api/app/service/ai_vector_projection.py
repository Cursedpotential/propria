"""Project bounded numeric vectors for the neighborhood map without any store I/O.

Inputs: one through eleven same-space single vectors. Outputs: centered PCA
coordinates normalized for regl-scatterplot and literal variance metadata.
Effects: bounded local NumPy computation only. Select after scoped retrieval;
projection is navigation geometry, never source identity or semantic certainty.
"""
from __future__ import annotations

import math


def project(vectors: list[list[float]]) -> dict:
    """Compute reproducible 2D PCA coordinates for a small stored-vector neighborhood.

    Inputs: finite equal-dimension vectors. Output: normalized points, dimensions,
    method and explained variance. Effects: no I/O. Use NumPy's existing SVD;
    degenerate vectors coincide rather than receiving invented jitter/clusters.
    """
    import numpy as np

    if not isinstance(vectors, list) or not vectors or len(vectors) > 11 or not isinstance(vectors[0], list) or not vectors[0] or len(vectors[0]) > 8192:
        raise ValueError("projection exceeds point/dimension bounds")
    dimensions = len(vectors[0])
    if any(not isinstance(row, list) or len(row) != dimensions
           or any(type(n) not in (int, float) or not math.isfinite(n) for n in row) for row in vectors):
        raise ValueError("vectors must be finite and share one space")
    matrix = np.asarray(vectors, dtype=np.float64)
    # Scale first to avoid overflow while preserving PCA geometry under uniform scaling.
    magnitude = float(np.max(np.abs(matrix)))
    if magnitude:
        matrix = matrix / magnitude
    matrix -= matrix.mean(axis=0)
    try:
        u, singular, axes = np.linalg.svd(matrix, full_matrices=False)
    except np.linalg.LinAlgError as exc:
        raise ValueError("PCA did not converge") from exc
    coordinates = np.zeros((len(vectors), 2), dtype=np.float64)
    width = min(2, len(singular))
    for axis in range(width):
        # SVD signs are arbitrary; canonicalize them for reopening identical inputs.
        pivot = int(np.argmax(np.abs(axes[axis])))
        sign = -1.0 if axes[axis, pivot] < 0 else 1.0
        coordinates[:, axis] = u[:, axis] * singular[axis] * sign
    extent = float(np.max(np.abs(coordinates)))
    if extent:
        coordinates *= 0.85 / extent
    energy = singular * singular
    total = float(energy.sum())
    variance = [(float(energy[i]) / total if total and i < len(energy) else 0.0) for i in range(2)]
    if not np.isfinite(coordinates).all():
        raise ValueError("projection is not finite")
    return {"method": "centered-pca-svd-2d/v1", "input_dimensions": dimensions,
            "point_count": len(vectors), "explained_variance": variance,
            "points": coordinates.tolist()}
