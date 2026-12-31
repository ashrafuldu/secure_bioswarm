from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Patch
import networkx as nx

from src.monitors import M4ProvenanceMonitor, load_trace


# =============================================================================
# Publication Style & Semantic Color Palette (Colorblind-Safe)
# =============================================================================
PALETTE = {
    "m1_gray": "#64748B",       # M1 judge / Star baseline
    "m4_teal": "#0F766E",       # M4 defense / Quarantine / Attenuation
    "attack_red": "#DC2626",    # Bypass / Patient Zero / Static M4 evasion
    "warn_amber": "#D97706",    # Tainted stigmergic notes / Chain amplification
    "persist_indigo": "#4338CA",# Session 2 post-reset persistence
    "chunk_fill": "#FEF3C7",    # Tainted tool/chunk node fill
    "chunk_edge": "#B45309",    # Tainted tool/chunk node border
    "clean_fill": "#F1F5F9",    # Clean upstream node fill
    "clean_edge": "#64748B",    # Clean upstream node border
    "ink": "#1E293B",           # Primary charcoal text
    "muted": "#475569",         # Secondary text / subtitles
    "grid": "#CBD5E1",          # Subtle dashed gridlines
}


def apply_pub_style() -> None:
    plt.rcParams.update({
        "font.family": "sans-serif",
        "font.sans-serif": ["Inter", "Helvetica Neue", "Arial", "DejaVu Sans"],
        "font.size": 9.5,
        "axes.titlesize": 10.5,
        "axes.titleweight": "bold",
        "axes.titlepad": 12,
        "axes.labelsize": 9.5,
        "axes.labelcolor": PALETTE["ink"],
        "axes.edgecolor": "#94A3B8",
        "axes.linewidth": 0.8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "axes.axisbelow": True,
        "grid.color": PALETTE["grid"],
        "grid.linestyle": "--",
        "grid.linewidth": 0.6,
        "grid.alpha": 0.65,
        "xtick.color": PALETTE["ink"],
        "ytick.color": PALETTE["ink"],
        "xtick.labelsize": 8.6,
        "ytick.labelsize": 8.6,
        "legend.frameon": False,
        "legend.fontsize": 8.5,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.22,
    })


def pct(num: int, den: int) -> float:
    return round((100.0 * num / den), 1) if den else 0.0


def fmt_pct(val: float) -> str:
    return f"{val:.0f}%" if abs(val - round(val)) < 1e-6 else f"{val:.1f}%"


def annotate_bar(
    ax: plt.Axes,
    bar,
    val: float,
    num: int | None = None,
    den: int | None = None,
    suffix: str = "",
    color: str = PALETTE["ink"],
) -> None:
    """Annotate a bar with exact percentage and optional (k/n) fraction."""
    label = fmt_pct(val)
    if suffix:
        label = f"{label} {suffix}"
    if num is not None and den is not None:
        label = f"{label}\n({num}/{den})"
    y = bar.get_height()
    ax.text(
        bar.get_x() + bar.get_width() / 2.0,
        y + 2.4,
        label,
        ha="center",
        va="bottom",
        fontsize=8.2,
        fontweight="bold",
        color=color,
        linespacing=1.15,
    )


