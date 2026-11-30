"""M11_QUADRALITH candidate adapter.

The numerical routines here are experimental software, not canonical UPI physics.
"""

from .cavity_torus import KuramotoResult, TorusConfig, simulate_kuramoto
from .core_tensor import AlbertElement, ProjectionMatrix, jordan_product, projection_from_blocks
from .phase_conjugate import (
    apply_cavity_damping,
    phase_conjugate_projector,
    project_vortex_pair,
)

__all__ = [
    "AlbertElement",
    "KuramotoResult",
    "ProjectionMatrix",
    "TorusConfig",
    "apply_cavity_damping",
    "jordan_product",
    "phase_conjugate_projector",
    "project_vortex_pair",
    "projection_from_blocks",
    "simulate_kuramoto",
]
