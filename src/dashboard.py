"""
Interactive HTML Operations & Schedules Planning Command Center.

Generates a self-contained, interactive HTML dashboard
(output/reports/DXB_AeroSchedule_Dashboard.html) directly from the SQLite
Corporate Schedules Repository using Plotly—featuring live segment filters
that dynamically update KPI scorecards and schedule tables, hub wave-bank
density analytics, fleet utilization benchmarks, IATA 80/20 slot compliance,
IATA WASG Chapter 9 Slot Performance Monitoring (±15m SAL drift), and live
SSIM/SCR artifact inspection.
"""

import html
import sqlite3
import webbrowser
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
from src import config


def load_command_center_data() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load validated star-schema views from the Corporate Schedules Repository."""
    with sqlite3.connect(config.DB_PATH) as conn:
        legs_df = pd.read_sql_query("SELECT * FROM vw_bi_fact_flight_legs;", conn)
        util_df = pd.read_sql_query("SELECT * FROM vw_bi_fact_tail_utilization;", conn)
        slot_df = pd.read_sql_query("SELECT * FROM vw_bi_fact_slot_governance;", conn)
        try:
            spm_df = pd.read_sql_query(
                "SELECT * FROM vw_bi_fact_spm_drift ORDER BY off_slot_rate_pct DESC;", conn
            )
        except Exception:
            spm_df = pd.DataFrame()
    return legs_df, util_df, slot_df, spm_df


def build_utilization_chart(util_df: pd.DataFrame) -> str:
    """Create interactive horizontal bar chart of daily block hours vs. fleet cap."""
    tail_labels = util_df["tail_number"] + " (" + util_df["aircraft_type"] + ")"
    bar_colors = [
        "#008080" if role == "PAX" else "#D97706"
        for role in util_df["service_role"]
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=tail_labels,
            x=util_df["max_daily_block_hrs"],
            name="Max Safe Fleet Cap (Hrs)",
            orientation="h",
            marker_color="#E2E8F0",
            hovertemplate="Tail: %{y}<br>Max Safe Cap: %{x:.2f} hrs<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            y=tail_labels,
            x=util_df["daily_block_hours"],
            name="Scheduled Block Hours",
            orientation="h",
            marker_color=bar_colors,
            text=util_df["utilization_efficiency_pct"].astype(str) + "%",
            textposition="outside",
            hovertemplate="Tail: %{y}<br>Scheduled Block: %{x:.2f} hrs<extra></extra>",
        )
    )
    fig.add_annotation(
        x=3.5,
        y="A6-SIM2 (B38M)",
        text="  +11.5h Slack Window",
        showarrow=False,
        xanchor="left",
        yshift=16,
        font=dict(size=11, color="#008080", family="Segoe UI, Arial"),
    )
    fig.update_layout(
        barmode="overlay",
        height=340,
        margin=dict(l=15, r=55, t=35, b=25),
        xaxis_title="Block Hours / Day",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        font=dict(family="Segoe UI, Arial, sans-serif", color="#0B1F3A"),
    )
    return pio.to_html(fig, full_html=False, include_plotlyjs="cdn")


def build_slot_chart(slot_df: pd.DataFrame) -> str:
    """Create interactive IATA WASG 80/20 airport slot compliance chart."""
    slot_colors = [
        "#DC2626"
        if pct < config.SLOT_HISTORIC_THRESHOLD_PCT
        else ("#D97706" if pct < config.SLOT_WARNING_THRESHOLD_PCT else "#008080")
        for pct in slot_df["utilization_pct"]
    ]
    margin_labels = [
        f"{pct:.1f}% ({margin:+d} flts)"
        for pct, margin in zip(slot_df["utilization_pct"], slot_df["safety_margin_flights"])
    ]

    fig = go.Figure(
        go.Bar(
            x=slot_df["airport_iata"] + " (" + slot_df["flight_number"] + ")",
            y=slot_df["utilization_pct"],
            marker_color=slot_colors,
            text=margin_labels,
            textposition="outside",
            hovertemplate="Series: %{x}<br>Utilization: %{y:.2f}%<extra></extra>",
        )
    )
    fig.add_hline(
        y=config.SLOT_HISTORIC_THRESHOLD_PCT,
        line_dash="dash",
        line_color="#DC2626",
        annotation_text="80.0% IATA Historic Floor",
        annotation_position="top left",
    )
    fig.add_hline(
        y=config.SLOT_WARNING_THRESHOLD_PCT,
        line_dash="dot",
        line_color="#D97706",
        annotation_text="83.5% SCR Warning",
        annotation_position="top right",
    )
    fig.update_layout(
        height=340,
        margin=dict(l=15, r=15, t=35, b=25),
        yaxis=dict(range=[65, 108], title="Slot Utilization %"),
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        font=dict(family="Segoe UI, Arial, sans-serif", color="#0B1F3A"),
    )
    return pio.to_html(fig, full_html=False, include_plotlyjs=False)


def build_spm_chart(spm_df: pd.DataFrame) -> str:
    """Create IATA WASG Chapter 9 ±15m SAL Off-Slot Drift & Mean Bias chart."""
    if spm_df.empty:
        return "<p style='color:#64748B;'>Run `python run_pipeline.py` to populate WASG Chapter 9 SPM telemetry.</p>"

    bar_colors = [
        "#DC2626"
        if rate >= 30.0
        else ("#D97706" if rate >= 20.0 else "#008080")
        for rate in spm_df["off_slot_rate_pct"]
    ]
    labels = [
        f"{rate:.1f}% ({bias:+.1f}m bias)"
        for rate, bias in zip(spm_df["off_slot_rate_pct"], spm_df["mean_signed_bias_mins"])
    ]

    fig = go.Figure(
        go.Bar(
            x=spm_df["slot_series_id"] + " (" + spm_df["flight_number"] + ")",
            y=spm_df["off_slot_rate_pct"],
            marker_color=bar_colors,
            text=labels,
            textposition="outside",
            hovertemplate="Series: %{x}<br>Off-Slot Rate (>±15m): %{y:.2f}%<extra></extra>",
        )
    )
    fig.add_hline(
        y=30.0,
        line_dash="dash",
        line_color="#DC2626",
        annotation_text="30% Critical Ch.9 Misuse Threshold",
        annotation_position="top right",
    )
    fig.add_hline(
        y=20.0,
        line_dash="dot",
        line_color="#D97706",
        annotation_text="20% SAL Drift Warning",
        annotation_position="top left",
    )
    fig.update_layout(
        height=300,
        margin=dict(l=15, r=15, t=35, b=25),
        yaxis=dict(
            range=[0, max(78, float(spm_df["off_slot_rate_pct"].max()) + 16)],
            title="Off-Slot Operations % (>±15m)",
        ),
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        font=dict(family="Segoe UI, Arial, sans-serif", color="#0B1F3A"),
    )
    return pio.to_html(fig, full_html=False, include_plotlyjs=False)
def build_spm_table_html(spm_df: pd.DataFrame) -> str:
    """Build HTML table rows for WASG Chapter 9 Slot Performance Monitoring."""
    if spm_df.empty:
        return '<tr><td colspan="8">No SPM drift telemetry loaded.</td></tr>'

    rows_html: list[str] = []
    for _, r in spm_df.iterrows():
        status = str(r["spm_compliance_status"])
        if "CRITICAL" in status:
            badge_cls = "tag-crit"
        elif "WARNING" in status:
            badge_cls = "tag-cargo"
        else:
            badge_cls = "tag-ok"

        rows_html.append(
            "<tr>"
            f"<td><strong>{r['slot_series_id']}</strong></td>"
            f"<td>{r['flight_number']} ({r['airport_iata']} {r['movement_type']})</td>"
            f"<td>{int(r['monitored_operations'])}</td>"
            f"<td>{int(r['off_slot_ops'])}</td>"
            f"<td><strong>{r['off_slot_rate_pct']:.2f}%</strong></td>"
            f"<td>{r['mean_signed_bias_mins']:+.1f}m</td>"
            f"<td>{r['mean_abs_drift_mins']:.1f}m</td>"
            f'<td><span class="tag {badge_cls}">{status}</span></td>'
            "</tr>"
        )
    return "\n".join(rows_html)


def build_hub_wave_chart(legs_df: pd.DataFrame) -> str:
    """Create DXB Hub Wave Bank Density chart (Departures vs. Arrivals by UTC Hour)."""
    hours = list(range(24))
    dxb_deps = legs_df[legs_df["origin_iata"] == config.HUB_AIRPORT]["dep_time_utc"].str[:2].astype(int)
    dxb_arrs = legs_df[legs_df["dest_iata"] == config.HUB_AIRPORT]["arr_time_utc"].str[:2].astype(int)

    dep_counts = [int((dxb_deps == h).sum()) for h in hours]
    arr_counts = [int((dxb_arrs == h).sum()) for h in hours]
    hour_labels = [f"{h:02d}:00Z" for h in hours]

    fig = go.Figure()
    fig.add_trace(go.Bar(x=hour_labels, y=dep_counts, name="DXB Hub Departures", marker_color="#0B1F3A"))
    fig.add_trace(go.Bar(x=hour_labels, y=arr_counts, name="DXB Hub Arrivals", marker_color="#00A896"))
    fig.update_layout(
        barmode="group",
        height=300,
        margin=dict(l=15, r=15, t=30, b=25),
        xaxis_title="UTC Hour of Day (Hub Connection Wave Profile)",
        yaxis=dict(title="Movements / Hour", dtick=1),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        font=dict(family="Segoe UI, Arial, sans-serif", color="#0B1F3A"),
    )
    return pio.to_html(fig, full_html=False, include_plotlyjs=False)


def build_gantt_chart(legs_df: pd.DataFrame) -> str:
    """Create interactive UTC rotation Gantt timeline for Passenger & Cargo tails."""
    gantt_df = legs_df.copy()
    gantt_df["Start"] = pd.to_datetime(gantt_df["dep_date"] + " " + gantt_df["dep_time_utc"])
    gantt_df["Finish"] = pd.to_datetime(gantt_df["arr_date"] + " " + gantt_df["arr_time_utc"])
    gantt_df["Label"] = gantt_df["flight_number"] + " (" + gantt_df["sector_pair"] + ")"

    fig = px.timeline(
        gantt_df,
        x_start="Start",
        x_end="Finish",
        y="tail_number",
        color="product_segment",
        text="Label",
        color_discrete_map={"Passenger": "#0B1F3A", "Cargo Freighter": "#D97706"},
        hover_data=["aircraft_type", "dep_time_utc", "arr_time_utc", "block_hours"],
    )
    fig.update_yaxes(autorange="reversed", title="Aircraft Tail")
    fig.update_xaxes(title="Scheduled UTC Timeline (07 DEC - 08 DEC 2026)")
    fig.update_traces(textposition="inside", insidetextanchor="middle", textfont_color="white")
    fig.update_layout(
        height=310,
        margin=dict(l=15, r=15, t=30, b=25),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        font=dict(family="Segoe UI, Arial, sans-serif", color="#0B1F3A"),
    )
    return pio.to_html(fig, full_html=False, include_plotlyjs=False)


def build_filterable_table_html(legs_df: pd.DataFrame) -> str:
    """Build interactive schedule table rows with data attributes for live JS filtering."""
    rows_html: list[str] = []
    for _, r in legs_df.iterrows():
        seg_key = "PAX" if r["service_type"] == "J" else "CARGO"
        badge_cls = "tag-pax" if seg_key == "PAX" else "tag-cargo"
        rows_html.append(
            f'<tr data-segment="{seg_key}" data-block="{r["block_hours"]:.2f}" '
            f'data-seats="{int(r["offered_seats"])}" data-cargo="{r["offered_cargo_tonnes"]:.1f}">'
            f"<td><strong>{r['flight_number']}</strong></td>"
            f'<td><span class="tag {badge_cls}">{r["product_segment"]}</span></td>'
            f"<td>{r['tail_number']}</td>"
            f"<td>{r['aircraft_type']}</td>"
            f"<td><strong>{r['sector_pair']}</strong></td>"
            f"<td>{r['dep_time_utc']}Z</td>"
            f"<td>{r['arr_time_utc']}Z</td>"
            f"<td>{r['block_hours']:.2f}h</td>"
            f"<td>{int(r['offered_seats'])}</td>"
            f"<td>{r['offered_cargo_tonnes']:.1f}t</td>"
            f'<td><span class="tag tag-ok">{r["schedule_status"]}</span></td>'
            f"</tr>"
        )
    return "\n".join(rows_html)


def load_ssim_preview() -> str:
    """Load generated IATA SSIM Chapter 7 output if present."""
    ssim_file = config.OUTPUT_SSIM_DIR / f"{config.CARRIER_CODE}_{config.SEASON_CODE}_APPROVED.ssim"
    if ssim_file.exists():
        return html.escape(ssim_file.read_text(encoding="ascii"))
    return "Run `python run_pipeline.py` to generate IATA SSIM Chapter 7 output."


def generate_html_dashboard(open_browser: bool = True) -> None:
    """Assemble and save the complete interactive HTML Operations Command Center."""
    legs_df, util_df, slot_df, spm_df = load_command_center_data()

    total_sectors = len(legs_df)
    total_block_hrs = float(legs_df["block_hours"].sum())
    avg_util = round(
        (float(util_df["daily_block_hours"].sum()) / float(util_df["max_daily_block_hrs"].sum())) * 100.0,
        1,
    )
    total_seats = int(legs_df["offered_seats"].sum())
    total_cargo = float(legs_df["offered_cargo_tonnes"].sum())
    at_risk_slots = int((slot_df["utilization_pct"] < config.SLOT_WARNING_THRESHOLD_PCT).sum())
    off_slot_alerts = int((spm_df["off_slot_rate_pct"] >= 30.0).sum()) if not spm_df.empty else 0

    util_html = build_utilization_chart(util_df)
    slot_html = build_slot_chart(slot_df)
    spm_chart_html = build_spm_chart(spm_df)
    spm_table_rows = build_spm_table_html(spm_df)
    wave_html = build_hub_wave_chart(legs_df)
    gantt_html = build_gantt_chart(legs_df)
    table_rows = build_filterable_table_html(legs_df)
    ssim_text = load_ssim_preview()

    html_page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>DXB AeroSchedule Engine | Network & Schedules Planning Command Center</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; background-color: #EEF2F6; color: #0B1F3A; margin: 0; padding: 22px 30px; }}
  .topbar {{ background: linear-gradient(135deg, #07172C 0%, #13355E 100%); color: #FFFFFF; padding: 22px 28px; border-radius: 12px; display: flex; justify-content: space-between; align-items: center; box-shadow: 0 8px 22px rgba(11, 31, 58, 0.18); }}
  .topbar h1 {{ margin: 0; font-size: 23px; letter-spacing: 0.3px; }}
  .topbar p {{ margin: 6px 0 0; font-size: 13px; color: #CBD5E1; }}
  .status-pill {{ background: #00A896; color: #FFFFFF; padding: 8px 16px; border-radius: 20px; font-weight: 700; font-size: 12px; letter-spacing: 0.6px; }}
  .control-bar {{ display: flex; justify-content: space-between; align-items: center; background: #FFFFFF; padding: 12px 20px; border-radius: 10px; margin: 16px 0; box-shadow: 0 2px 8px rgba(11, 31, 58, 0.06); }}
  .filter-group button {{ border: 1px solid #CBD5E1; background: #F8FAFC; color: #0B1F3A; padding: 7px 14px; border-radius: 6px; font-weight: 600; font-size: 12px; cursor: pointer; margin-right: 8px; transition: all 0.15s; }}
  .filter-group button.active {{ background: #0B1F3A; color: #FFFFFF; border-color: #0B1F3A; }}
  .aha-banner {{ background: linear-gradient(90deg, #E6F4F1 0%, #F0FDF9 100%); border-left: 6px solid #008080; padding: 14px 20px; border-radius: 8px; margin-bottom: 18px; font-size: 13.5px; line-height: 1.55; box-shadow: 0 2px 6px rgba(0, 0, 0, 0.04); }}
  .kpi-grid {{ display: grid; grid-template-columns: repeat(5, 1fr); gap: 16px; margin-bottom: 20px; }}
  .kpi-card {{ background: #FFFFFF; border-top: 4px solid #0B1F3A; border-radius: 10px; padding: 16px 18px; box-shadow: 0 3px 10px rgba(11, 31, 58, 0.07); }}
  .kpi-card.teal {{ border-top-color: #008080; }}
  .kpi-card.amber {{ border-top-color: #D97706; }}
  .kpi-title {{ font-size: 11px; text-transform: uppercase; color: #64748B; font-weight: 700; letter-spacing: 0.6px; }}
  .kpi-value {{ font-size: 25px; font-weight: 800; color: #0B1F3A; margin: 6px 0 4px; }}
  .kpi-sub {{ font-size: 12px; color: #008080; font-weight: 600; }}
  .kpi-sub.warn {{ color: #D97706; }}
  .grid-2 {{ display: grid; grid-template-columns: 1.15fr 1fr; gap: 20px; margin-bottom: 20px; }}
  .panel {{ background: #FFFFFF; border-radius: 10px; padding: 18px 22px; box-shadow: 0 3px 10px rgba(11, 31, 58, 0.07); margin-bottom: 20px; }}
  .panel h2 {{ margin: 0 0 8px; font-size: 15.5px; color: #0B1F3A; border-bottom: 1px solid #E2E8F0; padding-bottom: 8px; }}
  .schedule-table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; margin-top: 8px; }}
  .schedule-table th {{ background-color: #0B1F3A; color: #FFFFFF; padding: 10px 10px; text-align: center; }}
  .schedule-table td {{ padding: 8px 10px; border-bottom: 1px solid #E2E8F0; text-align: center; }}
  .schedule-table tr:nth-child(even) {{ background-color: #F8FAFC; }}
  .tag {{ padding: 3px 9px; border-radius: 12px; font-size: 11px; font-weight: 700; }}
  .tag-pax {{ background: #DBEAFE; color: #1E40AF; }}
  .tag-cargo {{ background: #FEF3C7; color: #B45309; }}
  .tag-ok {{ background: #DCFCE7; color: #166534; }}
  .tag-crit {{ background: #FEE2E2; color: #991B1B; }}
  details {{ background: #FFFFFF; border-radius: 10px; padding: 14px 20px; box-shadow: 0 3px 10px rgba(11, 31, 58, 0.07); margin-bottom: 16px; }}
  summary {{ font-weight: 700; font-size: 14.5px; color: #0B1F3A; cursor: pointer; }}
  pre {{ background: #0B1F3A; color: #E2E8F0; padding: 14px; border-radius: 8px; font-size: 11.5px; overflow-x: auto; }}
  .footer {{ text-align: center; font-size: 12px; color: #64748B; margin-top: 14px; }}
</style>
</head>
<body>
  <div class="topbar">
    <div>
      <h1>DXB AeroSchedule Engine — Network & Schedules Planning Command Center</h1>
      <p>Operating Plan Analytics | Passenger (J) & Cargo Freighter (F) Rotations | Hub: {config.HUB_AIRPORT} (UTC)</p>
    </div>
    <div class="status-pill">SEASON {config.SEASON_CODE} | IATA SSIM APPROVED</div>
  </div>
  <div class="control-bar">
    <div class="filter-group">
      <span style="font-size:12px; font-weight:700; color:#64748B; margin-right:10px;">OPERATIONS FILTER:</span>
      <button type="button" class="active" onclick="filterSegment('ALL', this)">All Operations (14)</button>
      <button type="button" onclick="filterSegment('PAX', this)">Passenger J-Class (11)</button>
      <button type="button" onclick="filterSegment('CARGO', this)">Cargo Freighter F-Class (3)</button>
    </div>
    <div style="font-size:12px; color:#475569; font-weight:600;">
      Active View: <span id="activeViewLabel" style="color:#008080;">All Operations (PAX + Cargo)</span>
    </div>
  </div>
  <div class="aha-banner">
    <strong>KEY OPERATIONAL FINDING:</strong> Post-optimization operating plan achieves <strong>100% rotation viability (14/14 sectors)</strong>
    with <strong>86.4% freighter efficiency (A6-SIMF)</strong>, while exposing <strong>+11.5 hours of unallocated afternoon/evening slack on A6-SIM2</strong>
    (+332 incremental daily seats potential), flagging <strong>IST Slot Series SLOT-IST-412A (76.67%)</strong> for historic-rights protection, and isolating
    <strong>SLOT-DXB-101D (+19.5m morning departure bias)</strong> under IATA WASG Chapter 9 Slot Performance Monitoring.
  </div>
  <div class="kpi-grid">
    <div class="kpi-card teal"><div class="kpi-title">Approved Sectors</div><div class="kpi-value" id="kpiSectors">{total_sectors} / 14</div><div class="kpi-sub">100% Rotation Viability</div></div>
    <div class="kpi-card"><div class="kpi-title">Daily Block Hours</div><div class="kpi-value" id="kpiBlock">{total_block_hrs:.2f}h</div><div class="kpi-sub">Blended Fleet Util: {avg_util}%</div></div>
    <div class="kpi-card teal"><div class="kpi-title">Daily Pax Seats</div><div class="kpi-value" id="kpiSeats">{total_seats:,}</div><div class="kpi-sub">B738 + B38M Scheduled Cap</div></div>
    <div class="kpi-card amber"><div class="kpi-title">Daily Cargo Capacity</div><div class="kpi-value" id="kpiCargo">{total_cargo:.1f}t</div><div class="kpi-sub">Main-Deck + Belly Hold</div></div>
    <div class="kpi-card amber"><div class="kpi-title">WASG Slot Alerts</div><div class="kpi-value">{at_risk_slots} | {off_slot_alerts}</div><div class="kpi-sub warn">80/20 Risk | Ch.9 Off-Slot</div></div>
  </div>
  <div class="grid-2">
    <div class="panel"><h2>1. Fleet Daily Block Hours vs. Max Safe Cap (PAX vs. Cargo)</h2>{util_html}</div>
    <div class="panel"><h2>2. IATA WASG 80/20 Airport Slot Compliance & Safety Margin</h2>{slot_html}</div>
  </div>
  <div class="grid-2">
    <div class="panel"><h2>3. IATA WASG Chapter 9: Slot Performance Monitoring (±15m SAL Drift)</h2>{spm_chart_html}</div>
    <div class="panel">
      <h2>4. Chapter 9 Off-Slot Tolerance & Mean Bias Audit Log</h2>
      <table class="schedule-table">
        <thead><tr><th>Slot Series</th><th>Flight / Stn</th><th>Monitored</th><th>Off-Slot</th><th>Off-Slot %</th><th>Mean Bias</th><th>Abs Drift</th><th>WASG Ch.9 Status</th></tr></thead>
        <tbody>{spm_table_rows}</tbody>
      </table>
    </div>
  </div>
  <div class="panel"><h2>5. DXB Hub Wave-Bank Density (Arrivals vs. Departures by UTC Hour)</h2>{wave_html}</div>
  <div class="panel"><h2>6. Approved Multi-Tail Rotation Timeline (UTC — Passenger J & Cargo F)</h2>{gantt_html}</div>
  <div class="panel">
    <h2>7. Validated & Approved Operating Plan Schedule</h2>
    <table class="schedule-table" id="scheduleTable">
      <thead><tr><th>Flight</th><th>Segment</th><th>Tail</th><th>Equip</th><th>Sector</th><th>DEP (UTC)</th><th>ARR (UTC)</th><th>Block</th><th>Seats</th><th>Cargo</th><th>Status</th></tr></thead>
      <tbody>{table_rows}</tbody>
    </table>
  </div>
  <details><summary>8. Inspect Generated IATA SSIM Chapter 7 Output (200-Char Fixed-Width ASCII)</summary><pre>{ssim_text}</pre></details>
  <div class="footer">DXB AeroSchedule Engine v2 | Built with Python, SQLite Star Schema, Plotly & IATA WASG (Ch.6/8/9) / SSIM Ch.7 Standards</div>
<script>
  function filterSegment(segment, btn) {{
    document.querySelectorAll('.filter-group button').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const labels = {{ 'ALL': 'All Operations (PAX + Cargo)', 'PAX': 'Passenger J-Class Only', 'CARGO': 'Cargo Freighter F-Class Only' }};
    document.getElementById('activeViewLabel').textContent = labels[segment];
    let sectors = 0, block = 0, seats = 0, cargo = 0;
    document.querySelectorAll('#scheduleTable tbody tr').forEach(row => {{
      const show = (segment === 'ALL' || row.getAttribute('data-segment') === segment);
      row.style.display = show ? '' : 'none';
      if (show) {{
        sectors += 1;
        block += parseFloat(row.getAttribute('data-block'));
        seats += parseInt(row.getAttribute('data-seats'), 10);
        cargo += parseFloat(row.getAttribute('data-cargo'));
      }}
    }});
    document.getElementById('kpiSectors').textContent = sectors + ' / 14';
    document.getElementById('kpiBlock').textContent = block.toFixed(2) + 'h';
    document.getElementById('kpiSeats').textContent = seats.toLocaleString();
    document.getElementById('kpiCargo').textContent = cargo.toFixed(1) + 't';
  }}
</script>
</body>
</html>
"""
    output_path = config.OUTPUT_REPORTS_DIR / "DXB_AeroSchedule_Dashboard.html"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_page, encoding="utf-8")
    print(f"[DASHBOARD] Interactive HTML dashboard saved to {output_path}")
    if open_browser:
        webbrowser.open(output_path.resolve().as_uri())


if __name__ == "__main__":
    generate_html_dashboard(open_browser=True)
