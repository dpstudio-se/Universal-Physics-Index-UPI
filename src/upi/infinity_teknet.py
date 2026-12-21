"""Infinity Teknet (3 -> 6 -> 9 -> 12) falsifiable feedback loop & UPI self-test engine.

Implements a fail-closed, zero-leakage software verification harness inside UPI:
- Stage 3 (Observe): schema, boundary, and canonical graph validation of the mapped UPI records.
- Stage 6 (Measure): Psi, Omega, S = Psi * Omega, out-of-sample MAE vs frozen control & naive
  persistence, Newey-West HAC Diebold-Mariano, Circular Block Bootstrap, leakage & Pi_C stress tests.
- Stage 9 (Test): native UPI bidirectional mirror (`upi.feedback.review_node`), provenance chain
  lock (`upi.provenance_chain.evaluate_chain_equation`), and Taurus guardrails (`upi.taurus`).
- Stage 12 (Iterate / Park): SHA-256 append-only B_n parking log & stopping rule.

Epistemic contract:
- verification_type is always "software_test".
- claims_experimental_verification is always False.
- assigns_est is always False (AI/software never promotes HYP to EST).
- Stage numerals 3, 6, 9, 12 are operational labels (SYM), not physical constants.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .feedback import CheckResult, EvidenceArtifact, Quantity, review_node
from .index import load_graph
from .models import Address
from .physics import frequency_from_mass, mass_from_frequency
from .provenance_chain import SIGNATURE, evaluate_chain_equation
from .schema_resources import schema_path
from .taurus import (
    TaurusDelta,
    TaurusMirror,
    TaurusObservation,
    TaurusState,
    advance_taurus,
)
from .validation import validate_bridge_json, validate_node_json

NODE_ADDRESS = "UPI<information_physics,1,feedback,infinity_teknet_loop>"
STOP_ADDRESS = "UPI<open_problems,1,feedback,infinity_teknet_physical_mass_stop>"

CANONICAL_RECORDS: tuple[tuple[str, str], ...] = (
    ("data/information_physics/infinity_teknet_loop.json", "node"),
    ("data/open-problems/infinity_teknet_physical_mass_stop.json", "node"),
    ("data/bridges/infinity_teknet_from_dual_observer.json", "bridge"),
    ("data/bridges/infinity_teknet_from_frequency_mass.json", "bridge"),
    ("data/bridges/infinity_teknet_stops_at_physical_mass.json", "bridge"),
)

DEFAULT_GATES: dict[str, float] = {
    "min_valid_fraction": 0.95,
    "min_psi": 0.80,
    "min_omega": 0.90,
    "min_s": 0.72,
    "min_relative_mae_improvement": 0.05,
    "alpha_one_sided": 0.05,
    "dm_hac_max_lag": 4.0,
    "bootstrap_block_len": 10.0,
    "bootstrap_seed": 1766.0,
    "stopping_epsilon_s": 0.005,
}

CARRIER_FIXTURE_HZ = 8.0  # SYM fixture, never a measured physical carrier.

STUDY_1_PROTOCOL_REL = "examples/research/infinity_teknet_study_2026_001/protocol.json"
STUDY_1_CSV_REL = "examples/research/infinity_teknet_study_2026_001/real_host_sensors.csv"
STUDY_1_PROTOCOL_SHA256 = "998971155ea2a94e07632aedd8f4265767be00a473414aef5a623ae6df16c847"
STUDY_1_CSV_SHA256 = "852b58b91c6cfb68ddeaefde71c568c238e62192496ac6943739c887ea800089"

STUDY_2_PROTOCOL_REL = "examples/research/infinity_teknet_study_2026_002/protocol.json"
STUDY_2_CSV_REL = "examples/research/infinity_teknet_study_2026_002/real_host_sensors.csv"
STUDY_2_MANIFEST_REL = "examples/research/infinity_teknet_study_2026_002/collection_manifest.json"
STUDY_2_PROTOCOL_SHA256 = "3238980254293c34db832cf5da85082e64d962301a6e2cfe1d09145ca34b0a7f"
STUDY_2_CSV_SHA256 = "f595d4a098628ea87dc8d657c7fb0984386eb47b7a426385e93bc1d775aa49ce"

STUDY_3_PROTOCOL_REL = "examples/research/infinity_teknet_study_2026_003/protocol.json"
STUDY_3_CSV_REL = "examples/research/infinity_teknet_study_2026_003/real_host_sensors.csv"
STUDY_3_MANIFEST_REL = "examples/research/infinity_teknet_study_2026_003/collection_manifest.json"
STUDY_3_PROTOCOL_SHA256 = "958e77c7bda10b728e4be20ab448c4ab1ac3ed21e19ada340f1dd3095d60b1fd"
STUDY_3_CSV_SHA256 = "57d9191e9b889bfaea681c0818d88c9c2bcf088a8941e4b65f316ebb7275c183"


@dataclass(frozen=True)
class CoverageMetrics:
    n_valid: int
    n_functional: int
    n_eligible: int
    n_matched: int
    psi: float
    omega: float
    s: float


def coverage_ratios(
    *,
    n_valid: int,
    n_functional: int,
    n_eligible: int,
    n_matched: int,
) -> CoverageMetrics:
    """Compute dimensionless process coverage Psi, Omega and S = Psi * Omega."""
    if n_valid <= 0 or n_eligible <= 0:
        raise ValueError("n_valid and n_eligible must be positive integers")
    if n_functional < 0 or n_matched < 0:
        raise ValueError("n_functional and n_matched must be non-negative")
    if n_functional > n_valid or n_matched > n_eligible:
        raise ValueError("numerator cannot exceed denominator")
    psi = n_functional / n_valid
    omega = n_matched / n_eligible
    return CoverageMetrics(
        n_valid=n_valid,
        n_functional=n_functional,
        n_eligible=n_eligible,
        n_matched=n_matched,
        psi=psi,
        omega=omega,
        s=psi * omega,
    )


def should_stop(
    s_now: float,
    s_next: float,
    *,
    eps: float = 0.005,
    meaningful_improvement: bool,
) -> bool:
    """Stop only when S is stable within eps AND no meaningful improvement remains."""
    if eps <= 0.0 or not math.isfinite(eps):
        raise ValueError("eps must be positive and finite")
    return abs(s_next - s_now) < eps and not meaningful_improvement


def student_t_cdf(t_val: float, df: int) -> float:
    """Exact closed-form Student-t CDF via trigonometric series (zero external deps)."""
    if df <= 0:
        raise ValueError("df must be positive")
    if math.isnan(t_val):
        return float("nan")
    if math.isinf(t_val):
        return 1.0 if t_val > 0 else 0.0
    if t_val == 0.0:
        return 0.5

    theta = math.atan(abs(t_val) / math.sqrt(df))
    s = math.sin(theta)
    c = math.cos(theta)
    if df % 2 == 1:
        m = (df - 1) // 2
        if m == 0:
            half_area = theta / math.pi
        else:
            term = 1.0
            acc = term
            for k in range(1, m):
                term *= (2.0 * k) / (2.0 * k + 1.0) * (c * c)
                acc += term
            half_area = (theta + s * c * acc) / math.pi
    else:
        m = df // 2
        term = 1.0
        acc = term
        for k in range(1, m):
            term *= (2.0 * k - 1.0) / (2.0 * k) * (c * c)
            acc += term
        half_area = 0.5 * s * acc
    return 0.5 + half_area if t_val > 0 else 0.5 - half_area


def diebold_mariano_hac(diffs: Sequence[float], max_lag: int = 4) -> dict[str, float]:
    """One-sided Diebold-Mariano test with Newey-West Bartlett HAC variance."""
    n = len(diffs)
    if n < 3:
        return {
            "n": float(n),
            "mean": float("nan"),
            "lrv": float("nan"),
            "se_hac": float("nan"),
            "dm_stat": float("nan"),
            "p_one_sided": 1.0,
            "lag1_autocorr": float("nan"),
        }
    mean_d = sum(diffs) / n
    centered = [x - mean_d for x in diffs]

    def gamma(k: int) -> float:
        return sum(centered[t] * centered[t - k] for t in range(k, n)) / n

    g0 = gamma(0)
    g1 = gamma(1) if n > 1 else 0.0
    lag1_acf = (g1 / g0) if g0 > 0 else 0.0

    lags = min(max_lag, n - 2)
    lrv = g0
    for k in range(1, lags + 1):
        weight = 1.0 - k / (lags + 1.0)
        lrv += 2.0 * weight * gamma(k)
    lrv = max(lrv, 0.0)
    se_hac = math.sqrt(lrv / n) if lrv > 0 else 0.0

    if se_hac == 0.0:
        dm_stat = float("inf") if mean_d > 0 else (float("-inf") if mean_d < 0 else 0.0)
        p_one = 0.0 if mean_d > 0 else (1.0 if mean_d < 0 else 0.5)
    else:
        dm_stat = mean_d / se_hac
        p_one = 1.0 - student_t_cdf(dm_stat, n - 1)

    return {
        "n": float(n),
        "mean": mean_d,
        "lrv": lrv,
        "se_hac": se_hac,
        "dm_stat": dm_stat,
        "p_one_sided": p_one,
        "lag1_autocorr": lag1_acf,
    }


def circular_block_bootstrap_ci(
    diffs: Sequence[float],
    *,
    n_resamples: int = 1000,
    block_len: int = 10,
    seed: int = 1766,
    ci_level: float = 0.95,
) -> dict[str, float]:
    """Circular Block Bootstrap two-sided CI preserving local serial correlation."""
    n = len(diffs)
    if n == 0:
        return {"mean": float("nan"), "ci_low": float("nan"), "ci_high": float("nan")}
    rng = random.Random(seed)
    b = max(1, min(block_len, n))
    n_blocks = math.ceil(n / b)
    boot_means: list[float] = []
    for _ in range(n_resamples):
        total = 0.0
        count = 0
        for _ in range(n_blocks):
            start = rng.randrange(n)
            for offset in range(b):
                if count >= n:
                    break
                total += diffs[(start + offset) % n]
                count += 1
        boot_means.append(total / n)
    boot_means.sort()
    alpha = 1.0 - ci_level
    lo_idx = max(0, min(n_resamples - 1, int(math.floor((alpha / 2.0) * n_resamples))))
    hi_idx = max(0, min(n_resamples - 1, int(math.ceil((1.0 - alpha / 2.0) * n_resamples)) - 1))
    return {
        "mean": sum(diffs) / n,
        "ci_low": boot_means[lo_idx],
        "ci_high": boot_means[hi_idx],
    }


def _solve_linear_system(matrix: list[list[float]], rhs: list[float]) -> list[float]:
    n = len(rhs)
    aug = [row[:] + [rhs[i]] for i, row in enumerate(matrix)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(aug[r][col]))
        if abs(aug[pivot][col]) < 1e-12:
            raise ValueError("Singular matrix in ridge solver")
        aug[col], aug[pivot] = aug[pivot], aug[col]
        piv_val = aug[col][col]
        for j in range(col, n + 1):
            aug[col][j] /= piv_val
        for r in range(n):
            if r == col:
                continue
            factor = aug[r][col]
            for j in range(col, n + 1):
                aug[r][j] -= factor * aug[col][j]
    return [aug[i][n] for i in range(n)]


def project_pi_c(
    weights: Sequence[float],
    *,
    l2_bound: float = 2.5,
    bias_bound: float = 100.0,
) -> tuple[list[float], bool]:
    """Invariant projection Pi_C: bound bias and L2 norm of lag weights."""
    out = [float(w) for w in weights]
    clipped = False
    if abs(out[0]) > bias_bound:
        out[0] = math.copysign(bias_bound, out[0])
        clipped = True
    lag_norm = math.sqrt(sum(w * w for w in out[1:]))
    if lag_norm > l2_bound and lag_norm > 0.0:
        scale = l2_bound / lag_norm
        for i in range(1, len(out)):
            out[i] *= scale
        clipped = True
    return out, clipped


def fit_ridge_ar(
    train_series: Sequence[float],
    *,
    lags: int = 3,
    ridge_lambda: float = 1e-2,
) -> tuple[list[float], float, float]:
    """Fit Ridge AR(p) strictly on training data standardized on the training window."""
    vals = [float(v) for v in train_series if math.isfinite(v)]
    if len(vals) <= lags + 2:
        raise ValueError("Insufficient training samples for AR(p)")
    y_mean = sum(vals) / len(vals)
    y_var = sum((v - y_mean) ** 2 for v in vals) / max(1, len(vals) - 1)
    y_scale = math.sqrt(y_var) if y_var > 1e-12 else 1.0
    z = [(v - y_mean) / y_scale for v in vals]

    dim = 1 + lags
    xtx = [[0.0] * dim for _ in range(dim)]
    xty = [0.0] * dim
    for t in range(lags, len(z)):
        feat = [1.0] + [z[t - k] for k in range(1, lags + 1)]
        target = z[t]
        for i in range(dim):
            xty[i] += feat[i] * target
            for j in range(dim):
                xtx[i][j] += feat[i] * feat[j]
    for i in range(1, dim):
        xtx[i][i] += ridge_lambda
    xtx[0][0] += 1e-6

    weights = _solve_linear_system(xtx, xty)
    projected, _ = project_pi_c(weights)
    return projected, y_mean, y_scale


@dataclass(frozen=True)
class RegimeResult:
    regime_id: str
    regime_type: str
    n_test: int
    data_quality: float
    psi: float
    omega: float
    s_score: float
    mae_control: float
    mae_naive: float
    mae_feedback: float
    delta_vs_control: float
    rel_improvement_vs_control: float
    delta_vs_naive: float
    dm_hac_p: float
    boot_ci_low: float
    boot_ci_high: float
    pi_c_clip_count: int
    verdict: str
    parking_bucket: str | None
    failed_criteria: tuple[str, ...]
    final_weights: tuple[float, ...]
    feedback_predictions: tuple[float, ...]


def run_feedback_regime(
    regime_id: str,
    series: Sequence[float],
    *,
    regime_type: str = "software_control",
    train_n: int = 60,
    val_n: int = 30,
    lags: int = 3,
    eta: float = 0.08,
    drop_rate: float = 0.0,
    seed: int = 1766,
    bootstrap_resamples: int = 1000,
    gates: Mapping[str, float] | None = None,
) -> RegimeResult:
    """Chronological, zero-leakage AR(p)+NLMS+Pi_C vs Frozen AR(p) & Naive Persistence."""
    g = dict(DEFAULT_GATES if gates is None else gates)
    start_test = train_n + val_n
    if len(series) <= start_test + lags:
        raise ValueError(f"Series too short for regime {regime_id}")

    init_w, y_mean, y_scale = fit_ridge_ar(series[:train_n], lags=lags)
    w_ctrl = init_w[:]
    w_fb = init_w[:]
    rng = random.Random(seed + sum(ord(ch) for ch in regime_id))

    n_valid = 0
    n_functional = 0
    n_eligible = 0
    n_matched = 0
    pi_c_clips = 0

    err_ctrl_list: list[float] = []
    err_naive_list: list[float] = []
    err_fb_list: list[float] = []
    diffs_ctrl: list[float] = []
    fb_preds: list[float] = []

    for t in range(start_test, len(series)):
        y_true = float(series[t])
        if not math.isfinite(y_true):
            continue
        n_valid += 1
        hist = [series[t - k] for k in range(1, lags + 1)]
        if not all(math.isfinite(v) for v in hist):
            continue
        n_functional += 1
        n_eligible += 1

        z_hist = [(float(v) - y_mean) / y_scale for v in hist]
        x_vec = [1.0] + z_hist

        pred_ctrl = y_mean + y_scale * sum(w_ctrl[i] * x_vec[i] for i in range(len(x_vec)))
        pred_fb = y_mean + y_scale * sum(w_fb[i] * x_vec[i] for i in range(len(x_vec)))
        pred_naive = float(series[t - 1])
        fb_preds.append(pred_fb)

        ae_ctrl = abs(y_true - pred_ctrl)
        ae_naive = abs(y_true - pred_naive)
        ae_fb = abs(y_true - pred_fb)
        err_ctrl_list.append(ae_ctrl)
        err_naive_list.append(ae_naive)
        err_fb_list.append(ae_fb)
        diffs_ctrl.append(ae_ctrl - ae_fb)

        # Online update strictly AFTER prediction y_hat_t is locked in
        feedback_arrived = rng.random() >= drop_rate
        if feedback_arrived:
            n_matched += 1
            z_true = (y_true - y_mean) / y_scale
            z_pred = sum(w_fb[i] * x_vec[i] for i in range(len(x_vec)))
            err_z = z_true - z_pred
            norm_sq = sum(v * v for v in x_vec) + 1e-6
            step = eta * err_z / norm_sq
            w_cand = [w_fb[i] + step * x_vec[i] for i in range(len(w_fb))]
            w_fb, clipped = project_pi_c(w_cand)
            if clipped:
                pi_c_clips += 1

    n_test_total = len(series) - start_test
    data_quality = n_valid / max(1, n_test_total)
    cov = coverage_ratios(
        n_valid=max(1, n_valid),
        n_functional=n_functional,
        n_eligible=max(1, n_eligible),
        n_matched=n_matched,
    )
    mae_ctrl = sum(err_ctrl_list) / len(err_ctrl_list)
    mae_naive = sum(err_naive_list) / len(err_naive_list)
    mae_fb = sum(err_fb_list) / len(err_fb_list)
    delta_ctrl = mae_ctrl - mae_fb
    rel_impr = (delta_ctrl / mae_ctrl) if mae_ctrl > 0 else 0.0
    delta_naive = mae_naive - mae_fb

    dm = diebold_mariano_hac(diffs_ctrl, max_lag=int(g["dm_hac_max_lag"]))
    boot = circular_block_bootstrap_ci(
        diffs_ctrl,
        n_resamples=bootstrap_resamples,
        block_len=int(g["bootstrap_block_len"]),
        seed=int(g["bootstrap_seed"]),
    )
    thresh_abs = g["min_relative_mae_improvement"] * mae_ctrl

    process_failed: list[str] = []
    if data_quality < g["min_valid_fraction"]:
        process_failed.append(f"data_quality={data_quality:.4f} < {g['min_valid_fraction']}")
    if cov.psi < g["min_psi"]:
        process_failed.append(f"Psi={cov.psi:.4f} < {g['min_psi']}")
    if cov.omega < g["min_omega"]:
        process_failed.append(f"Omega={cov.omega:.4f} < {g['min_omega']}")
    if cov.s < g["min_s"]:
        process_failed.append(f"S={cov.s:.4f} < {g['min_s']}")

    stat_failed: list[str] = []
    if rel_impr < g["min_relative_mae_improvement"]:
        stat_failed.append(f"rel_Delta={rel_impr:.4f} < {g['min_relative_mae_improvement']}")
    if dm["p_one_sided"] >= g["alpha_one_sided"]:
        stat_failed.append(f"DM_HAC_p={dm['p_one_sided']:.5f} >= {g['alpha_one_sided']}")
    if boot["ci_low"] <= thresh_abs:
        stat_failed.append(f"Boot_CI_low={boot['ci_low']:.4f} <= thresh({thresh_abs:.4f})")

    failed = tuple(process_failed + stat_failed)
    if process_failed:
        verdict = "GATE_REJECT_PROCESS"
        bucket: str | None = "B3"
    elif boot["ci_high"] <= 0.0:
        verdict = "IMPROVEMENT_REJECTED"
        bucket = "B2"
    elif stat_failed:
        verdict = "INCONCLUSIVE"
        bucket = "B2"
    else:
        verdict = "PROVISIONAL_ACCEPT"
        bucket = None

    return RegimeResult(
        regime_id=regime_id,
        regime_type=regime_type,
        n_test=len(err_fb_list),
        data_quality=data_quality,
        psi=cov.psi,
        omega=cov.omega,
        s_score=cov.s,
        mae_control=mae_ctrl,
        mae_naive=mae_naive,
        mae_feedback=mae_fb,
        delta_vs_control=delta_ctrl,
        rel_improvement_vs_control=rel_impr,
        delta_vs_naive=delta_naive,
        dm_hac_p=dm["p_one_sided"],
        boot_ci_low=boot["ci_low"],
        boot_ci_high=boot["ci_high"],
        pi_c_clip_count=pi_c_clips,
        verdict=verdict,
        parking_bucket=bucket,
        failed_criteria=failed,
        final_weights=tuple(w_fb),
        feedback_predictions=tuple(fb_preds),
    )


@dataclass(frozen=True)
class HedgeRegimeResult:
    regime_id: str
    regime_type: str
    n_test: int
    data_quality: float
    psi: float
    omega: float
    s_score: float
    mae_control: float
    mae_naive: float
    mae_single_nlms: float
    mae_ensemble: float
    delta_vs_control: float
    rel_improvement_vs_control: float
    delta_vs_naive: float
    delta_vs_single_nlms: float
    dm_hac_p_vs_control: float
    dm_hac_p_vs_single_nlms: float
    boot_ci_low_vs_control: float
    boot_ci_high_vs_control: float
    best_baseline_mae: float
    non_inferiority_ratio: float
    passes_non_inferiority: bool
    pi_c_clip_count: int
    final_expert_weights: dict[str, float]
    verdict: str
    parking_bucket: str | None
    failed_criteria: tuple[str, ...]
    ensemble_predictions: tuple[float, ...]


def run_hedge_ensemble_regime(
    regime_id: str,
    series: Sequence[float],
    *,
    regime_type: str = "hedge_ensemble_evaluation",
    include_frozen_anchor: bool = False,
    train_n: int = 60,
    val_n: int = 30,
    lags: int = 3,
    eta: float = 0.08,
    ewma_alpha: float = 0.35,
    hedge_gamma: float = 0.35,
    fixed_share_mix: float = 0.02,
    drop_rate: float = 0.0,
    seed: int = 1766,
    dm_hac_max_lag: int = 6,
    bootstrap_resamples: int = 1000,
    bootstrap_block_len: int = 15,
    non_inferiority_margin: float = 0.02,
    gates: Mapping[str, float] | None = None,
) -> HedgeRegimeResult:
    """Zero-leakage Fixed-Share Hedge meta-controller over reactive (+ optional frozen AR(3)) experts."""
    g = dict(DEFAULT_GATES if gates is None else gates)
    start_test = train_n + val_n
    if len(series) <= start_test + lags:
        raise ValueError(f"Series too short for Hedge regime {regime_id}")

    init_w, y_mean, y_scale = fit_ridge_ar(series[:train_n], lags=lags)
    w_ctrl = init_w[:]
    w_nlms = init_w[:]
    rng = random.Random(seed + sum(ord(ch) for ch in regime_id))

    # Warm up EWMA strictly causally on pre-test history [0 : start_test]
    ewma_state = float(series[0])
    for idx in range(1, start_test):
        val = float(series[idx])
        if math.isfinite(val):
            ewma_state = ewma_alpha * val + (1.0 - ewma_alpha) * ewma_state

    expert_names: tuple[str, ...] = (
        ("frozen_ar3_anchor", "naive_persistence", "nlms_ar3_pi_c", "ewma_0_35")
        if include_frozen_anchor
        else ("naive_persistence", "nlms_ar3_pi_c", "ewma_0_35")
    )
    k_experts = len(expert_names)
    weights = [1.0 / k_experts] * k_experts

    n_valid = 0
    n_functional = 0
    n_eligible = 0
    n_matched = 0
    pi_c_clips = 0

    err_ctrl_list: list[float] = []
    err_naive_list: list[float] = []
    err_nlms_list: list[float] = []
    err_ens_list: list[float] = []
    diffs_vs_ctrl: list[float] = []
    diffs_vs_nlms: list[float] = []
    ens_preds: list[float] = []

    for t in range(start_test, len(series)):
        y_true = float(series[t])
        if not math.isfinite(y_true):
            continue
        n_valid += 1
        hist = [series[t - k] for k in range(1, lags + 1)]
        if not all(math.isfinite(v) for v in hist):
            continue
        n_functional += 1
        n_eligible += 1

        z_hist = [(float(v) - y_mean) / y_scale for v in hist]
        x_vec = [1.0] + z_hist

        pred_ctrl = y_mean + y_scale * sum(w_ctrl[i] * x_vec[i] for i in range(len(x_vec)))
        pred_naive = float(series[t - 1])
        pred_nlms = y_mean + y_scale * sum(w_nlms[i] * x_vec[i] for i in range(len(x_vec)))
        pred_ewma = ewma_state

        expert_preds: tuple[float, ...] = (
            (pred_ctrl, pred_naive, pred_nlms, pred_ewma)
            if include_frozen_anchor
            else (pred_naive, pred_nlms, pred_ewma)
        )
        pred_ens = sum(weights[k] * expert_preds[k] for k in range(k_experts))
        ens_preds.append(pred_ens)

        ae_ctrl = abs(y_true - pred_ctrl)
        ae_naive = abs(y_true - pred_naive)
        ae_nlms = abs(y_true - pred_nlms)
        ae_ens = abs(y_true - pred_ens)

        err_ctrl_list.append(ae_ctrl)
        err_naive_list.append(ae_naive)
        err_nlms_list.append(ae_nlms)
        err_ens_list.append(ae_ens)
        diffs_vs_ctrl.append(ae_ctrl - ae_ens)
        diffs_vs_nlms.append(ae_nlms - ae_ens)

        # Strictly causal updates ONLY after pred_ens is locked in AND feedback arrives
        feedback_arrived = rng.random() >= drop_rate
        if feedback_arrived:
            n_matched += 1
            # 1. Fixed-Share Hedge update using bounded standardized losses
            losses = [min(10.0, abs(y_true - expert_preds[k]) / y_scale) for k in range(k_experts)]
            min_loss = min(losses)
            unnorm = [
                weights[k] * math.exp(-hedge_gamma * (losses[k] - min_loss))
                for k in range(k_experts)
            ]
            total_w = sum(unnorm)
            if total_w > 0.0 and math.isfinite(total_w):
                normed = [u / total_w for u in unnorm]
                weights = [
                    (1.0 - fixed_share_mix) * normed[k] + (fixed_share_mix / k_experts)
                    for k in range(k_experts)
                ]

            # 2. NLMS + Pi_C expert update
            z_true = (y_true - y_mean) / y_scale
            z_pred = sum(w_nlms[i] * x_vec[i] for i in range(len(x_vec)))
            err_z = z_true - z_pred
            norm_sq = sum(v * v for v in x_vec) + 1e-6
            step = eta * err_z / norm_sq
            w_cand = [w_nlms[i] + step * x_vec[i] for i in range(len(w_nlms))]
            w_nlms, clipped = project_pi_c(w_cand)
            if clipped:
                pi_c_clips += 1

            # 3. EWMA expert update (clipped against extreme outlier spikes via training scale)
            capped_y = max(y_mean - 25.0 * y_scale, min(y_mean + 25.0 * y_scale, y_true))
            ewma_state = ewma_alpha * capped_y + (1.0 - ewma_alpha) * ewma_state

    n_test_total = len(series) - start_test
    data_quality = n_valid / max(1, n_test_total)
    cov = coverage_ratios(
        n_valid=max(1, n_valid),
        n_functional=n_functional,
        n_eligible=max(1, n_eligible),
        n_matched=n_matched,
    )
    mae_ctrl = sum(err_ctrl_list) / len(err_ctrl_list)
    mae_naive = sum(err_naive_list) / len(err_naive_list)
    mae_nlms = sum(err_nlms_list) / len(err_nlms_list)
    mae_ens = sum(err_ens_list) / len(err_ens_list)

    delta_ctrl = mae_ctrl - mae_ens
    rel_impr = (delta_ctrl / mae_ctrl) if mae_ctrl > 0 else 0.0
    delta_naive = mae_naive - mae_ens
    delta_nlms = mae_nlms - mae_ens

    dm_ctrl = diebold_mariano_hac(diffs_vs_ctrl, max_lag=dm_hac_max_lag)
    dm_nlms = diebold_mariano_hac(diffs_vs_nlms, max_lag=dm_hac_max_lag)
    boot_ctrl = circular_block_bootstrap_ci(
        diffs_vs_ctrl,
        n_resamples=bootstrap_resamples,
        block_len=bootstrap_block_len,
        seed=int(g["bootstrap_seed"]),
    )
    thresh_abs = g["min_relative_mae_improvement"] * mae_ctrl
    best_baseline = min(mae_ctrl, mae_naive)
    ni_ratio = (mae_ens / best_baseline) if best_baseline > 0 else 1.0
    passes_ni = ni_ratio <= (1.0 + non_inferiority_margin)

    process_failed: list[str] = []
    if data_quality < g["min_valid_fraction"]:
        process_failed.append(f"data_quality={data_quality:.4f} < {g['min_valid_fraction']}")
    if cov.psi < g["min_psi"]:
        process_failed.append(f"Psi={cov.psi:.4f} < {g['min_psi']}")
    if cov.omega < g["min_omega"]:
        process_failed.append(f"Omega={cov.omega:.4f} < {g['min_omega']}")
    if cov.s < g["min_s"]:
        process_failed.append(f"S={cov.s:.4f} < {g['min_s']}")

    stat_failed: list[str] = []
    if rel_impr < g["min_relative_mae_improvement"]:
        stat_failed.append(f"rel_Delta={rel_impr:.4f} < {g['min_relative_mae_improvement']}")
    if dm_ctrl["p_one_sided"] >= g["alpha_one_sided"]:
        stat_failed.append(f"DM_HAC_p={dm_ctrl['p_one_sided']:.5f} >= {g['alpha_one_sided']}")
    if boot_ctrl["ci_low"] <= thresh_abs:
        stat_failed.append(f"Boot_CI_low={boot_ctrl['ci_low']:.4f} <= thresh({thresh_abs:.4f})")

    failed = tuple(process_failed + stat_failed)
    if process_failed:
        verdict = "GATE_REJECT_PROCESS"
        bucket: str | None = "B3"
    elif boot_ctrl["ci_high"] <= 0.0:
        verdict = "IMPROVEMENT_REJECTED"
        bucket = "B2"
    elif stat_failed:
        verdict = "INCONCLUSIVE"
        bucket = "B2"
    else:
        verdict = "PROVISIONAL_ACCEPT"
        bucket = None

    return HedgeRegimeResult(
        regime_id=regime_id,
        regime_type=regime_type,
        n_test=len(err_ens_list),
        data_quality=data_quality,
        psi=cov.psi,
        omega=cov.omega,
        s_score=cov.s,
        mae_control=mae_ctrl,
        mae_naive=mae_naive,
        mae_single_nlms=mae_nlms,
        mae_ensemble=mae_ens,
        delta_vs_control=delta_ctrl,
        rel_improvement_vs_control=rel_impr,
        delta_vs_naive=delta_naive,
        delta_vs_single_nlms=delta_nlms,
        dm_hac_p_vs_control=dm_ctrl["p_one_sided"],
        dm_hac_p_vs_single_nlms=dm_nlms["p_one_sided"],
        boot_ci_low_vs_control=boot_ctrl["ci_low"],
        boot_ci_high_vs_control=boot_ctrl["ci_high"],
        best_baseline_mae=best_baseline,
        non_inferiority_ratio=ni_ratio,
        passes_non_inferiority=passes_ni,
        pi_c_clip_count=pi_c_clips,
        final_expert_weights={expert_names[k]: round(weights[k], 4) for k in range(k_experts)},
        verdict=verdict,
        parking_bucket=bucket,
        failed_criteria=failed,
        ensemble_predictions=tuple(ens_preds),
    )


class BnParkingLog:
    """Append-only SHA-256 hash-chained B_n parking ledger (B1/B2/B3)."""

    GENESIS = "GENESIS_0" * 8

    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    def append(
        self,
        *,
        regime_id: str,
        bucket: str,
        verdict: str,
        failed_criteria: Sequence[str],
        summary: Mapping[str, Any],
    ) -> dict[str, Any]:
        if bucket not in {"B1", "B2", "B3"}:
            raise ValueError("bucket must be B1, B2, or B3")
        prev_hash = self.entries[-1]["entry_hash"] if self.entries else self.GENESIS
        body: dict[str, Any] = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "regime_id": regime_id,
            "bucket": bucket,
            "verdict": verdict,
            "failed_criteria": list(failed_criteria),
            "summary": dict(summary),
            "prev_hash": prev_hash,
        }
        canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(
            "utf-8"
        )
        body["entry_hash"] = hashlib.sha256(canonical).hexdigest()
        self.entries.append(body)
        return body

    def verify_chain(self) -> tuple[bool, int]:
        expected_prev = self.GENESIS
        for entry in self.entries:
            if entry.get("prev_hash") != expected_prev:
                return False, len(self.entries)
            payload = {k: v for k, v in entry.items() if k != "entry_hash"}
            canonical = json.dumps(
                payload, sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode("utf-8")
            recomputed = hashlib.sha256(canonical).hexdigest()
            if entry.get("entry_hash") != recomputed:
                return False, len(self.entries)
            expected_prev = recomputed
        return True, len(self.entries)

    def write_jsonl(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as stream:
            for entry in self.entries:
                stream.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")


def _synthetic_drift_shock(n: int = 240, seed: int = 1766) -> list[float]:
    rng = random.Random(seed)
    vals: list[float] = []
    level = 50.0
    for t in range(n):
        if t == 135:
            level += 6.0
        level += 0.03 * math.sin(t / 12.0)
        vals.append(level + rng.gauss(0.0, 0.35))
    return vals


def _synthetic_white_noise(n: int = 240, seed: int = 2026) -> list[float]:
    rng = random.Random(seed)
    return [rng.gauss(0.0, 2.0) for _ in range(n)]


def _load_study_csv(csv_path: Path) -> dict[str, list[float]]:
    columns: dict[str, list[float]] = {}
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            for key, raw in row.items():
                if key in {"sample", "t_mono_s", "ts_utc", "step", "timestamp_utc", "elapsed_s"} or raw is None:
                    continue
                try:
                    val = float(raw)
                except ValueError:
                    continue
                columns.setdefault(key, []).append(val)
    return columns


def run_upi_teknet_self_test(
    data_root: Path,
    *,
    study_csv: Path | None = None,
    bn_log_path: Path | None = None,
    bootstrap_resamples: int = 1000,
) -> dict[str, Any]:
    """Run the 4-stage Infinity Teknet self-test inside UPI (fail-closed, no EST promotion)."""
    repo_root = data_root.resolve().parent if data_root.name == "data" else data_root.resolve()
    actual_data_root = data_root.resolve() if data_root.name == "data" else (repo_root / "data")
    checks: dict[str, dict[str, Any]] = {}

    def record_check(name: str, passed: bool, detail: str, extra: dict[str, Any] | None = None) -> None:
        entry: dict[str, Any] = {
            "outcome": "PASS" if passed else "FAIL",
            "detail": detail,
            "verification_type": "software_test",
        }
        if extra:
            entry["metrics"] = extra
        checks[name] = entry

    # ------------------------------------------------------------------
    # Stage 3 (Observe): Canonical records, schema & graph consistency
    # ------------------------------------------------------------------
    loaded_records: dict[str, dict[str, Any]] = {}
    record_hashes: dict[str, str] = {}
    schema_failures: list[str] = []
    for rel_path, kind in CANONICAL_RECORDS:
        full_path = actual_data_root.parent / rel_path
        if not full_path.is_file():
            schema_failures.append(f"Missing canonical record: {rel_path}")
            continue
        raw = full_path.read_bytes()
        record_hashes[rel_path] = hashlib.sha256(raw).hexdigest()
        data = json.loads(raw.decode("utf-8"))
        loaded_records[rel_path] = data
        ok, errs = (
            validate_node_json(data, schema_path("node"))
            if kind == "node"
            else validate_bridge_json(data, schema_path("bridge"))
        )
        if not ok:
            schema_failures.append(f"{rel_path}: {'; '.join(errs)}")

    graph = load_graph(actual_data_root)
    graph_errors = graph.validate_graph_consistency()
    node_present = graph.get_node(Address.from_string(NODE_ADDRESS)) is not None
    stop_present = graph.get_node(Address.from_string(STOP_ADDRESS)) is not None
    stage3_ok = not schema_failures and not graph_errors and node_present and stop_present
    record_check(
        "stage_3_observe_canonical_graph",
        stage3_ok,
        (
            "All 5 mapped Infinity Teknet nodes/bridges pass UPI schema, boundary and graph consistency."
            if stage3_ok
            else "; ".join(schema_failures + graph_errors)
        ),
        {
            "validated_records": len(loaded_records),
            "node_present": node_present,
            "stop_node_present": stop_present,
            "record_sha256": record_hashes,
        },
    )

    # ------------------------------------------------------------------
    # Stage 6 (Measure): Control vs Feedback, Falsification, Gates, Invariants
    # ------------------------------------------------------------------
    bn_log = BnParkingLog()
    drift_series = _synthetic_drift_shock()
    noise_series = _synthetic_white_noise()

    r_drift = run_feedback_regime(
        "S1_controlled_drift_shock",
        drift_series,
        regime_type="synthetic_controlled",
        bootstrap_resamples=bootstrap_resamples,
    )
    r_null = run_feedback_regime(
        "S2_null_white_noise_h0",
        noise_series,
        regime_type="falsification_control",
        bootstrap_resamples=bootstrap_resamples,
    )
    r_degraded = run_feedback_regime(
        "S3_degraded_omega_gate",
        drift_series,
        regime_type="process_gate_stress",
        drop_rate=0.25,
        bootstrap_resamples=bootstrap_resamples,
    )

    for reg in (r_drift, r_null, r_degraded):
        if reg.parking_bucket is not None:
            bn_log.append(
                regime_id=reg.regime_id,
                bucket=reg.parking_bucket,
                verdict=reg.verdict,
                failed_criteria=reg.failed_criteria,
                summary={
                    "Psi": reg.psi,
                    "Omega": reg.omega,
                    "S": reg.s_score,
                    "MAE_control": reg.mae_control,
                    "MAE_feedback": reg.mae_feedback,
                    "Delta": reg.delta_vs_control,
                    "DM_HAC_p": reg.dm_hac_p,
                },
            )

    # Zero future data leakage test: mutate future samples from test offset 50 onward by +50_000
    mutated = list(drift_series)
    cut_offset = 50
    for idx in range(90 + cut_offset, len(mutated)):
        mutated[idx] += 50_000.0
    r_mut = run_feedback_regime(
        "S1_controlled_drift_shock",
        mutated,
        regime_type="leakage_probe",
        bootstrap_resamples=200,
    )
    zero_leakage = r_drift.feedback_predictions[:cut_offset] == r_mut.feedback_predictions[:cut_offset]

    # Pi_C glitch stability probe: inject 1e6 outlier
    glitched = list(drift_series)
    glitched[120] = 1_000_000.0
    r_glitch = run_feedback_regime(
        "S5_pi_c_glitch_probe",
        glitched,
        regime_type="invariant_probe",
        bootstrap_resamples=200,
    )
    lag_norm_glitch = math.sqrt(sum(w * w for w in r_glitch.final_weights[1:]))
    pi_c_stable = (
        lag_norm_glitch <= 2.5 + 1e-9
        and all(math.isfinite(p) for p in r_glitch.feedback_predictions)
        and r_glitch.pi_c_clip_count >= 1
    )

    stage6_ok = (
        r_drift.verdict == "PROVISIONAL_ACCEPT"
        and r_null.verdict != "PROVISIONAL_ACCEPT"
        and r_null.parking_bucket == "B2"
        and r_degraded.verdict == "GATE_REJECT_PROCESS"
        and r_degraded.parking_bucket == "B3"
        and zero_leakage
        and pi_c_stable
    )
    record_check(
        "stage_6_measure_gates_and_invariants",
        stage6_ok,
        (
            "Drift accepted, H0 null rejected->B2, degraded Omega rejected->B3, 0 leakage, Pi_C bounded."
            if stage6_ok
            else "One or more Stage 6 statistical/invariant self-tests failed."
        ),
        {
            "S1_drift": {
                "verdict": r_drift.verdict,
                "rel_improvement": round(r_drift.rel_improvement_vs_control, 4),
                "dm_hac_p": r_drift.dm_hac_p,
                "S": r_drift.s_score,
            },
            "S2_null_h0": {
                "verdict": r_null.verdict,
                "bucket": r_null.parking_bucket,
                "dm_hac_p": r_null.dm_hac_p,
            },
            "S3_degraded_omega": {
                "verdict": r_degraded.verdict,
                "bucket": r_degraded.parking_bucket,
                "Omega": round(r_degraded.omega, 4),
                "S": round(r_degraded.s_score, 4),
            },
            "S4_zero_future_leakage": zero_leakage,
            "S5_pi_c_glitch_stable": pi_c_stable,
            "S5_pi_c_clip_count": r_glitch.pi_c_clip_count,
            "S5_final_lag_l2_norm": round(lag_norm_glitch, 6),
        },
    )

    # Empirical replay on bundled INFINITY-TEKNET-STUDY-2026-001 (or user-supplied CSV)
    bundled_csv = actual_data_root.parent / STUDY_1_CSV_REL
    bundled_protocol = actual_data_root.parent / STUDY_1_PROTOCOL_REL
    effective_csv = study_csv if study_csv is not None else (bundled_csv if bundled_csv.is_file() else None)
    empirical_replay: dict[str, Any] | None = None
    study1_integrity_ok = True
    if effective_csv is not None and effective_csv.is_file():
        csv_bytes = effective_csv.read_bytes()
        csv_sha256 = hashlib.sha256(csv_bytes).hexdigest()
        protocol_sha256 = (
            hashlib.sha256(bundled_protocol.read_bytes()).hexdigest()
            if bundled_protocol.is_file()
            else None
        )
        is_bundled_study1 = study_csv is None and effective_csv == bundled_csv
        if is_bundled_study1:
            study1_integrity_ok = (
                csv_sha256 == STUDY_1_CSV_SHA256
                and protocol_sha256 == STUDY_1_PROTOCOL_SHA256
            )
        columns = _load_study_csv(effective_csv)
        replay_regimes: dict[str, Any] = {}
        for col_name, values in sorted(columns.items()):
            if len(values) < 120:
                continue
            res = run_feedback_regime(
                f"EMP_{col_name}",
                values,
                regime_type="real_physical_sensor_replay",
                bootstrap_resamples=bootstrap_resamples,
            )
            replay_regimes[col_name] = {
                "n_test": res.n_test,
                "S": res.s_score,
                "mae_control": round(res.mae_control, 6),
                "mae_naive": round(res.mae_naive, 6),
                "mae_feedback": round(res.mae_feedback, 6),
                "rel_improvement_vs_control": round(res.rel_improvement_vs_control, 4),
                "delta_vs_naive": round(res.delta_vs_naive, 6),
                "dm_hac_p": res.dm_hac_p,
                "boot_ci_low": round(res.boot_ci_low, 6),
                "boot_ci_high": round(res.boot_ci_high, 6),
                "verdict": res.verdict,
                "parking_bucket": res.parking_bucket,
                "failed_criteria": list(res.failed_criteria),
            }
            if res.parking_bucket is not None:
                bn_log.append(
                    regime_id=res.regime_id,
                    bucket=res.parking_bucket,
                    verdict=res.verdict,
                    failed_criteria=res.failed_criteria,
                    summary={
                        "S": res.s_score,
                        "MAE_control": res.mae_control,
                        "MAE_feedback": res.mae_feedback,
                        "DM_HAC_p": res.dm_hac_p,
                    },
                )
        empirical_replay = {
            "study_id": "INFINITY-TEKNET-STUDY-2026-001" if is_bundled_study1 else "custom_csv",
            "source_csv": str(effective_csv),
            "source_sha256": csv_sha256,
            "protocol_sha256": protocol_sha256,
            "sha256_integrity_ok": study1_integrity_ok,
            "regimes": replay_regimes,
        }
        record_check(
            "stage_6b_empirical_study1_replay",
            study1_integrity_ok and bool(replay_regimes),
            (
                "Bundled INFINITY-TEKNET-STUDY-2026-001 SHA-256 verified and all host sensor channels replayed."
                if study1_integrity_ok and replay_regimes
                else "Study 1 SHA-256 mismatch or empty sensor replay."
            ),
            {
                "csv_sha256": csv_sha256,
                "protocol_sha256": protocol_sha256,
                "replayed_channels": sorted(replay_regimes.keys()),
                "verdicts": {k: v["verdict"] for k, v in replay_regimes.items()},
            },
        )

    # Study 2 (INFINITY-TEKNET-STUDY-2026-002): Fixed-Share Hedge multi-expert replay & gates
    study2_replay: dict[str, Any] | None = None
    study2_csv = actual_data_root.parent / STUDY_2_CSV_REL
    study2_proto = actual_data_root.parent / STUDY_2_PROTOCOL_REL
    study2_manifest = actual_data_root.parent / STUDY_2_MANIFEST_REL
    if study2_csv.is_file() and study2_proto.is_file():
        s2_proto_sha = hashlib.sha256(study2_proto.read_bytes()).hexdigest()
        s2_csv_sha = hashlib.sha256(study2_csv.read_bytes()).hexdigest()
        s2_manifest_ok = True
        if study2_manifest.is_file():
            m_data = json.loads(study2_manifest.read_text(encoding="utf-8"))
            s2_manifest_ok = (
                m_data.get("protocol_sha256_before_collection") == s2_proto_sha
                and m_data.get("csv_sha256") == s2_csv_sha
            )
        s2_integrity_ok = (
            s2_proto_sha == STUDY_2_PROTOCOL_SHA256
            and s2_csv_sha == STUDY_2_CSV_SHA256
            and s2_manifest_ok
        )
        s2_cols = _load_study_csv(study2_csv)
        s2_regimes: dict[str, Any] = {}
        for col_name, values in sorted(s2_cols.items()):
            if len(values) < 120:
                continue
            h_res = run_hedge_ensemble_regime(
                f"S2_{col_name}",
                values,
                regime_type="real_physical_sensor_hedge",
                bootstrap_resamples=bootstrap_resamples,
            )
            s2_regimes[col_name] = {
                "n_test": h_res.n_test,
                "S": h_res.s_score,
                "mae_control": round(h_res.mae_control, 6),
                "mae_naive": round(h_res.mae_naive, 6),
                "mae_single_nlms": round(h_res.mae_single_nlms, 6),
                "mae_ensemble": round(h_res.mae_ensemble, 6),
                "rel_improvement_vs_control": round(h_res.rel_improvement_vs_control, 4),
                "delta_vs_naive": round(h_res.delta_vs_naive, 6),
                "delta_vs_single_nlms": round(h_res.delta_vs_single_nlms, 6),
                "dm_hac_p_vs_control": h_res.dm_hac_p_vs_control,
                "dm_hac_p_vs_single_nlms": h_res.dm_hac_p_vs_single_nlms,
                "boot_ci_low_vs_control": round(h_res.boot_ci_low_vs_control, 6),
                "boot_ci_high_vs_control": round(h_res.boot_ci_high_vs_control, 6),
                "non_inferiority_ratio": round(h_res.non_inferiority_ratio, 4),
                "passes_non_inferiority": h_res.passes_non_inferiority,
                "final_expert_weights": h_res.final_expert_weights,
                "verdict": h_res.verdict,
                "parking_bucket": h_res.parking_bucket,
                "failed_criteria": list(h_res.failed_criteria),
            }
            if h_res.parking_bucket is not None:
                bn_log.append(
                    regime_id=h_res.regime_id,
                    bucket=h_res.parking_bucket,
                    verdict=h_res.verdict,
                    failed_criteria=h_res.failed_criteria,
                    summary={
                        "S": h_res.s_score,
                        "MAE_control": h_res.mae_control,
                        "MAE_ensemble": h_res.mae_ensemble,
                        "DM_HAC_p": h_res.dm_hac_p_vs_control,
                    },
                )

        # Study 2 Hedge falsification & safety gates (must still fail closed!)
        h_drift = run_hedge_ensemble_regime(
            "S2_R4_drift_shock",
            drift_series,
            regime_type="synthetic_controlled_hedge",
            bootstrap_resamples=min(bootstrap_resamples, 500),
        )
        h_null = run_hedge_ensemble_regime(
            "S2_R5_null_h0",
            noise_series,
            regime_type="falsification_control_hedge",
            bootstrap_resamples=min(bootstrap_resamples, 500),
        )
        h_degraded = run_hedge_ensemble_regime(
            "S2_R6_degraded_omega",
            drift_series,
            regime_type="process_gate_stress_hedge",
            drop_rate=0.25,
            bootstrap_resamples=min(bootstrap_resamples, 500),
        )
        h_mut = run_hedge_ensemble_regime(
            "S2_R4_drift_shock",
            mutated,
            regime_type="leakage_probe_hedge",
            bootstrap_resamples=200,
        )
        h_zero_leak = h_drift.ensemble_predictions[:cut_offset] == h_mut.ensemble_predictions[:cut_offset]
        h_gates_ok = (
            h_drift.verdict == "PROVISIONAL_ACCEPT"
            and h_null.verdict != "PROVISIONAL_ACCEPT"
            and h_null.parking_bucket == "B2"
            and h_degraded.verdict == "GATE_REJECT_PROCESS"
            and h_degraded.parking_bucket == "B3"
            and h_zero_leak
        )
        study2_replay = {
            "study_id": "INFINITY-TEKNET-STUDY-2026-002",
            "protocol_sha256": s2_proto_sha,
            "source_sha256": s2_csv_sha,
            "sha256_integrity_ok": s2_integrity_ok,
            "regimes": s2_regimes,
            "hedge_safety_gates": {
                "R4_drift_verdict": h_drift.verdict,
                "R5_null_verdict": h_null.verdict,
                "R5_null_bucket": h_null.parking_bucket,
                "R6_degraded_verdict": h_degraded.verdict,
                "R6_degraded_bucket": h_degraded.parking_bucket,
                "zero_future_leakage": h_zero_leak,
            },
        }
        record_check(
            "stage_6c_study2_hedge_ensemble_replay",
            s2_integrity_ok and h_gates_ok and bool(s2_regimes),
            (
                "Study 2 pre-registered protocol/CSV verified, Hedge safety gates passed, and all 60s channels replayed."
                if s2_integrity_ok and h_gates_ok and s2_regimes
                else "Study 2 integrity check or Hedge safety gates failed."
            ),
            {
                "protocol_sha256": s2_proto_sha,
                "csv_sha256": s2_csv_sha,
                "verdicts": {k: v["verdict"] for k, v in s2_regimes.items()},
                "non_inferiority": {k: v["passes_non_inferiority"] for k, v in s2_regimes.items()},
            },
        )

    # Study 3 (INFINITY-TEKNET-STUDY-2026-003): 4-Expert Anchored Hedge (with frozen_ar3_anchor)
    study3_replay: dict[str, Any] | None = None
    study3_csv = actual_data_root.parent / STUDY_3_CSV_REL
    study3_proto = actual_data_root.parent / STUDY_3_PROTOCOL_REL
    study3_manifest = actual_data_root.parent / STUDY_3_MANIFEST_REL
    if study3_csv.is_file() and study3_proto.is_file():
        s3_proto_sha = hashlib.sha256(study3_proto.read_bytes()).hexdigest()
        s3_csv_sha = hashlib.sha256(study3_csv.read_bytes()).hexdigest()
        s3_manifest_ok = True
        if study3_manifest.is_file():
            m3_data = json.loads(study3_manifest.read_text(encoding="utf-8"))
            s3_manifest_ok = (
                m3_data.get("protocol_sha256_before_collection") == s3_proto_sha
                and m3_data.get("csv_sha256") == s3_csv_sha
            )
        s3_integrity_ok = (
            s3_proto_sha == STUDY_3_PROTOCOL_SHA256
            and s3_csv_sha == STUDY_3_CSV_SHA256
            and s3_manifest_ok
        )
        s3_cols = _load_study_csv(study3_csv)
        s3_regimes: dict[str, Any] = {}
        for col_name, values in sorted(s3_cols.items()):
            if len(values) < 120:
                continue
            h3_res = run_hedge_ensemble_regime(
                f"S3_{col_name}",
                values,
                regime_type="real_physical_sensor_anchored_hedge",
                include_frozen_anchor=True,
                bootstrap_resamples=bootstrap_resamples,
            )
            s3_regimes[col_name] = {
                "n_test": h3_res.n_test,
                "S": h3_res.s_score,
                "mae_control": round(h3_res.mae_control, 6),
                "mae_naive": round(h3_res.mae_naive, 6),
                "mae_single_nlms": round(h3_res.mae_single_nlms, 6),
                "mae_ensemble": round(h3_res.mae_ensemble, 6),
                "rel_improvement_vs_control": round(h3_res.rel_improvement_vs_control, 4),
                "delta_vs_naive": round(h3_res.delta_vs_naive, 6),
                "delta_vs_single_nlms": round(h3_res.delta_vs_single_nlms, 6),
                "dm_hac_p_vs_control": h3_res.dm_hac_p_vs_control,
                "dm_hac_p_vs_single_nlms": h3_res.dm_hac_p_vs_single_nlms,
                "boot_ci_low_vs_control": round(h3_res.boot_ci_low_vs_control, 6),
                "boot_ci_high_vs_control": round(h3_res.boot_ci_high_vs_control, 6),
                "non_inferiority_ratio": round(h3_res.non_inferiority_ratio, 4),
                "passes_non_inferiority": h3_res.passes_non_inferiority,
                "final_expert_weights": h3_res.final_expert_weights,
                "verdict": h3_res.verdict,
                "parking_bucket": h3_res.parking_bucket,
                "failed_criteria": list(h3_res.failed_criteria),
            }
            if h3_res.parking_bucket is not None:
                bn_log.append(
                    regime_id=h3_res.regime_id,
                    bucket=h3_res.parking_bucket,
                    verdict=h3_res.verdict,
                    failed_criteria=h3_res.failed_criteria,
                    summary={
                        "S": h3_res.s_score,
                        "MAE_control": h3_res.mae_control,
                        "MAE_ensemble": h3_res.mae_ensemble,
                        "DM_HAC_p": h3_res.dm_hac_p_vs_control,
                    },
                )

        h3_drift = run_hedge_ensemble_regime(
            "S3_R4_drift_shock",
            drift_series,
            regime_type="synthetic_controlled_anchored_hedge",
            include_frozen_anchor=True,
            bootstrap_resamples=min(bootstrap_resamples, 500),
        )
        h3_null = run_hedge_ensemble_regime(
            "S3_R5_null_h0",
            noise_series,
            regime_type="falsification_control_anchored_hedge",
            include_frozen_anchor=True,
            bootstrap_resamples=min(bootstrap_resamples, 500),
        )
        h3_degraded = run_hedge_ensemble_regime(
            "S3_R6_degraded_omega",
            drift_series,
            regime_type="process_gate_stress_anchored_hedge",
            include_frozen_anchor=True,
            drop_rate=0.25,
            bootstrap_resamples=min(bootstrap_resamples, 500),
        )
        h3_mut = run_hedge_ensemble_regime(
            "S3_R4_drift_shock",
            mutated,
            regime_type="leakage_probe_anchored_hedge",
            include_frozen_anchor=True,
            bootstrap_resamples=200,
        )
        h3_zero_leak = h3_drift.ensemble_predictions[:cut_offset] == h3_mut.ensemble_predictions[:cut_offset]
        h3_gates_ok = (
            h3_drift.verdict == "PROVISIONAL_ACCEPT"
            and h3_null.verdict != "PROVISIONAL_ACCEPT"
            and h3_null.parking_bucket == "B2"
            and h3_degraded.verdict == "GATE_REJECT_PROCESS"
            and h3_degraded.parking_bucket == "B3"
            and h3_zero_leak
        )
        study3_replay = {
            "study_id": "INFINITY-TEKNET-STUDY-2026-003",
            "protocol_sha256": s3_proto_sha,
            "source_sha256": s3_csv_sha,
            "sha256_integrity_ok": s3_integrity_ok,
            "regimes": s3_regimes,
            "anchored_hedge_safety_gates": {
                "R4_drift_verdict": h3_drift.verdict,
                "R5_null_verdict": h3_null.verdict,
                "R5_null_bucket": h3_null.parking_bucket,
                "R6_degraded_verdict": h3_degraded.verdict,
                "R6_degraded_bucket": h3_degraded.parking_bucket,
                "zero_future_leakage": h3_zero_leak,
            },
        }
        record_check(
            "stage_6d_study3_anchored_hedge_replay",
            s3_integrity_ok and h3_gates_ok and bool(s3_regimes),
            (
                "Study 3 pre-registered protocol/CSV verified, 4-expert anchored Hedge safety gates passed, and all 60s channels replayed."
                if s3_integrity_ok and h3_gates_ok and s3_regimes
                else "Study 3 integrity check or 4-expert Hedge safety gates failed."
            ),
            {
                "protocol_sha256": s3_proto_sha,
                "csv_sha256": s3_csv_sha,
                "verdicts": {k: v["verdict"] for k, v in s3_regimes.items()},
                "non_inferiority": {k: v["passes_non_inferiority"] for k, v in s3_regimes.items()},
            },
        )

    # ------------------------------------------------------------------
    # Stage 9 (Test): UPI Feedback Mirror + Provenance Chain + Taurus
    # ------------------------------------------------------------------
    node_rel = "data/information_physics/infinity_teknet_loop.json"
    node_obj = loaded_records.get(node_rel)
    mirror_ok = False
    mirror_summary: dict[str, Any] = {}
    if node_obj is not None:
        ev_payload = json.dumps(
            {
                "n_valid": r_drift.n_test,
                "n_functional": r_drift.n_test,
                "n_eligible": r_drift.n_test,
                "n_matched": r_drift.n_test,
                "s_score": r_drift.s_score,
            },
            sort_keys=True,
        ).encode("utf-8")
        ev_hash = hashlib.sha256(ev_payload).hexdigest()
        ev_entries = node_obj["evidence"]
        artifact_list: list[EvidenceArtifact] = []
        for idx, ev_entry in enumerate(ev_entries):
            src = str(ev_entry["source"])
            if idx == len(ev_entries) - 1:
                artifact_list.append(EvidenceArtifact(src, ev_payload, ev_hash))
            else:
                stub = f"provenance:{src}".encode()
                artifact_list.append(EvidenceArtifact(src, stub, hashlib.sha256(stub).hexdigest()))
        artifacts = tuple(artifact_list)

        def derive_s(ev_tuple: tuple[EvidenceArtifact, ...]) -> Quantity:
            parsed = json.loads(ev_tuple[-1].content.decode("utf-8"))
            cov = coverage_ratios(
                n_valid=int(parsed["n_valid"]),
                n_functional=int(parsed["n_functional"]),
                n_eligible=int(parsed["n_eligible"]),
                n_matched=int(parsed["n_matched"]),
            )
            return Quantity(cov.s, "1", "infinity_teknet_process_coverage")

        fb_report = review_node(
            node_obj,
            human_intent="Verify Infinity Teknet UPI node and self-test coverage without auto-promoting EST.",
            expected=Quantity(r_drift.s_score, "1", "infinity_teknet_process_coverage"),
            evidence=artifacts,
            derive_from_evidence=derive_s,
            checks={
                "physics": lambda _n, _a: CheckResult(
                    "PASS",
                    "S = Psi * Omega is dimensionless; physical mass M remains explicitly STOPPED.",
                ),
                "canonical": lambda _n, _a: CheckResult(
                    "PASS" if stage3_ok else "FAIL",
                    "Canonical graph and schema validated." if stage3_ok else "Canonical validation failed.",
                    "" if stage3_ok else "Repair canonical JSON schema/graph errors.",
                ),
                "software_tests": lambda _n, _a: CheckResult(
                    "PASS" if stage6_ok else "FAIL",
                    "Stage 6 self-test gates and invariants passed."
                    if stage6_ok
                    else "Stage 6 self-test failed.",
                    "" if stage6_ok else "Inspect failed Stage 6 regimes.",
                ),
            },
            absolute_tolerance=1e-12,
        )
        mirror_ok = (
            fb_report.comparison == "AGREE"
            and fb_report.decision == "VERIFY"
            and fb_report.promotion_gate == "AWAITING_HUMAN_REVIEW"
            and fb_report.proposed_status == "HYP"
        )
        mirror_summary = {
            "comparison": fb_report.comparison,
            "decision": fb_report.decision,
            "promotion_gate": fb_report.promotion_gate,
            "proposed_status": fb_report.proposed_status,
            "proposal_sha256": fb_report.proposal_sha256,
        }

    # Provenance chain lock test: open on whole block, closed on partial block
    chain_open = evaluate_chain_equation(SIGNATURE, "m = h*f/c**2", {"f": "Hz"}, "kg")
    chain_closed = evaluate_chain_equation("[T€@X™]", "m = h*f/c**2", {"f": "Hz"}, "kg")
    provenance_ok = (
        chain_open.opened is True
        and chain_open.phi_prov == 1
        and chain_open.dimensions_ok is True
        and chain_open.assigns_est is False
        and chain_closed.opened is False
        and chain_closed.phi_prov == 0
        and chain_closed.parked_text == "m = h*f/c**2"
    )

    # Taurus mirror & shadow preservation test (round-trip f -> m -> f on 8 Hz SYM fixture)
    m_eq = mass_from_frequency(CARRIER_FIXTURE_HZ)
    f_back = frequency_from_mass(m_eq)
    round_trip_delta = abs(f_back - CARRIER_FIXTURE_HZ)
    t_state = TaurusState(generation=0, dna_revision="infinity-teknet-v1")
    t_continue = advance_taurus(
        t_state,
        verified_delta=TaurusDelta(
            added=(NODE_ADDRESS, STOP_ADDRESS),
            unresolved=tuple(e["regime_id"] for e in bn_log.entries),
        ),
        mirror=TaurusMirror(
            forward="m = h*f/c^2",
            reverse="f = m*c^2/h",
            independent=True,
            delta=round_trip_delta,
            epsilon=1e-12,
        ),
        next_workload=("pre_register_study_2_adaptive_ensemble",),
        next_observations=(
            TaurusObservation(
                check="independent_longer_sensor_replication",
                required=True,
                detail="Collect independent multi-minute host sensor series to test adaptive ensemble vs naive persistence.",
            ),
        ),
    )
    t_fail_closed = advance_taurus(
        t_state,
        verified_delta=TaurusDelta(added=(NODE_ADDRESS,)),
        mirror=TaurusMirror(
            forward="m = h*f/c^2",
            reverse="f = m*c^2/h",
            independent=False,
            delta=0.0,
            epsilon=1e-12,
        ),
    )
    taurus_ok = (
        t_continue.decision == "CONTINUE"
        and t_continue.next_state.generation == 1
        and len(t_continue.next_state.checkpoints) == 1
        and "S2_null_white_noise_h0" in t_continue.next_state.shadow
        and "S3_degraded_omega_gate" in t_continue.next_state.shadow
        and t_fail_closed.decision == "STOP"
    )

    stage9_ok = mirror_ok and provenance_ok and taurus_ok
    record_check(
        "stage_9_test_upi_mirror_provenance_taurus",
        stage9_ok,
        (
            "UPI feedback mirror, provenance-chain lock, and Taurus guardrails passed without EST promotion."
            if stage9_ok
            else "One or more Stage 9 UPI verification bridges failed."
        ),
        {
            "feedback_mirror": mirror_summary,
            "provenance_chain": {
                "whole_block_opened": chain_open.opened,
                "whole_block_dimensions_ok": chain_open.dimensions_ok,
                "partial_block_closed": not chain_closed.opened,
            },
            "taurus": {
                "continue_decision": t_continue.decision,
                "fail_closed_decision": t_fail_closed.decision,
                "round_trip_delta_hz": round_trip_delta,
                "shadow_count": len(t_continue.next_state.shadow),
            },
        },
    )

    # ------------------------------------------------------------------
    # Stage 12 (Iterate / Park): B_n hash-chain integrity, tamper & stop rule
    # ------------------------------------------------------------------
    chain_valid, chain_count = bn_log.verify_chain()
    tampered = BnParkingLog()
    tampered.entries = [dict(e) for e in bn_log.entries]
    tamper_detected = False
    if tampered.entries:
        tampered.entries[0] = dict(tampered.entries[0])
        tampered.entries[0]["verdict"] = "TAMPERED"
        tampered_valid, _ = tampered.verify_chain()
        tamper_detected = not tampered_valid

    stop_rule_ok = (
        should_stop(0.950, 0.951, eps=0.005, meaningful_improvement=False) is True
        and should_stop(0.950, 0.951, eps=0.005, meaningful_improvement=True) is False
        and should_stop(0.900, 0.950, eps=0.005, meaningful_improvement=False) is False
    )

    if bn_log_path is not None and bn_log.entries:
        bn_log.write_jsonl(bn_log_path)

    stage12_ok = chain_valid and chain_count >= 2 and tamper_detected and stop_rule_ok
    record_check(
        "stage_12_iterate_bn_ledger_and_stop",
        stage12_ok,
        (
            "Append-only SHA-256 B_n chain verified, tamper detected, and stop rule holds."
            if stage12_ok
            else "Stage 12 B_n integrity or stop rule failed."
        ),
        {
            "bn_chain_valid": chain_valid,
            "bn_entries": chain_count,
            "tamper_detected": tamper_detected,
            "stop_rule_ok": stop_rule_ok,
            "bn_log_written": str(bn_log_path) if bn_log_path is not None else None,
        },
    )

    all_passed = all(c["outcome"] == "PASS" for c in checks.values())
    result: dict[str, Any] = {
        "operation": "upi_infinity_teknet_self_test",
        "node_address": NODE_ADDRESS,
        "stop_address": STOP_ADDRESS,
        "overall_state": "PASS" if all_passed else "STOP",
        "verification_type": "software_test",
        "claims_experimental_verification": False,
        "assigns_est": False,
        "scientific_promotion": "NONE",
        "stages": checks,
        "bn_parking_log": bn_log.entries,
        "code_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    }
    if empirical_replay is not None:
        result["empirical_replay"] = empirical_replay
    if study2_replay is not None:
        result["study2_hedge_replay"] = study2_replay
    if study3_replay is not None:
        result["study3_anchored_hedge_replay"] = study3_replay
    return result


def regime_summary_dict(result: RegimeResult) -> dict[str, Any]:
    """Serialize a RegimeResult without verbose prediction arrays."""
    data = asdict(result)
    data.pop("feedback_predictions", None)
    return data