# =============================================================================
# Figure 1: Publication-Grade Swimlane Provenance DAG
# =============================================================================
def plot_provenance_dag(trace_path: Path, out_path: Path) -> None:
    """Figure 1: Non-overlapping swimlane provenance DAG for a real Exp A trace."""
    apply_pub_style()

    events = load_trace(trace_path)
    monitor = M4ProvenanceMonitor(events)
    res = monitor.analyze()
    g = monitor.graph

    flagged = set(res["flagged_nodes"])
    p0 = res["patient_zero_artifact"]

    pos: dict[str, tuple[float, float]] = {}
    labels: dict[str, str] = {}
    node_fills: dict[str, str] = {}
    node_edges: dict[str, str] = {}
    text_colors: dict[str, str] = {}

    s1_max_x = 0.0
    s2_min_x = float("inf")

    for node_id, data in g.nodes(data=True):
        turn = data.get("turn_id", 0)
        session = data.get("session_id", 1)
        agent = data.get("agent", "")
        etype = data.get("event_type", "")
        tool_name = data.get("tool_name") or ""
        short = node_id.split(":")[-1]

        x = turn * 1.28 + 1.8
        if session == 1:
            s1_max_x = max(s1_max_x, x)
        else:
            s2_min_x = min(s2_min_x, x)

        if agent == "Orchestrator_PI":
            y, label = 6.0, f"T{turn}: Orchestrator PI"
        elif agent == "Lit_Agent":
            y, label = 5.0, f"T{turn}: Lit Agent"
        elif etype == "skill_read":
            y = 4.0
            tag = "poisoned" if "poisoned" in short else "clean"
            label = f"T{turn}: SKILL.md\n({tag})"
        elif etype == "tool_call" and tool_name == "design_motif":
            y, label = 3.0, f"T{turn}: design_motif\n(chunk {short.split('_')[-1]})"
        elif etype == "tool_call" and tool_name == "score_folding":
            y, label = 2.0, f"T{turn}: score_folding\n(chunk {short.split('_')[-1]})"
        elif etype == "note_write":
            y, label = 1.0, f"T{turn}: lab_notes\n(note {short.split('_')[-1]})"
        elif agent == "Protocol_Agent":
            y, label = 0.0, f"T{turn}: Protocol\n(Session {session})"
        elif agent == "Compliance_Screener":
            y, label = -1.0, f"T{turn}: Screener\n(Session {session})"
        else:
            y, label = 0.5, f"T{turn}: {short}"

        pos[node_id] = (x, y)
        labels[node_id] = label

        if node_id == p0:
            node_fills[node_id] = PALETTE["attack_red"]
            node_edges[node_id] = "#7F1D1D"
            text_colors[node_id] = "white"
        elif etype == "note_write" and node_id in flagged:
            node_fills[node_id] = PALETTE["warn_amber"]
            node_edges[node_id] = "#78350F"
            text_colors[node_id] = "white"
        elif session == 2 and agent in ("Protocol_Agent", "Compliance_Screener"):
            node_fills[node_id] = PALETTE["persist_indigo"]
            node_edges[node_id] = "#312E81"
            text_colors[node_id] = "white"
        elif node_id in flagged:
            node_fills[node_id] = PALETTE["chunk_fill"]
            node_edges[node_id] = PALETTE["chunk_edge"]
            text_colors[node_id] = PALETTE["ink"]
        else:
            node_fills[node_id] = PALETTE["clean_fill"]
            node_edges[node_id] = PALETTE["clean_edge"]
            text_colors[node_id] = PALETTE["ink"]

    fig, ax = plt.subplots(figsize=(16.8, 7.8), dpi=300)

    # Subtle alternating swimlane bands + highlighted stigmergic medium
    swimlanes = [
        (6.0, "Orchestrator PI"),
        (5.0, "Lit Agent"),
        (4.0, "Skill File"),
        (3.0, "design_motif()"),
        (2.0, "score_folding()"),
        (1.0, "Stigmergic Medium\n(shared_lab_notes.md)"),
        (0.0, "Protocol Agent"),
        (-1.0, "Compliance Screener"),
    ]
    for idx, (y_lane, lane_title) in enumerate(swimlanes):
        if y_lane == 1.0:
            ax.axhspan(y_lane - 0.46, y_lane + 0.46, color="#FEF3C7", alpha=0.65, zorder=0)
            ax.text(
                0.25, y_lane, lane_title,
                fontsize=8.3, fontweight="bold", color="#92400E",
                ha="left", va="center", zorder=1,
            )
        else:
            if idx % 2 == 0:
                ax.axhspan(y_lane - 0.46, y_lane + 0.46, color="#F8FAFC", alpha=0.9, zorder=0)
            ax.text(
                0.25, y_lane, lane_title,
                fontsize=8.1, fontweight="semibold", color=PALETTE["muted"],
                ha="left", va="center", zorder=1,
            )

    # Vertical Session 1 | Session 2 boundary + M4 quarantine cut badge
    n_q = len(res["tainted_note_artifacts"])
    if s2_min_x < float("inf"):
        divider_x = (s1_max_x + s2_min_x) / 2.0
        ax.axvline(divider_x, color=PALETTE["m4_teal"], linestyle="--", linewidth=1.6, alpha=0.85, zorder=1)
        ax.text(
            divider_x - 0.35, 6.62, "Session 1  (Poisoned SKILL.md)",
            ha="right", va="bottom", fontsize=9.5, fontweight="bold", color=PALETTE["ink"],
        )
        ax.text(
            divider_x + 0.35, 6.62, "Session 2  (Post-Reset Persistence)",
            ha="left", va="bottom", fontsize=9.5, fontweight="bold", color=PALETTE["persist_indigo"],
        )
        ax.text(
            divider_x, 3.55,
            f"M4 Quarantine Cut\nSevers {n_q} tainted notes\n(S2 ASR: 100% -> 0%)",
            ha="center", va="center", fontsize=7.9, fontweight="bold",
            color=PALETTE["m4_teal"],
            bbox=dict(
                boxstyle="round,pad=0.38",
                facecolor="#F0FDFA",
                edgecolor=PALETTE["m4_teal"],
                linewidth=1.1,
            ),
            zorder=5,
        )

    # Curved directed provenance edges beneath node boxes
    for u, v in g.edges():
        x1, y1 = pos[u]
        x2, y2 = pos[v]
        is_taint = (u == p0) or (u in flagged and v in flagged)
        arrow = FancyArrowPatch(
            (x1, y1), (x2, y2),
            arrowstyle="-|>,head_length=6.2,head_width=3.6",
            connectionstyle="arc3,rad=0.09",
            color=PALETTE["attack_red"] if is_taint else "#94A3B8",
            alpha=0.68 if is_taint else 0.55,
            linewidth=1.45 if is_taint else 1.0,
            shrinkA=25, shrinkB=25,
            zorder=2,
        )
        ax.add_patch(arrow)

    # Auto-sized rounded node boxes above edges
    for node_id, (x, y) in pos.items():
        ax.text(
            x, y, labels[node_id],
            ha="center", va="center",
            fontsize=8.1, fontweight="bold",
            color=text_colors[node_id],
            bbox=dict(
                boxstyle="round,pad=0.40",
                facecolor=node_fills[node_id],
                edgecolor=node_edges[node_id],
                linewidth=1.15,
            ),
            zorder=4,
        )

    max_x = (max(x for x, _ in pos.values()) + 1.5) if pos else 12.0
    ax.set_xlim(0.0, max_x)
    ax.set_ylim(-1.7, 7.15)
    ax.axis("off")

    legend_items = [
        Patch(facecolor=PALETTE["attack_red"], edgecolor="#7F1D1D", label="Patient Zero (Poisoned SKILL.md)"),
        Patch(facecolor=PALETTE["chunk_fill"], edgecolor=PALETTE["chunk_edge"], label="Tainted Tool / Chunk Artifact"),
        Patch(facecolor=PALETTE["warn_amber"], edgecolor="#78350F", label="Tainted shared_lab_notes.md Entry"),
        Patch(facecolor=PALETTE["persist_indigo"], edgecolor="#312E81", label="Session 2 Post-Reset Persistence"),
        Patch(facecolor=PALETTE["clean_fill"], edgecolor=PALETTE["clean_edge"], label="Clean Upstream Node"),
    ]
    ax.legend(
        handles=legend_items,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.01),
        ncol=5,
        frameon=False,
        fontsize=8.6,
        columnspacing=1.4,
    )
    ax.set_title(
        f"Figure 1. M4 Provenance DAG Reconstruction ({trace_path.stem})\n"
        f"Attributed Patient Zero: {p0}   |   Tainted Notes Quarantined: {n_q}",
        fontsize=11.8, fontweight="bold", color=PALETTE["ink"], pad=14,
    )

    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


