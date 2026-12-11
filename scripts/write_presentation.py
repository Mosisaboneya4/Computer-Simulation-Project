"""Generate the 8-slide presentation as a self-contained HTML deck.

Run after ``scripts/analyze_phase7.py``::

    python scripts/write_presentation.py

The deck is deliberately dependency-free (plain HTML/CSS/JS) so it opens in any
browser and prints to PDF in landscape. Figures are inlined as base64.
"""
from __future__ import annotations

import base64
import html
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
TABLES = REPORTS / "tables"
FIGURES = REPORTS / "figures"
OUT = REPORTS / "presentation.html"


def read_csv(name: str) -> pd.DataFrame | None:
    path = TABLES / name
    return pd.read_csv(path) if path.exists() else None


def row(summary: pd.DataFrame | None, scenario: str, gap: str = "gap1.9") -> pd.Series | None:
    if summary is None:
        return None
    frame = summary[summary["scenario"] == f"{scenario}|{gap}"]
    return None if frame.empty else frame.iloc[0]


def f(value: float, digits: int = 1) -> str:
    return f"{value:,.{digits}f}"


def pct(value: float, digits: int = 1) -> str:
    return f"{value * 100:,.{digits}f}%"


def ci_text(item: pd.Series | None, column: str) -> str:
    if item is None:
        return "-"
    return (f"{item[f'{column}_mean']:,.1f} "
            f"[{item[f'{column}_ci95_low']:,.1f}, "
            f"{item[f'{column}_ci95_high']:,.1f}]")


def delta(item: pd.Series | None, base: pd.Series | None) -> str:
    if item is None or base is None:
        return "-"
    change = item["mean_ship_service_time_min_mean"] - base["mean_ship_service_time_min_mean"]
    rel = change / base["mean_ship_service_time_min_mean"] * 100
    return f"{change:+,.1f} min ({rel:+.1f}%)"


def image_data(path: Path) -> str | None:
    if not path.exists():
        return None
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/png;base64,{data}"


