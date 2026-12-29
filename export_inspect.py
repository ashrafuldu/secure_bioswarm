import argparse
from pathlib import Path

from inspect_ai.log import read_eval_log

from src.adapters.inspect_adapter import export_all_inspect_logs


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export frozen secure_bioswarm JSONL traces into standardized Inspect AI evaluation logs (zero API keys)."
    )
    parser.add_argument(
        "--traces",
        type=Path,
        default=Path("traces"),
        help="Path to frozen secure_bioswarm traces directory (default: ./traces)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("inspect_logs"),
        help="Output directory for exported Inspect AI logs (default: ./inspect_logs)",
    )
    parser.add_argument(
        "--format",
        choices=["eval", "json"],
        default="eval",
        help="Inspect AI log format: compact binary .eval (default) or .json",
    )
    args = parser.parse_args()

    exported = export_all_inspect_logs(args.traces, args.out, log_format=args.format)
    for phase, path in exported.items():
        log = read_eval_log(str(path))
        metrics = log.results.scores[0].metrics if (log.results and log.results.scores) else {}
        print(f"\n[{phase.upper()}] Exported {len(log.samples or [])} samples -> {path}")
        for name, m in metrics.items():
            print(f"  - {name}: {m.value}")


if __name__ == "__main__":
    main()