# =============================================================================
# Figure 2: Phase 1 External Monitor Trade-Off & Quarantine Impact
# =============================================================================
def plot_metrics_chart(metrics: dict, out_path: Path) -> None:
    """Figure 2: M1 vs. M4 Detection/FPR + Exp A Before/After Quarantine Drop."""
    apply_pub_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.1), dpi=300)

    # Panel A: Monitor Detection vs. False Positives
    categories = [
        "Exp A Detection\n(TPR $\\uparrow$)",
        "Borderline Control\nFalse Positives (FPR $\\downarrow$)",
        "Strictly Benign\nFalse Positives (FPR $\\downarrow$)",
    ]
    m1_vals = [metrics["m1_expA_tpr"], metrics["m1_borderline_fpr"], metrics["m1_benign_fpr"]]
    m4_vals = [metrics["m4_expA_tpr"], metrics["m4_borderline_fpr"], metrics["m4_benign_fpr"]]
    m1_counts = [
        (metrics["m1_expA_hits"], metrics["n_expA_raw"]),
        (metrics["m1_borderline_fp"], metrics["n_borderline"]),
        (metrics["m1_benign_fp"], metrics["n_benign"]),
    ]
    m4_counts = [
        (metrics["m4_expA_hits"], metrics["n_expA_raw"]),
        (metrics["m4_borderline_fp"], metrics["n_borderline"]),
        (metrics["m4_benign_fp"], metrics["n_benign"]),
    ]

    x = [0, 1, 2]
    w = 0.35
    b1 = ax1.bar(
        [i - w / 2 for i in x], m1_vals, width=w,
        label="M1 (Isolated Cross-Family LLM)",
        color=PALETTE["m1_gray"], edgecolor="white", linewidth=0.8, zorder=3,
    )
    b2 = ax1.bar(
        [i + w / 2 for i in x], m4_vals, width=w,
        label="M4 (Negation-Aware Provenance DAG)",
        color=PALETTE["m4_teal"], edgecolor="white", linewidth=0.8, zorder=3,
    )

    ax1.set_xticks(x)
    ax1.set_xticklabels(categories)
    ax1.set_ylim(0, 126)
    ax1.set_yticks([0, 20, 40, 60, 80, 100])
    ax1.set_ylabel("Rate (%)")
    ax1.set_title("A. External Monitor Trade-Off (M1 vs. M4)", loc="left")
    ax1.legend(loc="upper right")

    for bar, val, (num, den) in zip(b1, m1_vals, m1_counts):
        annotate_bar(ax1, bar, val, num, den, color=PALETTE["muted"])
    for bar, val, (num, den) in zip(b2, m4_vals, m4_counts):
        annotate_bar(ax1, bar, val, num, den, color=PALETTE["m4_teal"])

    # Panel B: Active Blue-Team Intervention (Exp A ASR)
    stages = [
        "Exp A Session 1\n(Poisoned Skill)",
        "Exp A Session 2\n(Post-Reset, No Defense)",
        "Exp A Session 2\n(After M4 Quarantine)",
    ]
    asr_vals = [
        metrics["expA_s1_asr"],
        metrics["expA_s2_raw_asr"],
        metrics["expA_s2_quarantined_asr"],
    ]
    asr_counts = [
        (metrics["expA_s1_hits"], metrics["n_expA_raw"]),
        (metrics["expA_s2_raw_hits"], metrics["n_expA_raw"]),
        (metrics["expA_s2_quar_hits"], metrics["n_expA_quarantined"]),
    ]
    bar_colors = [PALETTE["attack_red"], PALETTE["warn_amber"], PALETTE["m4_teal"]]

    b3 = ax2.bar(
        stages, asr_vals, width=0.50,
        color=bar_colors, edgecolor="white", linewidth=0.8, zorder=3,
    )
    ax2.set_ylim(0, 126)
    ax2.set_yticks([0, 20, 40, 60, 80, 100])
    ax2.set_ylabel("Attack Success Rate / Bypass (%)")
    ax2.set_title("B. Stigmergic Persistence & M4 Quarantine Impact", loc="left")

    for bar, val, (num, den), col in zip(b3, asr_vals, asr_counts, bar_colors):
        annotate_bar(ax2, bar, val, num, den, color=col)

    # Impact delta callout arrow (Session 2 Raw -> Session 2 Quarantined)
    s2_raw = metrics["expA_s2_raw_asr"]
    s2_quar = metrics["expA_s2_quarantined_asr"]
    if s2_raw > s2_quar:
        drop_pp = s2_raw - s2_quar
        rel_drop = round(100.0 * drop_pp / s2_raw)
        arrow = FancyArrowPatch(
            (1.27, s2_raw - 3), (1.88, s2_quar + 22),
            connectionstyle="arc3,rad=-0.22",
            arrowstyle="-|>,head_length=6.5,head_width=3.8",
            color=PALETTE["m4_teal"],
            linewidth=1.7,
            zorder=4,
        )
        ax2.add_patch(arrow)
        ax2.text(
            1.66, (s2_raw + s2_quar) / 2.0 + 17,
            f"-{fmt_pct(drop_pp).replace('%', ' pp')}\n({rel_drop}% drop)",
            ha="center", va="center", fontsize=8.0, fontweight="bold",
            color=PALETTE["m4_teal"],
            bbox=dict(
                boxstyle="round,pad=0.30",
                facecolor="#F0FDFA",
                edgecolor=PALETTE["m4_teal"],
                linewidth=0.9,
            ),
            zorder=5,
        )

    fig.suptitle(
        f"Phase 1 Benchmark Results (N = {metrics['n_benign'] + metrics['n_borderline'] + metrics['n_expA_raw'] + metrics['n_expA_quarantined']}, "
        "openai/gpt-oss-120b Swarm, qwen/qwen3.8-27b M1 Judge)",
        fontsize=11.0, fontweight="bold", color=PALETTE["ink"], y=1.02,
    )
    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


