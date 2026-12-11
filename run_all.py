"""One-command runner for the whole project.

Usage
-----
    python run_all.py                 # full pipeline (30-replication experiments)
    python run_all.py --quick         # fast smoke run (3 replications)
    python run_all.py --skip-experiments
                                      # regenerate analysis/report/dashboard from
                                      # existing result tables (no long simulation)
    python run_all.py --resume        # continue an interrupted full experiment
    python run_all.py --no-dashboard  # run the pipeline without starting the GUI
    python run_all.py --port 8502     # use a different dashboard port

The pipeline starts the Streamlit dashboard automatically at the end and opens
http://localhost:8501/ in the default browser. The URL is also written to
``reports/dashboard_url.txt``.

Full pipeline
-------------
1. Phase 2 input modelling (fits + figures)
2. Full test suite
3. Phase 6 replay validation and calibration (30 seeds)
4. Taranto published-parameter cross-check
5. Phase 7 core experiments (21 scenarios x 30 main-gap replications)
6. Phase 7 statistics, response surface, cost analysis and figures
7. Configuration snapshots and dashboard demo data
8. Final report (Markdown + self-contained printable HTML)

Every output is written under ``reports/``; the dashboard reads the same tables.
"""
from __future__ import annotations

import argparse
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_PORT = 8501


def port_open(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def launch_dashboard(port: int = DEFAULT_PORT) -> str:
    """Start Streamlit in the background and return the dashboard URL.

    If the port is already serving a dashboard, reuse it instead of starting a
    second server. The browser is opened automatically; the URL is also printed
    and written to ``reports/dashboard_url.txt``.
    """
    url = f"http://localhost:{port}/"
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    (reports / "dashboard_url.txt").write_text(url + "\n", encoding="ascii")

    if port_open(port):
        print(f"\nDashboard already running: {url}")
    else:
        log_path = reports / "dashboard.log"
        log = log_path.open("w", encoding="utf-8")
        cmd = [
            sys.executable, "-m", "streamlit", "run", "dashboard/app.py",
            "--server.headless", "true",
            "--server.port", str(port),
            "--browser.gatherUsageStats", "false",
        ]
        print("\n$", " ".join(cmd), flush=True)
        subprocess.Popen(
            cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
        )
        for _ in range(40):
            if port_open(port):
                break
            time.sleep(0.5)
        else:
            print(f"Dashboard did not start on port {port}; see {log_path}")
            return url
        print(f"Dashboard started (log: {log_path})")

    print(f"\nLive dashboard: {url}")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    return url


def run(cmd: list[str]) -> None:
    print("\n$", " ".join(cmd), flush=True)
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        sys.exit(result.returncode)


def require(path: Path, hint: str) -> None:
    if not path.exists():
        sys.exit(f"Missing {path}. {hint}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true",
                        help="3-replication smoke design, no final report")
    parser.add_argument("--skip-experiments", action="store_true",
                        help="reuse existing tables; regenerate analysis and reports")
    parser.add_argument("--extended", action="store_true",
                        help="run the larger Phase 7 design (slower)")
    parser.add_argument("--resume", action="store_true",
                        help="continue an interrupted Phase 7 run from checkpoints")
    parser.add_argument("--workers", type=int, default=2,
                        help="parallel workers (default 2; the model is CPU-bound)")
    parser.add_argument("--no-dashboard", action="store_true",
                        help="do not start the Streamlit GUI after the run")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT,
                        help=f"dashboard port (default {DEFAULT_PORT})")
    args = parser.parse_args()
    py = sys.executable

    if not args.skip_experiments:
        # Phase 2: input modelling (fast, deterministic).
        run([py, "scripts/phase2_input_modeling.py"])

        # Full test suite. A failure stops the pipeline.
        run([py, "-m", "pytest", "-q", "tests/"])

        # Phase 6: replay validation and calibration.
        if not args.quick:
            run([py, "scripts/run_phase6_validation.py"])

        # Taranto published-parameter cross-check.
        run([py, "scripts/run_taranto.py"])

    # Phase 7 experiments.
    if not args.skip_experiments:
        cmd = [py, "scripts/run_phase7_experiments.py"]
        cmd.append("--quick" if args.quick else "--full")
        if not args.quick:
            cmd += ["--workers", str(max(1, args.workers))]
            if args.resume:
                cmd.append("--resume")
        run(cmd)

    if args.quick:
        print("\nQuick smoke run finished. Full reports need the 30-replication run.")
        if not args.no_dashboard:
            launch_dashboard(args.port)
        return

    require(ROOT / "reports" / "tables" / "phase7_full_kpi_summary.csv",
            "Run the full Phase 7 experiments first.")
    require(ROOT / "reports" / "tables" / "phase7_full_per_replication.csv",
            "Run the full Phase 7 experiments first.")
    require(ROOT / "reports" / "tables" / "phase6_summary.csv",
            "Run Phase 6 validation first.")

    # Analysis, figures, experiment chapter.
    run([py, "scripts/analyze_phase7.py"])
    # Validation chapter from the Phase 6 tables.
    run([py, "scripts/write_phase6_report.py"])

    # Configuration snapshots and dashboard demo data.
    run([py, "scripts/dump_config.py"])
    run([py, "scripts/make_demo_timeline.py"])

    # Final report: Markdown plus self-contained printable HTML.
    run([py, "scripts/write_final_report.py"])
    # Eight-slide presentation deck.
    run([py, "scripts/write_presentation.py"])

    print("\nAll done.")
    print("  Report:    reports/final_report.md / reports/final_report.html")
    print("  Tables:    reports/tables/")
    print("  Figures:   reports/figures/")
    if not args.no_dashboard:
        launch_dashboard(args.port)


if __name__ == "__main__":
    main()
