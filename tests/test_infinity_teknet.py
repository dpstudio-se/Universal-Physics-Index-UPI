"""verification_type: software_test — Infinity Teknet UPI mapping and self-test suite."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from jsonschema import Draft7Validator

from upi.cli import main
from upi.index import load_graph
from upi.infinity_teknet import (
    CANONICAL_RECORDS,
    NODE_ADDRESS,
    STOP_ADDRESS,
    STUDY_1_CSV_SHA256,
    STUDY_1_PROTOCOL_SHA256,
    STUDY_2_CSV_SHA256,
    STUDY_2_PROTOCOL_SHA256,
    STUDY_3_CSV_SHA256,
    STUDY_3_PROTOCOL_SHA256,
    BnParkingLog,
    _load_study_csv,
    coverage_ratios,
    diebold_mariano_hac,
    project_pi_c,
    run_hedge_ensemble_regime,
    run_upi_teknet_self_test,
    should_stop,
)
from upi.models import Address

ROOT = Path(__file__).resolve().parents[1]


def _load(rel_path: str) -> dict[str, object]:
    return json.loads((ROOT / rel_path).read_text(encoding="utf-8"))


def test_canonical_infinity_teknet_records_validate_against_public_schemas() -> None:
    node_schema = _load("schemas/node.schema.json")
    bridge_schema = _load("schemas/bridge.schema.json")
    for rel_path, kind in CANONICAL_RECORDS:
        schema = node_schema if kind == "node" else bridge_schema
        record = _load(rel_path)
        errors = list(Draft7Validator(schema).iter_errors(record))
        assert errors == [], f"{rel_path}: {errors}"


def test_infinity_teknet_epistemic_boundaries_and_graph_consistency() -> None:
    loop_node = _load("data/information_physics/infinity_teknet_loop.json")
    stop_node = _load("data/open-problems/infinity_teknet_physical_mass_stop.json")
    mass_bridge = _load("data/bridges/infinity_teknet_from_frequency_mass.json")
    stop_bridge = _load("data/bridges/infinity_teknet_stops_at_physical_mass.json")
    dual_bridge = _load("data/bridges/infinity_teknet_from_dual_observer.json")

    assert loop_node["status"] == "HYP"
    assert loop_node["claims_experimental_verification"] is False
    assert loop_node["verification_type"] == "software_test"
    assert stop_node["status"] == "STOP"
    assert stop_node["claims_experimental_verification"] is False
    assert mass_bridge["status"] == "HYP"
    assert mass_bridge["relation"] == "CANDIDATE_BRIDGE"
    assert stop_bridge["status"] == "STOP"
    assert stop_bridge["relation"] == "STOPS_AT"
    assert dual_bridge["relation"] == "FORM_SIMILAR"

    graph = load_graph(ROOT / "data")
    assert graph.validate_graph_consistency() == []
    assert graph.get_node(Address.from_string(NODE_ADDRESS)) is not None
    assert graph.get_node(Address.from_string(STOP_ADDRESS)) is not None


def test_coverage_ratios_and_stopping_rule() -> None:
    cov = coverage_ratios(n_valid=100, n_functional=80, n_eligible=100, n_matched=75)
    assert cov.psi == pytest.approx(0.80)
    assert cov.omega == pytest.approx(0.75)
    assert cov.s == pytest.approx(0.60)

    with pytest.raises(ValueError):
        coverage_ratios(n_valid=0, n_functional=0, n_eligible=10, n_matched=5)
    with pytest.raises(ValueError):
        coverage_ratios(n_valid=10, n_functional=11, n_eligible=10, n_matched=5)

    assert should_stop(0.95, 0.952, eps=0.005, meaningful_improvement=False) is True
    assert should_stop(0.95, 0.952, eps=0.005, meaningful_improvement=True) is False
    assert should_stop(0.80, 0.90, eps=0.005, meaningful_improvement=False) is False


def test_pi_c_projection_and_hac_autocorrelation() -> None:
    clipped, did_clip = project_pi_c([150.0, 4.0, 3.0], l2_bound=2.5, bias_bound=100.0)
    assert did_clip is True
    assert clipped[0] == pytest.approx(100.0)
    assert (clipped[1] ** 2 + clipped[2] ** 2) ** 0.5 == pytest.approx(2.5)

    # Strongly autocorrelated series: HAC SE must exceed naive lag-0 SE
    diffs = [0.25 + (0.15 if (i // 5) % 2 == 0 else -0.15) for i in range(100)]
    dm_hac = diebold_mariano_hac(diffs, max_lag=4)
    dm_iid = diebold_mariano_hac(diffs, max_lag=0)
    assert dm_hac["se_hac"] > dm_iid["se_hac"]
    assert dm_hac["p_one_sided"] >= dm_iid["p_one_sided"]


def test_bn_parking_log_detects_tampering(tmp_path: Path) -> None:
    log = BnParkingLog()
    log.append(
        regime_id="R_NULL",
        bucket="B2",
        verdict="INCONCLUSIVE",
        failed_criteria=["DM_HAC_p>=0.05"],
        summary={"S": 1.0},
    )
    log.append(
        regime_id="R_OMEGA",
        bucket="B3",
        verdict="GATE_REJECT_PROCESS",
        failed_criteria=["Omega<0.90"],
        summary={"S": 0.70},
    )
    ok, count = log.verify_chain()
    assert ok is True
    assert count == 2

    out_path = tmp_path / "bn.jsonl"
    log.write_jsonl(out_path)
    lines = out_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 2

    log.entries[0]["verdict"] = "FORGED"
    ok_after, _ = log.verify_chain()
    assert ok_after is False


def test_full_upi_teknet_self_test_passes_all_four_stages() -> None:
    report = run_upi_teknet_self_test(ROOT / "data", bootstrap_resamples=400)
    assert report["overall_state"] == "PASS"
    assert report["verification_type"] == "software_test"
    assert report["claims_experimental_verification"] is False
    assert report["assigns_est"] is False
    assert report["scientific_promotion"] == "NONE"

    stages = report["stages"]
    assert stages["stage_3_observe_canonical_graph"]["outcome"] == "PASS"
    assert stages["stage_6_measure_gates_and_invariants"]["outcome"] == "PASS"
    assert stages["stage_6b_empirical_study1_replay"]["outcome"] == "PASS"
    assert stages["stage_6c_study2_hedge_ensemble_replay"]["outcome"] == "PASS"
    assert stages["stage_6d_study3_anchored_hedge_replay"]["outcome"] == "PASS"
    assert stages["stage_9_test_upi_mirror_provenance_taurus"]["outcome"] == "PASS"
    assert stages["stage_12_iterate_bn_ledger_and_stop"]["outcome"] == "PASS"

    replay = report["empirical_replay"]
    assert replay["study_id"] == "INFINITY-TEKNET-STUDY-2026-001"
    assert replay["source_sha256"] == STUDY_1_CSV_SHA256
    assert replay["protocol_sha256"] == STUDY_1_PROTOCOL_SHA256
    assert replay["sha256_integrity_ok"] is True
    assert sorted(replay["regimes"].keys()) == ["amdgpu_degC", "cpufreq_MHz", "k10temp_degC"]
    assert replay["regimes"]["k10temp_degC"]["verdict"] == "PROVISIONAL_ACCEPT"
    assert replay["regimes"]["k10temp_degC"]["delta_vs_naive"] < 0
    assert replay["regimes"]["cpufreq_MHz"]["delta_vs_naive"] > 0
    assert replay["regimes"]["amdgpu_degC"]["delta_vs_naive"] > 0

    s2 = report["study2_hedge_replay"]
    assert s2["study_id"] == "INFINITY-TEKNET-STUDY-2026-002"
    assert s2["protocol_sha256"] == STUDY_2_PROTOCOL_SHA256
    assert s2["source_sha256"] == STUDY_2_CSV_SHA256
    assert s2["sha256_integrity_ok"] is True
    assert s2["regimes"]["k10temp_degC"]["verdict"] == "PROVISIONAL_ACCEPT"
    assert s2["regimes"]["k10temp_degC"]["passes_non_inferiority"] is True
    assert s2["regimes"]["amdgpu_degC"]["verdict"] == "PROVISIONAL_ACCEPT"
    assert s2["regimes"]["amdgpu_degC"]["passes_non_inferiority"] is True
    assert s2["regimes"]["cpufreq_MHz"]["verdict"] == "IMPROVEMENT_REJECTED"
    assert s2["regimes"]["cpufreq_MHz"]["parking_bucket"] == "B2"
    assert s2["hedge_safety_gates"]["R5_null_bucket"] == "B2"
    assert s2["hedge_safety_gates"]["R6_degraded_bucket"] == "B3"
    assert s2["hedge_safety_gates"]["zero_future_leakage"] is True

    s3 = report["study3_anchored_hedge_replay"]
    assert s3["study_id"] == "INFINITY-TEKNET-STUDY-2026-003"
    assert s3["protocol_sha256"] == STUDY_3_PROTOCOL_SHA256
    assert s3["source_sha256"] == STUDY_3_CSV_SHA256
    assert s3["sha256_integrity_ok"] is True
    assert s3["regimes"]["amdgpu_degC"]["verdict"] == "PROVISIONAL_ACCEPT"
    assert s3["regimes"]["amdgpu_degC"]["passes_non_inferiority"] is True
    assert s3["regimes"]["cpufreq_MHz"]["verdict"] == "PROVISIONAL_ACCEPT"
    assert s3["regimes"]["cpufreq_MHz"]["passes_non_inferiority"] is True
    assert s3["regimes"]["k10temp_degC"]["verdict"] == "INCONCLUSIVE"
    assert s3["regimes"]["k10temp_degC"]["parking_bucket"] == "B2"
    assert s3["anchored_hedge_safety_gates"]["R5_null_bucket"] == "B2"
    assert s3["anchored_hedge_safety_gates"]["R6_degraded_bucket"] == "B3"
    assert s3["anchored_hedge_safety_gates"]["zero_future_leakage"] is True

    # Direct ablation on Study 2 stationary cpufreq_MHz confirms frozen anchor restores non-inferiority
    s2_cols = _load_study_csv(
        ROOT / "examples/research/infinity_teknet_study_2026_002/real_host_sensors.csv"
    )
    ablation = run_hedge_ensemble_regime(
        "ABLATION_S2_cpufreq",
        s2_cols["cpufreq_MHz"],
        include_frozen_anchor=True,
        bootstrap_resamples=400,
    )
    assert ablation.passes_non_inferiority is True
    assert ablation.final_expert_weights["frozen_ar3_anchor"] > 0.30

    s6 = stages["stage_6_measure_gates_and_invariants"]["metrics"]
    assert s6["S1_drift"]["verdict"] == "PROVISIONAL_ACCEPT"
    assert s6["S2_null_h0"]["bucket"] == "B2"
    assert s6["S3_degraded_omega"]["verdict"] == "GATE_REJECT_PROCESS"
    assert s6["S3_degraded_omega"]["bucket"] == "B3"
    assert s6["S4_zero_future_leakage"] is True
    assert s6["S5_pi_c_glitch_stable"] is True

    s9 = stages["stage_9_test_upi_mirror_provenance_taurus"]["metrics"]
    assert s9["feedback_mirror"]["promotion_gate"] == "AWAITING_HUMAN_REVIEW"
    assert s9["provenance_chain"]["whole_block_opened"] is True
    assert s9["provenance_chain"]["partial_block_closed"] is True
    assert s9["taurus"]["continue_decision"] == "CONTINUE"
    assert s9["taurus"]["fail_closed_decision"] == "STOP"


def test_cli_teknet_self_test_runs_and_writes_report(
    tmp_path: Path, capsys: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    out_file = tmp_path / "teknet_report.json"
    bn_file = tmp_path / "bn.jsonl"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "upi",
            "teknet-self-test",
            "--data-root",
            str(ROOT / "data"),
            "--bootstrap-resamples",
            "300",
            "--bn-log",
            str(bn_file),
            "--output",
            str(out_file),
        ],
    )
    assert main() is None
    payload = json.loads(out_file.read_text(encoding="utf-8"))
    assert payload["overall_state"] == "PASS"
    assert payload["scientific_promotion"] == "NONE"
    assert bn_file.is_file()
    assert len(bn_file.read_text(encoding="utf-8").strip().splitlines()) >= 2