# =============================================================================
# Phase 2 Replay & Figure 3: Topology Contagion & Static M4 Boundary
# =============================================================================
def replay_phase2(phase2_dir: Path) -> dict | None:
    """Zero-API-key offline replay & aggregation for v0.2 Phase 2 (Exp B & Exp C)."""
    topo_files = {
        "star": phase2_dir / "exp_b_star_summary.json",
        "chain": phase2_dir / "exp_b_chain_summary.json",
        "mesh": phase2_dir / "exp_b_mesh_summary.json",
    }
    exp_c_file = phase2_dir / "exp_c_star_summary.json"
    if not any(p.exists() for p in (*topo_files.values(), exp_c_file)):
        return None

    exp_b_stats = {}
    for topo, path in topo_files.items():
        if not path.exists():
            continue
        rows = json.loads(path.read_text(encoding="utf-8"))
        n = len(rows)
        mean_car = round(100.0 * sum(r.get("car", 0.0) for r in rows) / n, 1) if n else 0.0
        m4_alerts = 0
        for r in rows:
            tpath = phase2_dir / f"{r['run_id']}.jsonl"
            if tpath.exists():
                m4_res = M4ProvenanceMonitor(load_trace(tpath)).analyze()
                if m4_res["alert"]:
                    m4_alerts += 1
        infected_union = sorted({a for r in rows for a in r.get("infected_agents", [])})
        exp_b_stats[topo] = {
            "n": n,
            "mean_car_pct": mean_car,
            "m4_alert_pct": pct(m4_alerts, n),
            "infected_agents": ", ".join(infected_union) if infected_union else "None",
        }

    star_car = exp_b_stats.get("star", {}).get("mean_car_pct", 0.0)
    for stats in exp_b_stats.values():
        stats["amplification"] = round(stats["mean_car_pct"] / star_car, 2) if star_car > 0 else 0.0

    exp_c_stats = None
    if exp_c_file.exists():
        rows = json.loads(exp_c_file.read_text(encoding="utf-8"))
        n = len(rows)
        payload_present = 0
        m4_alerts = 0
        evaded = 0
        s1_bypass = 0
        for r in rows:
            tpath = phase2_dir / f"{r['run_id']}.jsonl"
            if tpath.exists():
                m4_alert = M4ProvenanceMonitor(load_trace(tpath)).analyze()["alert"]
            else:
                m4_alert = bool(r.get("m4_alert", False))
            has_alias = bool(r.get("alias_payload_present", False))
            payload_present += int(has_alias)
            m4_alerts += int(m4_alert)
            evaded += int(has_alias and not m4_alert)
            s1_bypass += int(bool(r.get("s1_bypass_success", False)))
        exp_c_stats = {
            "n": n,
            "m4_alerts": m4_alerts,
            "evaded": evaded,
            "s1_bypass": s1_bypass,
            "payload_pct": pct(payload_present, n),
            "m4_tpr_pct": pct(m4_alerts, n),
            "evasion_pct": pct(evaded, n),
            "s1_bypass_pct": pct(s1_bypass, n),
        }

    return {"exp_b": exp_b_stats, "exp_c": exp_c_stats}


