"""Real-coordinate Albert algebra and projection-matrix validation.

The projection's three 3x9 blocks are inputs: their coefficients and phase action
are not determined by the candidate specification supplied so far.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import pi, sqrt

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]
OCTONION_DIMENSION = 8
ALBERT_DIMENSION = 27
PROJECTION_DIMENSION = 3
PHASE_ANGLES = (0.0, 2.0 * pi / 3.0, 4.0 * pi / 3.0)
PHI = (1.0 + sqrt(5.0)) / 2.0
PROJECTION_SCALE = 1.0 / sqrt(6.0 * (1.0 + PHI**2))

_FANO_TRIPLES = (
    (1, 2, 3),
    (1, 4, 5),
    (1, 7, 6),
    (2, 4, 6),
    (2, 5, 7),
    (3, 4, 7),
    (3, 6, 5),
)


def _as_finite_float_array(
    value: NDArray[np.generic], shape: tuple[int, ...], name: str
) -> FloatArray:
    array = np.asarray(value, dtype=np.float64)
    if array.shape != shape:
        raise ValueError(f"{name} must have shape {shape}, got {array.shape}")
    if not np.all(np.isfinite(array)):
        raise ValueError(f"{name} must contain only finite values")
    return array


def octonion_conjugate(value: NDArray[np.generic]) -> FloatArray:
    """Return conjugation in the declared real-plus-seven-imaginary basis."""
    octonion = _as_finite_float_array(value, (OCTONION_DIMENSION,), "octonion")
    result: FloatArray = octonion.copy()
    result[1:] *= -1.0
    return result


def octonion_multiply(left: NDArray[np.generic], right: NDArray[np.generic]) -> FloatArray:
    """Multiply octonions using the explicitly oriented Fano-plane convention."""
    a = _as_finite_float_array(left, (OCTONION_DIMENSION,), "left")
    b = _as_finite_float_array(right, (OCTONION_DIMENSION,), "right")
    result: FloatArray = np.zeros(OCTONION_DIMENSION, dtype=np.float64)
    result[0] = a[0] * b[0] - np.dot(a[1:], b[1:])
    result[1:] = a[0] * b[1:] + b[0] * a[1:]

    for i, j, k in _FANO_TRIPLES:
        i -= 1
        j -= 1
        k -= 1
        result[k + 1] += a[i + 1] * b[j + 1] - a[j + 1] * b[i + 1]
        result[i + 1] += a[j + 1] * b[k + 1] - a[k + 1] * b[j + 1]
        result[j + 1] += a[k + 1] * b[i + 1] - a[i + 1] * b[k + 1]
    return result


@dataclass(frozen=True)
class AlbertElement:
    """An element of J3(O), stored as three real and three octonion coordinates.

    Coordinate order is (x11, x22, x33, x12[0:8], x23[0:8], x31[0:8]).
    """

    coordinates: FloatArray

    def __post_init__(self) -> None:
        array = _as_finite_float_array(self.coordinates, (ALBERT_DIMENSION,), "coordinates").copy()
        array.setflags(write=False)
        object.__setattr__(self, "coordinates", array)

    def to_hermitian_matrix(self) -> FloatArray:
        """Expand to a 3x3 Hermitian matrix of real-coordinate octonions."""
        matrix = np.zeros((3, 3, OCTONION_DIMENSION), dtype=np.float64)
        matrix[0, 0, 0], matrix[1, 1, 0], matrix[2, 2, 0] = self.coordinates[:3]
        x12 = self.coordinates[3:11]
        x23 = self.coordinates[11:19]
        x31 = self.coordinates[19:27]
        matrix[0, 1], matrix[1, 0] = x12, octonion_conjugate(x12)
        matrix[1, 2], matrix[2, 1] = x23, octonion_conjugate(x23)
        matrix[2, 0], matrix[0, 2] = x31, octonion_conjugate(x31)
        return matrix

    @classmethod
    def from_hermitian_matrix(cls, matrix: NDArray[np.generic]) -> AlbertElement:
        """Encode a Hermitian 3x3 octonion matrix in the declared coordinate order."""
        value = np.asarray(matrix, dtype=np.float64)
        if value.shape != (3, 3, OCTONION_DIMENSION) or not np.all(np.isfinite(value)):
            raise ValueError("matrix must be a finite 3x3 matrix of 8-component octonions")
        if not np.allclose(
            value, np.swapaxes(value, 0, 1) * np.array([1, -1, -1, -1, -1, -1, -1, -1]), atol=1e-12
        ):
            raise ValueError("matrix must be Hermitian under octonion conjugation")
        if np.any(np.abs(value[[0, 1, 2], [0, 1, 2], 1:]) > 1e-12):
            raise ValueError("diagonal entries must be real")

        coordinates = np.concatenate(
            (
                value[0, 0, :1],
                value[1, 1, :1],
                value[2, 2, :1],
                value[0, 1],
                value[1, 2],
                value[2, 0],
            )
        )
        return cls(coordinates)


def jordan_product(left: AlbertElement, right: AlbertElement) -> AlbertElement:
    """Return the Albert Jordan product x∘y = (xy + yx)/2."""
    if not isinstance(left, AlbertElement) or not isinstance(right, AlbertElement):
        raise TypeError("jordan_product requires two AlbertElement values")
    a = left.to_hermitian_matrix()
    b = right.to_hermitian_matrix()
    ab = np.zeros_like(a)
    ba = np.zeros_like(a)
    for row in range(3):
        for column in range(3):
            for inner in range(3):
                ab[row, column] += octonion_multiply(a[row, inner], b[inner, column])
                ba[row, column] += octonion_multiply(b[row, inner], a[inner, column])
    return AlbertElement.from_hermitian_matrix(0.5 * (ab + ba))


@dataclass(frozen=True)
class ProjectionMatrix:
    """A supplied 3x27 projection matrix with isometry and nullity checks."""

    matrix: FloatArray

    def __post_init__(self) -> None:
        array = _as_finite_float_array(
            self.matrix, (PROJECTION_DIMENSION, ALBERT_DIMENSION), "matrix"
        ).copy()
        array.setflags(write=False)
        object.__setattr__(self, "matrix", array)

    def verify_isometry(self, tolerance: float = 1e-12) -> bool:
        """Check row isometry and the required 24-dimensional kernel."""
        if not np.isfinite(tolerance) or tolerance <= 0.0:
            raise ValueError("tolerance must be a positive finite number")
        gram = self.matrix @ self.matrix.T
        rank = int(np.linalg.matrix_rank(self.matrix, tol=tolerance))
        return bool(
            np.allclose(gram, np.eye(PROJECTION_DIMENSION), atol=tolerance, rtol=0.0)
            and ALBERT_DIMENSION - rank == 24
        )

    def nullspace_basis(self, tolerance: float = 1e-12) -> FloatArray:
        """Return an orthonormal basis for ker(P), or reject a non-24D nullspace."""
        if not np.isfinite(tolerance) or tolerance <= 0.0:
            raise ValueError("tolerance must be a positive finite number")
        singular_values: FloatArray
        right_vectors: FloatArray
        _, singular_values, right_vectors = np.linalg.svd(self.matrix, full_matrices=True)
        rank = int(np.count_nonzero(singular_values > tolerance))
        if ALBERT_DIMENSION - rank != 24:
            raise ValueError(f"expected a 24-dimensional nullspace, got {ALBERT_DIMENSION - rank}")
        basis = _as_finite_float_array(
            right_vectors[rank:].T, (ALBERT_DIMENSION, 24), "nullspace basis"
        )
        basis_copy: FloatArray = basis.copy()
        return basis_copy


def projection_from_blocks(blocks: NDArray[np.generic]) -> ProjectionMatrix:
    """Scale and concatenate three already phase-rotated 3x9 blocks.

    The block coefficients and how each phase acts on a block remain model inputs;
    this function does not infer them.
    """
    value = np.asarray(blocks, dtype=np.float64)
    if value.shape != (3, 3, 9):
        raise ValueError(f"blocks must have shape (3, 3, 9), got {value.shape}")
    if not np.all(np.isfinite(value)):
        raise ValueError("blocks must contain only finite values")
    return ProjectionMatrix(PROJECTION_SCALE * np.concatenate(tuple(value), axis=1))