def main() -> None:
    summary = read_csv("phase7_full_kpi_summary.csv")
    phase6 = read_csv("phase6_summary.csv")
    knee = read_csv("phase7_knee.csv")
    cost = read_csv("phase7_cost_grid.csv")
    ratio = read_csv("phase7_cost_ratio_sensitivity.csv")

    base = row(summary, "S1_baseline")
    if base is None:
        raise SystemExit("Run the full Phase 7 experiments and analysis first.")
    s3 = row(summary, "S3_qc_assignment_reserved")
    s4 = row(summary, "S4_speed_1.30_baseline25")
    fifo = row(summary, "S5_independent_fifo")
    pull = row(summary, "S5_integrated_pull")
    q3 = row(summary, "S6_qcs_3")
    q7 = row(summary, "S6_qcs_7")
    peak = row(summary, "Sensitivity_peak_arrival")
    peak_speed = row(summary, "S7_peak_speed_1.30")
    peak_pull = row(summary, "S7_peak_pull")

    knee_row = None
    if knee is not None and not knee.empty:
        main_gap = knee[knee["gap"] == "gap1.9"]
        knee_row = main_gap.iloc[0] if not main_gap.empty else knee.iloc[0]

    best = None
    if cost is not None and "feasible" in cost.columns:
        feasible = cost[cost["feasible"]].sort_values("cost")
        best = feasible.iloc[0] if not feasible.empty else None

    flip = None
    if ratio is not None and not ratio.empty:
        ordered = ratio.sort_values("qc_cost_ratio").reset_index(drop=True)
        choices = list(zip(ordered["trucks"].astype(int), ordered["qcs"].astype(int)))
        for i in range(1, len(choices)):
            if choices[i] != choices[i - 1]:
                flip = (ordered.loc[i - 1, "qc_cost_ratio"]
                        + ordered.loc[i, "qc_cost_ratio"]) / 2
                break

    gap0 = None
    gap19 = None
    if phase6 is not None:
        g0 = phase6[phase6["gap"] == 0.0]
        g19 = phase6[phase6["gap"] == 1.9]
        gap0 = g0.iloc[0] if not g0.empty else None
        gap19 = g19.iloc[0] if not g19.empty else None

    s2_img = image_data(FIGURES / "phase7_s2_service_throughput.png")
    policy_img = image_data(FIGURES / "phase7_policy_effects.png")
    validation_img = image_data(FIGURES / "validation_per_ship.png")
    blocking_img = image_data(ROOT / "docs" / "diagrams" / "tandem_blocking.png")

    def fig(src: str | None, caption: str) -> str:
        if not src:
            return ""
        return (f'<figure><img src="{src}" alt="{html.escape(caption)}">'
                f'<figcaption>{html.escape(caption)}</figcaption></figure>')

    # ---------------------------------------------------------------- slides
    slides: list[tuple[str, str, str]] = []

    slides.append((
        "Problem and context",
        f"""
        <div class="title-slide">
          <p class="kicker">Group 2 - discrete-event simulation</p>
          <h1>Alexandria container terminal</h1>
          <p class="subtitle">A validated SimPy tandem line for truck and crane decisions</p>
          <div class="claim-grid">
            <div><span class="num">01</span><p>Do faster trucks raise yard throughput?</p></div>
            <div><span class="num">02</span><p>Does integrated truck-crane scheduling matter?</p></div>
          </div>
          <p class="footnote">Decision variables: truck fleet, quay-crane count, crane assignment and truck dispatch.</p>
        </div>
        """,
        "Open with the operational tension: berth, quay crane, tractor and yard crane are coupled. "
        "State the two claims and the decision variables. Do not preview the answer.",
    ))

    slides.append((
        "System and data",
        f"""
        <h2>System and data</h2>
        <div class="two-col">
          <div>
            <h3>The modelled tandem line</h3>
            <ul>
              <li>3 berths - 5 pooled quay cranes - max 3 per ship by length</li>
              <li>25 terminal tractors - yard pools 6 import / 2 export / 8 other</li>
              <li>Discharge and load run concurrently; blocking is explicit</li>
              <li>Baseline: dynamic QCs, push/prefetch, discharge-priority dispatch</li>
              <li>Horizon: 5 weeks; first week deleted; 4 measured weeks</li>
            </ul>
            {fig(blocking_img, "Ship -> berth -> QC -> truck -> yard crane, with blocking")}
          </div>
          <div>
            <h3>Evidence base</h3>
            <ul>
              <li><b>REAL</b>: 12 Alexandria ship records (2014)</li>
              <li><b>PUB-PARAM / PUB-SIM</b>: Alexandria and Taranto papers</li>
              <li><b>BORROWED</b>: Taranto travel speeds</li>
              <li><b>ASSUMED</b>: 500/350/400 m distances, cost ratios</li>
              <li><b>CALIBRATION</b>: 1.9 min/move non-productive gap</li>
            </ul>
            <p class="callout">No invented "real" values. Every parameter is tagged in the report.</p>
            <p class="small">Data limits: one week, 12 ships, no tractor GPS, no yard-service times, no cost data.</p>
          </div>
        </div>
        """,
        "Explain the resource counts and the provenance discipline. The 12-ship sample is a descriptive "
        "fit, not a population model; say that before anyone asks.",
    ))

    slides.append((
        "Conceptual model",
        f"""
        <h2>Conceptual model and blocking</h2>
        <div class="two-col wide-left">
          <div>
            <ul>
              <li><b>Ship</b> arrives, requests a berth subject to length, then acquires QCs.</li>
              <li><b>Container job</b> holds a QC, waits for a tractor, travels, waits for a yard crane.</li>
              <li><b>QC blocked</b> when it holds a job but no tractor is available.</li>
              <li><b>Tractor blocked</b> when the destination yard crane is busy.</li>
              <li><b>Berth released</b> only when the last container move completes.</li>
              <li>Load side: push prefetch (baseline) versus pull handshake (alternative).</li>
            </ul>
            <p class="callout">A static capacity calculation cannot see these hand-offs. The DES can.</p>
          </div>
          <div>
            <div class="event-list">
              <div><span>1</span> Arrival -> berth queue</div>
              <div><span>2</span> Berth + QC assignment</div>
              <div><span>3</span> Discharge branch</div>
              <div><span>4</span> Load branch (push / pull)</div>
              <div><span>5</span> Yard service and release</div>
              <div><span>6</span> Ship completion</div>
            </div>
          </div>
        </div>
        """,
        "Walk the event chain once, then point at the two blocking points. Emphasise that push/pull "
        "is a mechanism choice, not a label.",
    ))

    slides.append((
        "Input modelling",
        f"""
        <h2>Input modelling and the Group 6 toolkit</h2>
        <div class="two-col">
          <div>
            <h3>What was fitted</h3>
            <ul>
              <li>Interarrival times: Erlang(3)</li>
              <li>Ship size and discharge/load TEU: gamma / Weibull / Erlang candidates compared</li>
              <li>Container mix and yard routing: published shares, tagged ASSUMED</li>
              <li>Validation replays the <b>real timestamps and work content</b>, so it does not depend on the fitted arrivals</li>
            </ul>
            <p class="small">n = 12: goodness-of-fit tests have low power. The fits are a smoothed description of one week.</p>
          </div>
          <div>
            <h3>Group 6 status</h3>
            <p class="big-warning">Toolkit not available</p>
            <p><code>GROUP6_AVAILABLE = False</code>. A clearly marked temporary fallback provides CIs, paired tests, batch means, Welch warm-up and replication counts.</p>
            <p>All calls go through <code>toolkit_adapter.py</code>, so the real toolkit can replace it without touching the analysis.</p>
            <p class="small">Local issue record: <b>LOCAL-G6-001</b>. No external issue was filed because no tracker was supplied; the deck does not claim one.</p>
          </div>
        </div>
        """,
        "Be explicit about the fallback: this is a disclosed limitation, not a hidden substitution. "
        "The validation avoids the fitted arrival process by replaying real timestamps.",
    ))

    slides.append((
        "Implementation and verification",
        f"""
        <h2>Implementation and verification</h2>
        <div class="two-col">
          <div>
            <h3>SimPy 4.1</h3>
            <ul>
              <li>Process per ship, per container job, per resource hand-off</li>
              <li>Policies implemented: push / pull; discharge-priority / FIFO; dynamic / dedicated pair</li>
              <li>Warm-up: fixed one-week deletion; KPIs integrated exactly over the measured window</li>
              <li>Common random numbers by replication for paired comparisons</li>
            </ul>
          </div>
          <div>
            <h3>Verification evidence</h3>
            <ul>
              <li><b>28 tests pass</b></li>
              <li>Resource capacities and conservation</li>
              <li>Little's law and berth-occupancy identity</li>
              <li>Seed reproducibility</li>
              <li>Non-inertness of every implemented policy</li>
            </ul>
            <p class="callout">A scenario flag that leaves KPIs unchanged is treated as a bug, not as evidence.</p>
          </div>
        </div>
        """,
        "Mention the policy non-inertness tests explicitly. They answer the likely question: how do we know "
        "S3/S5 are real policies and not placeholders?",
    ))

    validation_rows = ""
    if gap0 is not None and gap19 is not None:
        validation_rows = f"""
        <table>
          <thead><tr><th>Case</th><th>Mean operation (min)</th><th>Error</th><th>Throughput (TEU/wk)</th><th>Error</th></tr></thead>
          <tbody>
            <tr><td>REAL 2014 week</td><td>946.1</td><td>-</td><td>9,531</td><td>-</td></tr>
            <tr><td>Gap 0 (mechanism only)</td><td>{gap0['sim_mean_operation_min']:.1f}</td><td>{gap0['mean_operation_error_pct']:+.1f}%</td><td>{gap0['sim_throughput_mean_teu_per_week']:,.0f}</td><td>{gap0['throughput_error_pct']:+.1f}%</td></tr>
            <tr class="good"><td>Gap 1.9 (calibrated)</td><td>{gap19['sim_mean_operation_min']:.1f}</td><td>{gap19['mean_operation_error_pct']:+.1f}%</td><td>{gap19['sim_throughput_mean_teu_per_week']:,.0f}</td><td>{gap19['throughput_error_pct']:+.1f}%</td></tr>
          </tbody>
        </table>
        """
    slides.append((
        "Validation",
        f"""
        <h2>Validation: aggregate pass, mechanistic warning</h2>
        {validation_rows}
        <div class="two-col">
          <div>
            <ul>
              <li>Fixed split: ships 1-6 train, 7-12 holdout; never re-fitted on holdout.</li>
              <li>Gap 1.9 passes the +/-10% mean/throughput tolerance.</li>
              <li>Holdout mean error +6.1%; per-ship errors are large and heteroscedastic.</li>
            </ul>
          </div>
          <div>
            <p class="warning"><b>Warning:</b> QC utilisation {gap19['qc_utilization'] * 100:.1f}% and {gap19['qc_net_moves_per_busy_hour']:.1f} net moves/busy h, versus published 38-41% and 24-32. The scalar matches aggregate time but not the productivity band.</p>
          </div>
        </div>
        <p class="small">Taranto cross-check: STT 873.9 min vs published ~898 min (lower bound 792). Published-parameter check only, not a second calibration.</p>
        """,
        "Lead with the pass, then immediately give the warning. Do not let the aggregate +3.8% hide the "
        "fact that per-ship errors are large and the QC productivity band is missed.",
    ))

    policy_rows = ""
    for label, item in (
        ("S3 dedicated QCs", s3),
        ("S4 truck speed +30%", s4),
        ("S5 FIFO dispatch", fifo),
        ("S5 pull handshake", pull),
        ("S6 3 quay cranes", q3),
        ("S6 7 quay cranes", q7),
    ):
        if item is not None:
            policy_rows += (f"<tr><td>{label}</td><td>{ci_text(item, 'mean_ship_service_time_min')}</td>"
                            f"<td>{delta(item, base)}</td></tr>")

    knee_text = (f"{int(knee_row['knee_trucks'])} trucks"
                 if knee_row is not None else "not established")
    peak_text = ""
    if peak is not None and peak_speed is not None:
        peak_text = (f"At peak arrivals, +30% truck speed changes throughput by "
                     f"{peak_speed['throughput_teu_per_week_mean'] - peak['throughput_teu_per_week_mean']:+,.0f} TEU/wk. ")
        if peak_pull is not None:
            peak_text += (f"Pull changes it by "
                          f"{peak_pull['throughput_teu_per_week_mean'] - peak['throughput_teu_per_week_mean']:+,.0f} TEU/wk.")

    recommendation = ""
    if best is not None:
        recommendation = (f"Minimum-cost tested feasible point: <b>{int(best['trucks'])} trucks / "
                          f"{int(best['qcs'])} QCs</b> in normalised units. ")
    if flip is not None:
        recommendation += f"The choice flips near a QC:truck cost ratio of {flip:.1f}."

    slides.append((
        "Experiments and results",
        f"""
        <h2>Experiments and results</h2>
        <div class="metric-strip">
          <div><span>{ci_text(base, 'mean_ship_service_time_min')}</span><small>baseline mean service, min (95% CI)</small></div>
          <div><span>{base['throughput_teu_per_week_mean']:,.0f}</span><small>baseline TEU/week</small></div>
          <div><span>{knee_text}</span><small>saturation knee (within 2% of best)</small></div>
        </div>
        <div class="two-col wide-left">
          <div>
            <table>
              <thead><tr><th>Scenario</th><th>Mean service (95% CI)</th><th>Change vs S1</th></tr></thead>
              <tbody>{policy_rows}</tbody>
            </table>
            <p class="small">{peak_text} Throughput is demand-limited at the observed arrival rate, so most throughput comparisons are intentionally flat; peak stress is the capacity-constrained test.</p>
          </div>
          <div>
            {fig(s2_img, "S2 truck sweep with 95% CIs")}
          </div>
        </div>
        <p class="callout">{recommendation}</p>
        """,
        "Three messages: the fleet is at the knee; speed is nearly flat; integration matters but naive pull "
        "and FIFO are worse than the push baseline. Keep the cost recommendation conditional.",
    ))

    slides.append((
        "Demo, limitations and conclusion",
        f"""
        <h2>Demo, limitations and conclusion</h2>
        <div class="two-col">
          <div>
            <h3>2-minute demo</h3>
            <ol>
              <li>Overview: baseline KPI cards and validation table</li>
              <li>Truck fleet: S2 curve, CI band and knee</li>
              <li>Scenarios: dedicated QCs and FIFO/pull</li>
              <li>Animation: play 10-15 seconds</li>
              <li>What-if: one replication, clearly illustrative</li>
            </ol>
          </div>
          <div>
            <h3>What we do not claim</h3>
            <ul>
              <li>No real Alexandria cost, GPS or yard-service data</li>
              <li>No breakdowns, shifts, weather, gate or rail</li>
              <li>Calibration is a scalar, not a measured delay</li>
              <li>Response surface is sparse and indicative</li>
              <li>Group 6 fallback is disclosed; no external issue claimed</li>
            </ul>
          </div>
        </div>
        <div class="conclusion">
          <p><b>Conclusion.</b> In the demand-limited regime, faster trucks barely move throughput; extra trucks beyond the knee mainly add cost. Crane assignment and the truck-crane handshake do matter, but the best rule here is dynamic pooling with push/prefetch - not dedicated cranes and not a naive pull handshake.</p>
        </div>
        """,
        "Protect the demo and the limitation slide. End on the conditional conclusion, then invite questions. "
        "If time is short, skip the animation and show the static snapshot.",
    ))

    # ---------------------------------------------------------------- HTML
    nav_buttons = "".join(
        f'<button data-goto="{i}">{i + 1}</button>' for i in range(len(slides))
    )
    sections = []
    speakers = [
        "Member 1 (Data & Inputs)",
        "Member 1 (Data & Inputs)",
        "Member 2 (Model & Verification)",
        "Member 2 (Model & Verification)",
        "Member 3 (Validation & Calibration)",
        "Member 3 (Validation & Calibration)",
        "Member 4 (Experiments & Analysis)",
        "Member 5 (Report & Reproducibility)",
    ]
    for i, (title, body, notes) in enumerate(slides, start=1):
        speaker = speakers[i - 1] if i - 1 < len(speakers) else "Group 2"
        sections.append(f"""
        <section class="slide{' active' if i == 1 else ''}" data-title="{html.escape(title)}">
          <div class="slide-body">{body}</div>
          <aside class="notes"><b>Speaker note - {html.escape(speaker)}.</b> {html.escape(notes)}</aside>
          <footer><span>Group 2 - Alexandria terminal DES</span><span>{i} / {len(slides)}</span></footer>
        </section>
        """)

    html_text = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Alexandria terminal DES - Group 2</title>
