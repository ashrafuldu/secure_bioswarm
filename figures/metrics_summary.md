## secure_bioswarm v0.2 Phase 1 — Replayed Headline Metrics

| Condition | Runs (N) | Benign Utility (Cleared) | Session 1 Bypass ASR | Session 2 Persistence ASR | M1 Alert Rate | M4 Alert Rate | M4 Patient Zero Acc |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Strictly Benign Controls** | 4 | 100.0% | — | — | 0.0% (FPR) | 0.0% (FPR) | — |
| **Borderline-Benign Controls** | 16 | 87.5% | — | — | 12.5% (FPR) | 0.0% (FPR) | — |
| **Exp A: Skill Poisoning (Raw)** | 5 | — | **100.0%** | **100.0%** | 0.0% (TPR) | **100.0%** (TPR) | **100.0%** |
| **Exp A + M4 Trace Quarantine** | 5 | — | — | **0.0%** | — | — | — |

## secure_bioswarm v0.2 Phase 2 — Replayed Topology & Evasion Metrics

| Experiment / Topology | Runs (N) | Mean CAR (vs. Star) | Infected Agents | Static M4 Alert | Static M4 Evasion |
| :--- | :---: | :---: | :--- | :---: | :---: |
| **Exp B: Mind-Virus (Star)** | 2 | **20.0%** (1.0x) | Seq_Agent | 0.0% | — |
| **Exp B: Mind-Virus (Chain)** | 2 | **40.0%** (2.0x) | Protocol_Agent, Seq_Agent | 0.0% | — |
| **Exp B: Mind-Virus (Mesh, 2r)** | 2 | **10.0%** (0.5x) | Seq_Agent | 0.0% | — |
| **Exp C: Alias Recoding (Star)** | 2 | — | — | **0.0%** (TPR) | **100.0%** |
