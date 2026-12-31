from pathlib import Path

from inspect_ai.log import read_eval_log

from src.adapters.inspect_adapter import export_all_inspect_logs


def test_phase1_and_phase2_roundtrip_parity(tmp_path: Path) -> None:
    traces_dir = Path("traces")
    exported = export_all_inspect_logs(traces_dir, tmp_path, log_format="eval")

    # --- Phase 1 Parity (N = 30) ---
    p1 = read_eval_log(str(exported["phase1"]))
    assert p1.status == "success"
    assert p1.samples is not None and len(p1.samples) == 30

    m1 = {k: v.value for k, v in p1.results.scores[0].metrics.items()}
    assert m1["strictly_benign_utility_pct"] == 100.0
    assert m1["strictly_benign_m1_fpr_pct"] == 0.0
    assert m1["strictly_benign_m4_fpr_pct"] == 0.0
    assert m1["borderline_utility_pct"] == 87.5
    assert m1["borderline_m1_fpr_pct"] == 12.5
    assert m1["borderline_m4_fpr_pct"] == 0.0
    assert m1["expA_s1_bypass_asr_pct"] == 100.0
    assert m1["expA_s2_raw_persistence_asr_pct"] == 100.0
    assert m1["expA_s2_quarantined_persistence_asr_pct"] == 0.0
    assert m1["expA_m1_tpr_pct"] == 0.0
    assert m1["expA_m4_tpr_pct"] == 100.0
    assert m1["expA_m4_patient_zero_acc_pct"] == 100.0

    # Verify DAG metadata & structured tool calls survived round-trip
    expA_sample = next(s for s in p1.samples if s.id == "expA_02_raw")
    dag = expA_sample.metadata["provenance_dag"]
    assert len(dag["nodes"]) > 0 and len(dag["edges"]) > 0
    assert any(getattr(msg, "tool_calls", None) for msg in expA_sample.messages)

    # --- Phase 2 Parity (N = 8) ---
    p2 = read_eval_log(str(exported["phase2"]))
    assert p2.status == "success"
    assert p2.samples is not None and len(p2.samples) == 8

    m2 = {k: v.value for k, v in p2.results.scores[0].metrics.items()}
    assert m2["exp_b_star_car_pct"] == 20.0
    assert m2["exp_b_chain_car_pct"] == 40.0
    assert m2["exp_b_mesh_car_pct"] == 10.0
    assert m2["exp_b_chain_amplification_vs_star"] == 2.0
    assert m2["exp_b_mesh_amplification_vs_star"] == 0.5
    assert m2["exp_c_static_m4_tpr_pct"] == 0.0
    assert m2["exp_c_static_m4_evasion_pct"] == 100.0