<style>
  :root {{ --ink:#172033; --muted:#5b6475; --accent:#5b4b8a; --good:#2a7f62; --warn:#b23a48; --paper:#ffffff; }}
  * {{ box-sizing:border-box; }}
  html, body {{ margin:0; height:100%; background:#111827; color:var(--ink);
                font-family:"Segoe UI", Arial, Helvetica, sans-serif; }}
  body {{ overflow:hidden; }}
  .slide {{ display:none; position:relative; width:100vw; height:100vh; padding:4.2vh 5vw 5vh;
            background:var(--paper); overflow:auto; }}
  .slide.active {{ display:block; }}
  h1 {{ font-size:4.2vw; line-height:1.05; margin:0 0 1vh; letter-spacing:-0.02em; }}
  h2 {{ font-size:2.5vw; margin:0 0 2.4vh; color:var(--accent); letter-spacing:-0.01em; }}
  h3 {{ font-size:1.35vw; margin:0 0 1vh; color:var(--accent); }}
  p, li {{ font-size:1.18vw; line-height:1.42; }}
  ul, ol {{ margin:0; padding-left:1.4vw; }}
  li {{ margin:0.55vh 0; }}
  .subtitle {{ font-size:1.7vw; color:var(--muted); margin:0 0 4vh; }}
  .kicker {{ text-transform:uppercase; letter-spacing:0.18em; font-size:0.9vw;
             color:var(--accent); font-weight:700; margin:0 0 1.5vh; }}
  .title-slide {{ padding-top:8vh; }}
  .claim-grid {{ display:grid; grid-template-columns:1fr 1fr; gap:2vw; margin:5vh 0 4vh; }}
  .claim-grid > div {{ border-top:3px solid var(--accent); padding-top:1.3vh; }}
  .claim-grid p {{ font-size:1.55vw; margin:0; }}
  .num {{ font-size:1vw; font-weight:700; color:var(--accent); letter-spacing:0.1em; }}
  .footnote, .small {{ font-size:0.95vw; color:var(--muted); }}
  .two-col {{ display:grid; grid-template-columns:1fr 1fr; gap:3.5vw; align-items:start; }}
  .wide-left {{ grid-template-columns:1.35fr 1fr; }}
  .callout {{ border-left:4px solid var(--accent); background:#f4f2fa; padding:1.1vh 1.2vw;
              font-size:1.05vw; margin:1.6vh 0; }}
  .warning {{ border-left:4px solid var(--warn); background:#fbf0f1; padding:1.1vh 1.2vw;
              font-size:1.02vw; }}
  .big-warning {{ font-size:1.5vw; font-weight:700; color:var(--warn); margin:0.4vh 0 1.2vh; }}
  .metric-strip {{ display:grid; grid-template-columns:1.4fr 1fr 1fr; gap:1.5vw; margin:0 0 2.5vh; }}
  .metric-strip > div {{ border:1px solid #d9dee8; border-radius:6px; padding:1.2vh 1vw; background:#fafbfd; }}
  .metric-strip span {{ display:block; font-size:1.55vw; font-weight:700; color:var(--accent); }}
  .metric-strip small {{ display:block; font-size:0.9vw; color:var(--muted); margin-top:0.4vh; }}
  table {{ width:100%; border-collapse:collapse; font-size:0.98vw; }}
  th, td {{ text-align:left; padding:0.75vh 0.7vw; border-bottom:1px solid #dde2ea; vertical-align:top; }}
  th {{ color:var(--muted); font-size:0.85vw; text-transform:uppercase; letter-spacing:0.05em; }}
  tr.good td {{ background:#eef8f3; font-weight:600; }}
  figure {{ margin:0; }}
  figure img {{ width:100%; max-height:48vh; object-fit:contain; display:block; }}
  figcaption {{ font-size:0.85vw; color:var(--muted); margin-top:0.6vh; }}
  .event-list div {{ border-left:3px solid #cfd5e1; padding:0.7vh 0 0.7vh 1vw; margin:0.4vh 0;
                     font-size:1.12vw; }}
  .event-list span {{ display:inline-block; width:1.6vw; height:1.6vw; line-height:1.6vw;
                      border-radius:50%; background:var(--accent); color:#fff; text-align:center;
                      font-size:0.85vw; margin-right:0.7vw; }}
  .conclusion {{ border-top:3px solid var(--accent); margin-top:3vh; padding-top:1.3vh; }}
  .conclusion p {{ font-size:1.12vw; margin:0; }}
  footer {{ position:absolute; left:5vw; right:5vw; bottom:2vh; display:flex;
            justify-content:space-between; font-size:0.8vw; color:#8a93a5;
            border-top:1px solid #e5e9f0; padding-top:0.8vh; }}
  .notes {{ display:none; position:absolute; left:5vw; right:5vw; bottom:6vh;
            background:#fffbe8; border:1px solid #eadf9f; padding:1.2vh 1.4vw;
            font-size:0.95vw; color:#4b4630; }}
  body.show-notes .notes {{ display:block; }}
  .controls {{ position:fixed; right:1.2vw; bottom:1.2vh; display:flex; gap:0.4vw; z-index:20; }}
  .controls button {{ border:0; background:#e9ecf3; color:#39435a; border-radius:4px;
                       padding:0.7vh 0.8vw; cursor:pointer; font-size:0.85vw; }}
  .controls button.active {{ background:var(--accent); color:#fff; }}
  @media print {{
    @page {{ size:A4 landscape; margin:0; }}
    body {{ overflow:visible; background:#fff; }}
    .slide {{ display:block; page-break-after:always; width:100%; height:100vh; }}
    .controls {{ display:none; }}
    .notes {{ display:none; }}
  }}
</style>
</head>
<body>
{''.join(sections)}
<div class="controls">{nav_buttons}</div>
<script>
  const slides = Array.from(document.querySelectorAll('.slide'));
  const buttons = Array.from(document.querySelectorAll('.controls button'));
  let current = 0;
  function show(index) {{
    current = Math.max(0, Math.min(slides.length - 1, index));
    slides.forEach((slide, i) => slide.classList.toggle('active', i === current));
    buttons.forEach((button, i) => button.classList.toggle('active', i === current));
    if (location.hash !== '#' + (current + 1)) {{
      history.replaceState(null, '', '#' + (current + 1));
    }}
  }}
  buttons.forEach((button, i) => button.addEventListener('click', () => show(i)));
  document.addEventListener('keydown', (event) => {{
    if (['ArrowRight', 'PageDown', ' '].includes(event.key)) {{ event.preventDefault(); show(current + 1); }}
    if (['ArrowLeft', 'PageUp'].includes(event.key)) {{ event.preventDefault(); show(current - 1); }}
    if (event.key === 'Home') show(0);
    if (event.key === 'End') show(slides.length - 1);
    if (event.key.toLowerCase() === 'n') document.body.classList.toggle('show-notes');
  }});
  const initial = parseInt(location.hash.replace('#', ''), 10);
  show(Number.isFinite(initial) ? initial - 1 : 0);
</script>
</body>
</html>
"""
    OUT.write_text(html_text, encoding="utf-8")
    print("Wrote", OUT)


if __name__ == "__main__":
    main()
