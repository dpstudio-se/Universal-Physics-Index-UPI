"""A reproducible 3x4 nearest-neighbour Kuramoto torus experiment."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class TorusConfig:
    """Declared numerical settings for the 12-oscillator cavity-feedback run."""

    rows: int = 3
    columns: int = 4
    coupling: float = 15.0
    gamma_damp: float = 34.0
    carrier_hz: float = 8.0
    time_step: float = 0.0005
    duration: float = 0.250
    seed: int = 11
    target_phase_offsets: tuple[float, ...] = (0.0,) * 12

    def __post_init__(self) -> None:
        if self.rows != 3 or self.columns != 4:
            raise ValueError("the declared torus is exactly 3x4")
        if self.coupling < 0.0 or not np.isfinite(self.coupling):
            raise ValueError("coupling must be finite and non-negative")
        if self.gamma_damp < 0.0 or not np.isfinite(self.gamma_damp):
            raise ValueError("gamma_damp must be finite and non-negative")
        if self.carrier_hz <= 0.0 or not np.isfinite(self.carrier_hz):
            raise ValueError("carrier_hz must be positive and finite")
        if self.time_step <= 0.0 or self.duration <= 0.0:
            raise ValueError("time_step and duration must be positive")
        offsets = np.asarray(self.target_phase_offsets, dtype=np.float64)
        if offsets.shape != (self.rows * self.columns,) or not np.all(np.isfinite(offsets)):
            raise ValueError("target_phase_offsets must contain 12 finite values")
        steps = self.duration / self.time_step
        if not np.isclose(steps, round(steps), atol=1e-12, rtol=0.0):
            raise ValueError("duration must be an integer multiple of time_step")

    @property
    def omega_0(self) -> float:
        """Carrier angular frequency in radians per second."""
        return float(2.0 * np.pi * self.carrier_hz)

    @property
    def steps(self) -> int:
        return int(round(self.duration / self.time_step))


@dataclass(frozen=True)
class KuramotoResult:
    """Time series from the co-rotating-frame Kuramoto integration."""

    times: FloatArray
    phases: FloatArray
    order_parameter: FloatArray
    phase_impedance: FloatArray


def _phase_derivative(
    phases: FloatArray,
    time: float,
    omega_0: float,
    coupling: float,
    gamma_damp: float,
    target_phase_offsets: FloatArray,
) -> FloatArray:
    sine_sum = (
        np.sin(np.roll(phases, 1, axis=0) - phases)
        + np.sin(np.roll(phases, -1, axis=0) - phases)
        + np.sin(np.roll(phases, 1, axis=1) - phases)
        + np.sin(np.roll(phases, -1, axis=1) - phases)
    )
    target_phase = omega_0 * time + target_phase_offsets
    cavity_feedback = -gamma_damp * np.sin(phases - target_phase)
    return omega_0 + coupling * sine_sum + cavity_feedback


def simulate_kuramoto(
    config: TorusConfig | None = None,
    initial_phases: NDArray[np.generic] | None = None,
) -> KuramotoResult:
    """Integrate a 3x4 Kuramoto torus with periodic coupling and phase feedback.

    Phase impedance is measured from each oscillator's error relative to its
    declared co-rotating cavity target.
    """
    if config is None:
        config = TorusConfig()
    if initial_phases is None:
        phases = np.random.default_rng(config.seed).uniform(
            -np.pi, np.pi, size=(config.rows, config.columns)
        )
    else:
        phases = np.asarray(initial_phases, dtype=np.float64).copy()
        if phases.shape != (config.rows, config.columns):
            raise ValueError(f"initial_phases must have shape {(config.rows, config.columns)}")
        if not np.all(np.isfinite(phases)):
            raise ValueError("initial_phases must contain only finite values")

    phase_offsets = np.asarray(config.target_phase_offsets, dtype=np.float64).reshape(
        config.rows, config.columns
    )

    times = np.arange(config.steps + 1, dtype=np.float64) * config.time_step
    phase_history = np.empty((config.steps + 1, config.rows, config.columns), dtype=np.float64)
    phase_history[0] = phases
    for index in range(config.steps):
        dt = config.time_step
        time = times[index]
        k1 = _phase_derivative(
            phases, time, config.omega_0, config.coupling, config.gamma_damp, phase_offsets
        )
        k2 = _phase_derivative(
            phases + 0.5 * dt * k1,
            time + 0.5 * dt,
            config.omega_0,
            config.coupling,
            config.gamma_damp,
            phase_offsets,
        )
        k3 = _phase_derivative(
            phases + 0.5 * dt * k2,
            time + 0.5 * dt,
            config.omega_0,
            config.coupling,
            config.gamma_damp,
            phase_offsets,
        )
        k4 = _phase_derivative(
            phases + dt * k3,
            time + dt,
            config.omega_0,
            config.coupling,
            config.gamma_damp,
            phase_offsets,
        )
        phases = phases + (dt / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)
        phase_history[index + 1] = phases

    relative_phases = (
        phase_history - config.omega_0 * times[:, None, None] - phase_offsets[None, :, :]
    )
    complex_order = np.mean(np.exp(1j * relative_phases), axis=(1, 2))
    order_parameter = np.abs(complex_order)
    phase_impedance = np.abs(complex_order.imag) / (np.abs(complex_order.real) + 1e-6)
    return KuramotoResult(times, phase_history, order_parameter, phase_impedance)