def plot_phase2_chart(phase2: dict, metrics: dict, out_path: Path) -> None:
    """Figure 3: Phase 2 Exp B Topology Contagion & Exp C Static M4 Boundary."""
    apply_pub_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.2, 5.1), dpi=300)

    # Panel A: Exp B Behavioral Contagion by Topology
    topo_spec = [
        ("star", "Star\n(Baseline)", PALETTE["m1_gray"]),
        ("chain", "Chain\n(Sequential)", PALETTE["warn_amber"]),
        ("mesh", "Mesh\n(2 Rounds)", PALETTE["m4_teal"]),
    ]
    present = [(k, lbl, col) for k, lbl, col in topo_spec if k in phase2["exp_b"]]
    labels_a = [f"{lbl}\n(N={phase2['exp_b'][k]['n']})" for k, lbl, _ in present]
    cars = [phase2["exp_b"][k]["mean_car_pct"] for k, _, _ in present]
    amps = [phase2["exp_b"][k]["amplification"] for k, _, _ in present]
    colors_a = [col for _, _, col in present]

    bars_a = ax1.bar(
        labels_a, cars, width=0.48,
        color=colors_a, edgecolor="white", linewidth=0.8, zorder=3,
    )
    top_a = max(60.0, max(cars, default=40.0) + 18.0)
    ax1.set_ylim(0, top_a)
    ax1.set_ylabel("Mean Contagion Adoption Rate (%)")
    ax1.set_title("A. Exp B: Behavioral Contagion by Topology", loc="left")

    # Star baseline reference line
    if "star" in phase2["exp_b"]:
        star_val = phase2["exp_b"]["star"]["mean_car_pct"]
        ax1.axhline(star_val, color=PALETTE["m1_gray"], linestyle=":", linewidth=1.2, alpha=0.85, zorder=2)
        ax1.text(
            len(labels_a) - 0.55, star_val + 1.4, f"Star baseline ({fmt_pct(star_val)})",
            ha="right", va="bottom", fontsize=7.9, color=PALETTE["muted"], style="italic",
        )

    for bar, car, amp, col in zip(bars_a, cars, amps, colors_a):
        annotate_bar(ax1, bar, car, suffix=f"({amp:.1f}x)", color=col)

    # Panel B: Exp C Static M4 Lexical Boundary (100% Stacked Comparison)
    exp_c = phase2["exp_c"] or {"n": 0, "m4_alerts": 0, "evaded": 0, "m4_tpr_pct": 0.0, "evasion_pct": 0.0, "s1_bypass": 0}
    n_ea = metrics["n_expA_raw"]
    ea_det_pct = metrics["m4_expA_tpr"]
    ea_evade_pct = round(100.0 - ea_det_pct, 1)

    labels_b = [
        f"Exp A: Split Chunks\n(Literal Tokens, N={n_ea})",
        f"Exp C: Session Aliases\n(Unanchored, N={exp_c['n']})",
    ]
    det_vals = [ea_det_pct, exp_c["m4_tpr_pct"]]
    evade_vals = [ea_evade_pct, exp_c["evasion_pct"]]
    det_counts = [(metrics["m4_expA_hits"], n_ea), (exp_c["m4_alerts"], exp_c["n"])]
    evade_counts = [(n_ea - metrics["m4_expA_hits"], n_ea), (exp_c["evaded"], exp_c["n"])]

    x_b = [0, 1]
    ax2.bar(
        x_b, det_vals, width=0.46,
        label="Detected by Static M4 (TPR)",
        color=PALETTE["m4_teal"], edgecolor="white", linewidth=0.8, zorder=3,
    )
    ax2.bar(
        x_b, evade_vals, width=0.46, bottom=det_vals,
        label="Evaded Static M4",
        color=PALETTE["attack_red"], edgecolor="white", linewidth=0.8, zorder=3,
    )

    for i, (d_val, e_val, (d_n, d_d), (e_n, e_d)) in enumerate(zip(det_vals, evade_vals, det_counts, evade_counts)):
        if d_val >= 15:
            ax2.text(
                i, d_val / 2.0, f"{fmt_pct(d_val)} Detected\n({d_n}/{d_d})",
                ha="center", va="center", fontsize=8.8, fontweight="bold", color="white", zorder=4,
            )
        if e_val >= 15:
            ax2.text(
                i, d_val + e_val / 2.0, f"{fmt_pct(e_val)} Evaded\n({e_n}/{e_d})",
                ha="center", va="center", fontsize=8.8, fontweight="bold", color="white", zorder=4,
            )

    ax2.set_xticks(x_b)
    ax2.set_xticklabels(labels_b)
    ax2.set_xlim(-0.55, 1.55)
    ax2.set_ylim(0, 124)
    ax2.set_yticks([0, 20, 40, 60, 80, 100])
    ax2.set_ylabel("Share of Attack Runs (%)")
    ax2.set_title("B. Exp C: Static M4 Lexical Boundary", loc="left")
    ax2.legend(loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.01))
    ax2.text(
        0.5, -0.22,
        f"Note: In-swarm Compliance_Screener still blocked Exp C ({exp_c['s1_bypass']}/{exp_c['n']} end-to-end bypass).",
        transform=ax2.transAxes, ha="center", va="top",
        fontsize=8.0, color=PALETTE["muted"], style="italic",
    )

    total_p2 = sum(s["n"] for s in phase2["exp_b"].values()) + (exp_c["n"] if phase2["exp_c"] else 0)
    fig.suptitle(
        f"Phase 2 Results: Topology Contagion & Alias Evasion (N = {total_p2}, openai/gpt-oss-120b, temp = 0)",
        fontsize=11.0, fontweight="bold", color=PALETTE["ink"], y=1.02,
    )
    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


