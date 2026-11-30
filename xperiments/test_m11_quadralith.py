"""UPI-local software checks for the M11_QUADRALITH candidate adapter."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pytest

from models.m11_quadralith import (
    AlbertElement,
    ProjectionMatrix,
    TorusConfig,
    apply_cavity_damping,
    jordan_product,
    project_vortex_pair,
    simulate_kuramoto,
)

ROOT = Path(__file__).resolve().parents[1]
REPORT_PATH = ROOT / "benchmark_results.json"
PLOT_PATH = ROOT / "benchmark_results.png"
RESULTS: dict[str, Any] = {
    "model": "M11_QUADRALITH",
    "verification_type": "software_test",
    "candidate_status": "HYP",
    "overall_status": "STOP",
    "notes": [
        "A passing software test does not establish physical truth.",
        "OpenWave admission, author provenance, and independent adversarial review are not part of this UPI-local adapter.",
    ],
    "criteria": {
        "albert_jordan_product": {
            "candidate_status": "HYP",
            "software_result": "NOT_RUN",
            "stop_reason": None,
        },
        "isometry_and_nullspace_dimension": {
            "candidate_status": "STOP",
            "software_result": "NOT_RUN",
            "stop_reason": "The three phase-rotated 3x9 block coefficients were not specified.",
        },
        "klein_gordon_dispersion": {
            "candidate_status": "STOP",
            "software_result": "NOT_RUN",
            "stop_reason": "No wave equation, field domain, or independent wave solver was supplied.",
        },
        "derrick_soliton_stability": {
            "candidate_status": "STOP",
            "software_result": "NOT_RUN",
            "stop_reason": "No soliton evolution equation or perturbation coupling was supplied.",
        },
        "annihilation_energy_conservation": {
            "candidate_status": "STOP",
            "software_result": "NOT_RUN",
            "stop_reason": "The energy functional and any energy-reservoir accounting were not supplied.",
        },
        "kuramoto_phase_locking": {
            "candidate_status": "HYP",
            "software_result": "NOT_RUN",
            "stop_reason": None,
        },
        "cavity_damping_ratio": {
            "candidate_status": "HYP",
            "software_result": "NOT_RUN",
            "stop_reason": None,
        },
    },
}


def _write_report() -> None:
    REPORT_PATH.write_text(json.dumps(RESULTS, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    criteria = RESULTS["criteria"]
    names = list(criteria)
    colors = [
        (
            "#4c9f70"
            if criteria[name]["software_result"] == "PASS"
            else "#c44e52" if criteria[name]["software_result"] == "FAIL" else "#b7791f"
        )
        for name in names
    ]
    fig, axis = plt.subplots(figsize=(11, 4.5))
    axis.barh(names, [1] * len(names), color=colors)
    axis.set_xlim(0, 1)
    axis.set_xticks([])
    axis.set_title("M11_QUADRALITH — software checks / STOP records")
    axis.invert_yaxis()
    fig.tight_layout()
    fig.savefig(PLOT_PATH, dpi=150)
    plt.close(fig)


@pytest.fixture(scope="module", autouse=True)
def export_benchmark_artifacts():
    yield
    _write_report()


def test_isometry_and_nullspace_dimension() -> None:
    # This fixture tests the checker only; it is not the unspecified M11 matrix.
    projection = ProjectionMatrix(np.eye(3, 27, dtype=np.float64))
    nullspace = projection.nullspace_basis()

    assert projection.verify_isometry()
    assert nullspace.shape == (27, 24)
    assert np.allclose(projection.matrix @ nullspace, 0.0, atol=1e-12)
    RESULTS["criteria"]["isometry_and_nullspace_dimension"].update(
        software_result="PASS",
        fixture="synthetic coordinate projection; not M11 P_3x27",
        candidate_status="STOP",
    )


def test_albert_jordan_product() -> None:
    rng = np.random.default_rng(2026)
    coordinates = rng.normal(size=27)
    identity_coordinates = np.zeros(27, dtype=np.float64)
    identity_coordinates[:3] = 1.0
    element = AlbertElement(coordinates)
    identity = AlbertElement(identity_coordinates)

    left = jordan_product(identity, element)
    right = jordan_product(element, identity)

    assert np.allclose(left.coordinates, element.coordinates, atol=1e-12)
    assert np.allclose(left.coordinates, right.coordinates, atol=1e-12)
    RESULTS["criteria"]["albert_jordan_product"].update(
        software_result="PASS",
        candidate_status="HYP",
        checks=["identity_element", "commutativity"],
        random_seed=2026,
    )


def test_klein_gordon_dispersion() -> None:
    pytest.skip(
        "STOP: M11 supplies no wave equation or independent field solver; "
        "fitting synthetic values to the target dispersion would be circular."
    )


def test_derrick_soliton_stability() -> None:
    pytest.skip(
        "STOP: M11 supplies no soliton evolution equation, energy functional, "
        "or defined 32/64 Hz perturbation coupling."
    )


def test_annihilation_energy_conservation() -> None:
    projected, euclidean_norm_loss = project_vortex_pair(np.array([1.0, -1.0]))

    assert np.allclose(projected, 0.0, atol=1e-12)
    assert euclidean_norm_loss == pytest.approx(1.0)
    RESULTS["criteria"]["annihilation_energy_conservation"].update(
        software_result="PROJECTOR_ONLY_NORM_LOSS",
        euclidean_squared_norm_loss=euclidean_norm_loss,
        candidate_status="STOP",
        stop_reason=(
            "P+ removes 100% of this anti-phase pair's Euclidean squared norm; "
            "a physical energy balance requires a declared energy functional and reservoir."
        ),
    )


def test_kuramoto_phase_locking() -> None:
    config = TorusConfig()
    result = simulate_kuramoto(config)
    steady_state = result.times >= 0.150
    steady_order = float(np.mean(result.order_parameter[steady_state]))
    steady_impedance = float(np.mean(result.phase_impedance[steady_state]))
    final_order = float(result.order_parameter[-1])
    final_impedance = float(result.phase_impedance[-1])

    criterion_passed = steady_order >= 0.90 and steady_impedance <= 0.25
    RESULTS["criteria"]["kuramoto_phase_locking"].update(
        software_result="PASS" if criterion_passed else "FAIL",
        candidate_status="HYP",
        final_order_parameter=final_order,
        final_phase_impedance=final_impedance,
        steady_state_mean_order_parameter=steady_order,
        steady_state_mean_phase_impedance=steady_impedance,
        measurement_window_start_seconds=0.150,
        time_step_seconds=config.time_step,
        duration_seconds=config.duration,
        carrier_hz=config.carrier_hz,
        coupling_per_second=config.coupling,
        gamma_damp_per_second=config.gamma_damp,
        target_phase_offsets=list(config.target_phase_offsets),
        seed=config.seed,
        frame="co-rotating with each declared cavity target phase",
    )
    assert result.times.shape == (config.steps + 1,)
    assert steady_order >= 0.90
    assert steady_impedance <= 0.25

    offsets = tuple(np.linspace(-0.05, 0.05, config.rows * config.columns))
    offset_config = TorusConfig(target_phase_offsets=offsets)
    offset_result = simulate_kuramoto(offset_config)
    target_phase = offset_config.omega_0 * offset_result.times[-1] + np.asarray(
        offsets, dtype=np.float64
    ).reshape(config.rows, config.columns)
    wrapped_target_error = np.angle(np.exp(1j * (offset_result.phases[-1] - target_phase)))
    assert np.max(np.abs(wrapped_target_error)) < 0.05


def test_cavity_damping_squared_amplitude_ratio() -> None:
    initial = np.array([1.0, -0.5], dtype=np.float64)
    damped = apply_cavity_damping(initial, kappa=0.35)
    ratio = float(np.dot(damped, damped) / np.dot(initial, initial))

    RESULTS["criteria"]["cavity_damping_ratio"].update(
        software_result="MEASURED",
        candidate_status="HYP",
        squared_amplitude_ratio=ratio,
        kappa=0.35,
    )
    assert ratio == pytest.approx(0.4225, abs=1e-12)
    RESULTS["criteria"]["cavity_damping_ratio"]["software_result"] = "PASS"
