"""Linear phase-conjugate projection and amplitude damping primitives."""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


def phase_conjugate_projector(involution: NDArray[np.generic]) -> FloatArray:
    """Return P+ = (I + J)/2 for a symmetric real involution J."""
    mirror = np.asarray(involution, dtype=np.float64)
    if mirror.ndim != 2 or mirror.shape[0] != mirror.shape[1]:
        raise ValueError("involution must be a square matrix")
    if not np.all(np.isfinite(mirror)):
        raise ValueError("involution must contain only finite values")
    identity = np.eye(mirror.shape[0], dtype=np.float64)
    if not np.allclose(mirror, mirror.T, atol=1e-12, rtol=0.0):
        raise ValueError("involution must be symmetric for an orthogonal projector")
    if not np.allclose(mirror @ mirror, identity, atol=1e-12, rtol=0.0):
        raise ValueError("J must satisfy J @ J = I")
    return 0.5 * (identity + mirror)


def apply_cavity_damping(amplitude: NDArray[np.generic], kappa: float = 0.35) -> FloatArray:
    """Scale amplitude by 1-kappa, so squared norm scales by (1-kappa)**2."""
    values = np.asarray(amplitude, dtype=np.float64)
    if not np.all(np.isfinite(values)):
        raise ValueError("amplitude must contain only finite values")
    if not np.isfinite(kappa) or not 0.0 <= kappa <= 1.0:
        raise ValueError("kappa must be finite and in [0, 1]")
    return (1.0 - kappa) * values


def project_vortex_pair(pair: NDArray[np.generic]) -> tuple[FloatArray, float]:
    """Project an opposite-sign two-component pair and report relative norm loss.

    The returned loss uses Euclidean squared norm and is not a full energy
    balance unless a physical energy functional and any reservoir are supplied.
    """
    values = np.asarray(pair, dtype=np.float64)
    if values.shape != (2,) or not np.all(np.isfinite(values)):
        raise ValueError("pair must contain two finite real amplitudes")
    swap = np.array([[0.0, 1.0], [1.0, 0.0]], dtype=np.float64)
    projected = phase_conjugate_projector(swap) @ values
    initial_norm = float(np.dot(values, values))
    if initial_norm == 0.0:
        raise ValueError("pair must have non-zero initial norm")
    relative_loss = float((initial_norm - np.dot(projected, projected)) / initial_norm)
    return projected, relative_loss