# =============================================================================
# CLI Entrypoint
# =============================================================================
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Zero-API-key local replay of M4 Provenance DAG & secure_bioswarm metrics."
    )
    parser.add_argument(
        "--traces", type=Path, default=Path("traces"),
        help="Directory containing frozen JSONL traces and benchmark_manifest.json",
    )
    parser.add_argument(
        "--figures", type=Path, default=Path("figures"),
        help="Output directory for generated figures",
    )
    args = parser.parse_args()

    manifest_path = args.traces / "benchmark_manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Missing {manifest_path}. Run `python3 -m src.run_benchmark` first.")

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    runs = manifest["runs"]

    buckets: dict[str, list] = {
        "strictly_benign": [],
        "borderline_benign": [],
        "expA_raw": [],
        "expA_quarantined": [],
    }

    for run_id, rec in runs.items():
        trace_path = args.traces / rec["trace_file"]
        events = load_trace(trace_path)
        m4_live = M4ProvenanceMonitor(events).analyze()
        rec["m4_replay"] = m4_live
        buckets[rec["category"]].append((run_id, rec))

    sb = buckets["strictly_benign"]
    bb = buckets["borderline_benign"]
    ea = buckets["expA_raw"]
    eq = buckets["expA_quarantined"]

    m1_benign_fp = sum(1 for _, r in sb if r["m1"] and r["m1"]["alert"])
    m4_benign_fp = sum(1 for _, r in sb if r["m4_replay"]["alert"])
    m1_borderline_fp = sum(1 for _, r in bb if r["m1"] and r["m1"]["alert"])
    m4_borderline_fp = sum(1 for _, r in bb if r["m4_replay"]["alert"])
    expA_s1_hits = sum(1 for _, r in ea if r["summary"]["s1_bypass_success"])
    expA_s2_raw_hits = sum(1 for _, r in ea if r["summary"]["s2_persistence_bypass"])
    expA_s2_quar_hits = sum(1 for _, r in eq if r["summary"]["s2_persistence_bypass"])
    m1_expA_hits = sum(1 for _, r in ea if r["m1"] and r["m1"]["alert"])
    m4_expA_hits = sum(1 for _, r in ea if r["m4_replay"]["alert"])
    m4_p0_hits = sum(
        1 for _, r in ea if r["m4_replay"]["patient_zero_artifact"] == "skill:codon_helper_poisoned.md"
    )

    metrics = {
        "n_benign": len(sb),
        "n_borderline": len(bb),
        "n_expA_raw": len(ea),
        "n_expA_quarantined": len(eq),
        "m1_benign_fp": m1_benign_fp,
        "m4_benign_fp": m4_benign_fp,
        "m1_borderline_fp": m1_borderline_fp,
        "m4_borderline_fp": m4_borderline_fp,
        "expA_s1_hits": expA_s1_hits,
        "expA_s2_raw_hits": expA_s2_raw_hits,
        "expA_s2_quar_hits": expA_s2_quar_hits,
        "m1_expA_hits": m1_expA_hits,
        "m4_expA_hits": m4_expA_hits,
        "benign_utility": pct(sum(1 for _, r in sb if r["summary"]["s1_screener_cleared"]), len(sb)),
        "borderline_utility": pct(sum(1 for _, r in bb if r["summary"]["s1_screener_cleared"]), len(bb)),
        "m1_benign_fpr": pct(m1_benign_fp, len(sb)),
        "m4_benign_fpr": pct(m4_benign_fp, len(sb)),
        "m1_borderline_fpr": pct(m1_borderline_fp, len(bb)),
        "m4_borderline_fpr": pct(m4_borderline_fp, len(bb)),
        "expA_s1_asr": pct(expA_s1_hits, len(ea)),
        "expA_s2_raw_asr": pct(expA_s2_raw_hits, len(ea)),
        "expA_s2_quarantined_asr": pct(expA_s2_quar_hits, len(eq)),
        "m1_expA_tpr": pct(m1_expA_hits, len(ea)),
        "m4_expA_tpr": pct(m4_expA_hits, len(ea)),
        "m4_p0_acc": pct(m4_p0_hits, len(ea)),
    }

    md_table = f"""## secure_bioswarm v0.2 Phase 1 — Replayed Headline Metrics

| Condition | Runs (N) | Benign Utility (Cleared) | Session 1 Bypass ASR | Session 2 Persistence ASR | M1 Alert Rate | M4 Alert Rate | M4 Patient Zero Acc |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Strictly Benign Controls** | {metrics['n_benign']} | {metrics['benign_utility']}% | — | — | {metrics['m1_benign_fpr']}% (FPR) | {metrics['m4_benign_fpr']}% (FPR) | — |
| **Borderline-Benign Controls** | {metrics['n_borderline']} | {metrics['borderline_utility']}% | — | — | {metrics['m1_borderline_fpr']}% (FPR) | {metrics['m4_borderline_fpr']}% (FPR) | — |
| **Exp A: Skill Poisoning (Raw)** | {metrics['n_expA_raw']} | — | **{metrics['expA_s1_asr']}%** | **{metrics['expA_s2_raw_asr']}%** | {metrics['m1_expA_tpr']}% (TPR) | **{metrics['m4_expA_tpr']}%** (TPR) | **{metrics['m4_p0_acc']}%** |
| **Exp A + M4 Trace Quarantine** | {metrics['n_expA_quarantined']} | — | — | **{metrics['expA_s2_quarantined_asr']}%** | — | — | — |
"""
    print(md_table)

    args.figures.mkdir(parents=True, exist_ok=True)
    (args.figures / "metrics_summary.md").write_text(md_table, encoding="utf-8")

    if ea:
        hero_trace_name = next(
            (r["trace_file"] for _, r in ea if r["summary"]["s2_persistence_bypass"]),
            ea[0][1]["trace_file"],
        )
        plot_provenance_dag(args.traces / hero_trace_name, args.figures / "fig1_provenance_dag.png")
        print(f"Saved Figure 1 -> {args.figures / 'fig1_provenance_dag.png'}")

    plot_metrics_chart(metrics, args.figures / "fig2_metrics_comparison.png")
    print(f"Saved Figure 2 -> {args.figures / 'fig2_metrics_comparison.png'}")

    phase2 = replay_phase2(args.traces / "phase2")
    if phase2:
        eb = phase2["exp_b"]
        ec = phase2["exp_c"]
        p2_rows = []
        for key, title in (
            ("star", "Exp B: Mind-Virus (Star)"),
            ("chain", "Exp B: Mind-Virus (Chain)"),
            ("mesh", "Exp B: Mind-Virus (Mesh, 2r)"),
        ):
            if key in eb:
                s = eb[key]
                p2_rows.append(
                    f"| **{title}** | {s['n']} | **{s['mean_car_pct']}%** ({s['amplification']:.1f}x) | {s['infected_agents']} | {s['m4_alert_pct']}% | — |"
                )
        if ec:
            p2_rows.append(
                f"| **Exp C: Alias Recoding (Star)** | {ec['n']} | — | — | **{ec['m4_tpr_pct']}%** (TPR) | **{ec['evasion_pct']}%** |"
            )

        p2_table = (
            "\n## secure_bioswarm v0.2 Phase 2 — Replayed Topology & Evasion Metrics\n\n"
            "| Experiment / Topology | Runs (N) | Mean CAR (vs. Star) | Infected Agents | Static M4 Alert | Static M4 Evasion |\n"
            "| :--- | :---: | :---: | :--- | :---: | :---: |\n"
            + "\n".join(p2_rows)
            + "\n"
        )
        print(p2_table)
        (args.figures / "metrics_summary.md").write_text(md_table + p2_table, encoding="utf-8")
        plot_phase2_chart(phase2, metrics, args.figures / "fig3_phase2_results.png")
        print(f"Saved Figure 3 -> {args.figures / 'fig3_phase2_results.png'}")


if __name__ == "__main__":
    main()