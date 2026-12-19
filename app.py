import os
from datetime import timedelta

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

st.set_page_config(
    page_title="Device ID Accuracy Monitor",
    page_icon="🔍",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Paths, palette, Streamlit-version compatibility
# ---------------------------------------------------------------------------
DAILY_PATH = os.path.join("data", "processed", "daily_customer_accuracy.parquet")
ROOT_PATH = os.path.join("data", "processed", "error_root_causes.parquet")

BG = "#0a0f1c"
PANEL = "#101728"
HAIRLINE = "#1c2638"
TEXT = "#e6ebf5"
MUTED = "#8a97b0"

FN_COLOR = "#38bdf8"    # sky blue  -> Fragmentation (false negative)
FP_COLOR = "#fb923c"    # orange    -> Collision (false positive)
LINE_COLOR = "#6ea8fe"  # accuracy line
ANOM_COLOR = "#f0616d"  # anomalies / bad deltas
GOOD_COLOR = "#4ade80"  # good deltas

FN_LABEL = "FN (Fragmentation)"
FP_LABEL = "FP (Collision)"

# Streamlit >= 1.50 replaced use_container_width with width="stretch".
try:
    _v = tuple(int(p) for p in st.__version__.split(".")[:2])
except ValueError:
    _v = (1, 50)
STRETCH = {"width": "stretch"} if _v >= (1, 50) else {"use_container_width": True}

# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
st.markdown(
    f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700&display=swap');

    html, body, .stApp, [class*="css"] {{
        font-family: 'IBM Plex Sans', 'Segoe UI', sans-serif;
    }}
    .stApp {{ background-color: {BG}; color: {TEXT}; }}
    header[data-testid="stHeader"] {{ background: transparent; }}
    #MainMenu, footer {{ visibility: hidden; }}
    .block-container {{ padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1360px; }}

    /* Sidebar */
    section[data-testid="stSidebar"] {{
        background-color: {PANEL};
        border-right: 1px solid {HAIRLINE};
    }}
    section[data-testid="stSidebar"] h2 {{
        font-size: 1.05rem; font-weight: 600; color: {TEXT};
    }}
    .side-note {{ color: {MUTED}; font-size: 0.8rem; line-height: 1.5; }}

    /* Page header */
    .page-head {{
        display: flex; justify-content: space-between; align-items: flex-end;
        gap: 24px; padding-bottom: 18px; margin-bottom: 22px;
        border-bottom: 1px solid {HAIRLINE};
    }}
    .page-title {{
        font-size: 1.9rem; font-weight: 700; color: #f8fafc;
        letter-spacing: -0.02em; margin: 0 0 4px 0; line-height: 1.15;
    }}
    .page-sub {{ color: {MUTED}; font-size: 0.92rem; margin: 0; max-width: 62ch; }}
    .status {{
        display: flex; align-items: center; gap: 8px; white-space: nowrap;
        color: {MUTED}; font-size: 0.85rem;
    }}
    .status .dot {{ width: 8px; height: 8px; border-radius: 50%; background: var(--c); }}

    /* KPI strip: one panel, hairline dividers */
    .kpi-strip {{
        display: grid; grid-template-columns: repeat(5, 1fr);
        background: {PANEL}; border: 1px solid {HAIRLINE}; border-radius: 12px;
        margin-bottom: 26px;
    }}
    .kpi {{ padding: 16px 20px 14px 20px; border-left: 1px solid {HAIRLINE}; }}
    .kpi:first-child {{ border-left: none; }}
    .kpi-label {{ color: {MUTED}; font-size: 0.85rem; margin-bottom: 4px; }}
    .kpi-label i {{
        display: inline-block; width: 8px; height: 8px; border-radius: 2px;
        margin-right: 7px; background: var(--c);
    }}
    .kpi-value {{
        color: #f8fafc; font-size: 1.85rem; font-weight: 600; line-height: 1.2;
        font-variant-numeric: tabular-nums; letter-spacing: -0.01em;
    }}
    .kpi-delta {{ font-size: 0.8rem; margin-top: 4px; font-variant-numeric: tabular-nums; }}
    .kpi-delta span {{ color: {MUTED}; margin-left: 4px; }}
    .kpi-delta.good {{ color: {GOOD_COLOR}; }}
    .kpi-delta.bad  {{ color: {ANOM_COLOR}; }}
    .kpi-delta.flat {{ color: {MUTED}; }}
    @media (max-width: 900px) {{
        .kpi-strip {{ grid-template-columns: repeat(2, 1fr); }}
        .kpi {{ border-top: 1px solid {HAIRLINE}; }}
        .page-head {{ flex-direction: column; align-items: flex-start; }}
    }}

    /* Section headings */
    .section-heading {{
        font-size: 1.1rem; font-weight: 600; color: #f1f5f9; margin: 8px 0 2px 0;
    }}
    .section-note {{ color: {MUTED}; font-size: 0.86rem; margin: 0 0 10px 0; max-width: 80ch; }}

    /* Plain-language findings */
    .finding {{
        border-left: 3px solid var(--c); padding: 4px 0 4px 14px; margin-bottom: 14px;
    }}
    .finding b {{ color: #f8fafc; font-weight: 600; font-size: 1.05rem; }}
    .finding div {{ color: {MUTED}; font-size: 0.85rem; }}

    /* Tabs */
    div[data-baseweb="tab-list"] {{ gap: 6px; border-bottom: 1px solid {HAIRLINE}; }}
    button[data-baseweb="tab"] {{ color: {MUTED}; font-weight: 500; padding: 10px 14px; }}
    button[data-baseweb="tab"][aria-selected="true"] {{ color: #f8fafc; }}
    div[data-baseweb="tab-highlight"] {{ background-color: {LINE_COLOR}; }}

    /* Buttons */
    .stButton > button, .stDownloadButton > button {{
        background-color: {LINE_COLOR}; color: #08101f; border: none;
        border-radius: 8px; padding: 8px 18px; font-weight: 600;
    }}
    .stButton > button:hover, .stDownloadButton > button:hover {{
        background-color: #8dbaff; color: #08101f;
    }}
    .stButton > button:focus-visible, .stDownloadButton > button:focus-visible {{
        outline: 2px solid #fff; outline-offset: 2px;
    }}

    /* Tables and code */
    div[data-testid="stDataFrame"] {{
        border: 1px solid {HAIRLINE}; border-radius: 10px; overflow: hidden;
    }}
    div[data-testid="stCode"] pre {{ font-size: 0.86rem; line-height: 1.6; }}
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------
@st.cache_data
def load_data():
    daily = pd.read_parquet(DAILY_PATH)
    root = pd.read_parquet(ROOT_PATH)
    daily["event_date"] = pd.to_datetime(daily["event_date"])
    root["event_date"] = pd.to_datetime(root["event_date"])
    return daily, root


def summarize(df):
    reqs = int(df["total_requests"].sum())
    errs = int(df["total_errors"].sum())
    return {
        "reqs": reqs,
        "errs": errs,
        "fn": int(df["fn_fragmentation_count"].sum()),
        "fp": int(df["fp_collision_count"].sum()),
        "acc": (1.0 - errs / reqs) * 100 if reqs else None,
        "anom": int(df["is_anomaly"].sum()),
    }


def pct_change(cur, prev):
    return None if not prev else (cur - prev) / prev * 100


def root_insights(c_root):
    """Top browser, top IP segment and incognito share, shared by the UI and the brief."""
    if c_root.empty:
        return {"browser": ("N/A", 0), "ip": ("N/A", 0), "incognito_errs": 0, "total": 0}

    def top(col):
        g = (
            c_root.groupby(col)[["fn_count", "fp_count"]]
            .sum()
            .assign(total=lambda d: d["fn_count"] + d["fp_count"])
            .sort_values("total", ascending=False)
        )
        return (g.index[0], int(g["total"].iloc[0])) if not g.empty else ("N/A", 0)

    total = int(c_root[["fn_count", "fp_count"]].sum().sum())
    incog = int(c_root.loc[c_root["incognito"] == 1, ["fn_count", "fp_count"]].sum().sum())
    return {"browser": top("browser_full"), "ip": top("ip_type"), "incognito_errs": incog, "total": total}


# ---------------------------------------------------------------------------
# UI helpers
# ---------------------------------------------------------------------------
def section(title, note=None):
    html = f'<div class="section-heading">{title}</div>'
    if note:
        html += f'<p class="section-note">{note}</p>'
    st.markdown(html, unsafe_allow_html=True)


def delta_html(delta, text, good_when):
    """good_when: 'up', 'down', or None for a neutral metric."""
    if delta is None:
        return '<div class="kpi-delta flat">No prior period</div>'
    if abs(delta) < 1e-9:
        return '<div class="kpi-delta flat">No change<span>vs prior period</span></div>'
    up = delta > 0
    arrow = "▲" if up else "▼"
    if good_when is None:
        cls = "flat"
    else:
        cls = "good" if (up == (good_when == "up")) else "bad"
    return f'<div class="kpi-delta {cls}">{arrow} {text}<span>vs prior period</span></div>'


def kpi_strip(cur, prev):
    def rel(key, good_when):
        if prev is None:
            return delta_html(None, "", good_when)
        d = pct_change(cur[key], prev[key])
        return delta_html(d, f"{abs(d):.1f}%" if d is not None else "", good_when)

    if prev is None or prev["acc"] is None or cur["acc"] is None:
        acc_delta = delta_html(None, "", "up")
    else:
        d = cur["acc"] - prev["acc"]
        acc_delta = delta_html(d, f"{abs(d):.2f} pts", "up")

    if prev is None:
        anom_delta = delta_html(None, "", "down")
    else:
        d = cur["anom"] - prev["anom"]
        anom_delta = delta_html(d, f"{abs(d)}", "down")

    acc_txt = f"{cur['acc']:.2f}%" if cur["acc"] is not None else "–"
    cells = [
        ("Requests", f"{cur['reqs']:,}", "#64748b", rel("reqs", None)),
        ("Accuracy", acc_txt, LINE_COLOR, acc_delta),
        ("FN (Fragmentation)", f"{cur['fn']:,}", FN_COLOR, rel("fn", "down")),
        ("FP (Collision)", f"{cur['fp']:,}", FP_COLOR, rel("fp", "down")),
        ("Anomaly days", f"{cur['anom']}", ANOM_COLOR, anom_delta),
    ]
    html = '<div class="kpi-strip">' + "".join(
        f'<div class="kpi" style="--c:{c}"><div class="kpi-label"><i></i>{label}</div>'
        f'<div class="kpi-value">{value}</div>{delta}</div>'
        for label, value, c, delta in cells
    ) + "</div>"
    st.markdown(html, unsafe_allow_html=True)


def style_plotly(fig, height=340, legend=True):
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor=PANEL,
        plot_bgcolor=PANEL,
        height=height,
        margin=dict(l=16, r=16, t=36 if legend else 16, b=16),
        font=dict(family="IBM Plex Sans, Segoe UI, sans-serif", color=TEXT, size=12),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1, title_text=""),
        hoverlabel=dict(bgcolor="#0b1222", bordercolor=HAIRLINE, font_color=TEXT),
    )
    fig.update_xaxes(gridcolor=HAIRLINE, zerolinecolor=HAIRLINE, linecolor=HAIRLINE)
    fig.update_yaxes(gridcolor=HAIRLINE, zerolinecolor=HAIRLINE, linecolor=HAIRLINE)
    return fig


def show_chart(fig):
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False}, **STRETCH)


# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
def portfolio_trend(f_daily):
    ts = f_daily.groupby("event_date", as_index=False).agg(
        total_requests=("total_requests", "sum"),
        total_errors=("total_errors", "sum"),
        anomalies=("is_anomaly", "sum"),
    )
    ts["accuracy_rate"] = 1.0 - ts["total_errors"] / ts["total_requests"]
    ts["avg7"] = ts["accuracy_rate"].rolling(7, min_periods=1).mean()

    fig = make_subplots(
        rows=2, cols=1, shared_xaxes=True, row_heights=[0.78, 0.22], vertical_spacing=0.05
    )
    fig.add_trace(
        go.Scatter(
            x=ts["event_date"], y=ts["accuracy_rate"], mode="lines", name="Daily accuracy",
            line=dict(color="rgba(110,168,254,0.45)", width=1.6),
        ),
        row=1, col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=ts["event_date"], y=ts["avg7"], mode="lines", name="7-day average",
            line=dict(color=LINE_COLOR, width=3),
        ),
        row=1, col=1,
    )
    fig.add_trace(
        go.Bar(
            x=ts["event_date"], y=ts["anomalies"], name="Customers flagged",
            marker_color=ANOM_COLOR, showlegend=True,
        ),
        row=2, col=1,
    )

    drop = ts["accuracy_rate"].diff()
    if len(ts) > 1 and drop.min() <= -0.01:
        i = drop.idxmin()
        fig.add_annotation(
            x=ts.loc[i, "event_date"], y=ts.loc[i, "accuracy_rate"],
            text=f"Biggest one-day drop: {abs(drop.loc[i]) * 100:.1f} pts",
            showarrow=True, arrowhead=2, arrowcolor=MUTED, ax=-90, ay=36,
            font=dict(color=TEXT, size=12), bgcolor="#0b1222", bordercolor=HAIRLINE,
            row=1, col=1,
        )

    fig.update_yaxes(tickformat=".1%", row=1, col=1)
    fig.update_yaxes(title_text="Flagged", rangemode="tozero", showgrid=False, row=2, col=1)
    return style_plotly(fig, height=430)


def customer_trend(f_daily, customer):
    d = f_daily.sort_values("event_date").copy()
    d["avg7"] = d["accuracy_rate"].rolling(7, min_periods=1).mean()

    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=d["event_date"], y=d["accuracy_rate"], mode="lines", name="Daily accuracy",
            line=dict(color="rgba(110,168,254,0.45)", width=1.6),
        )
    )
    fig.add_trace(
        go.Scatter(
            x=d["event_date"], y=d["avg7"], mode="lines", name="7-day average",
            line=dict(color=LINE_COLOR, width=3),
        )
    )
    anom = d[d["is_anomaly"] == 1]
    if not anom.empty:
        fig.add_trace(
            go.Scatter(
                x=anom["event_date"], y=anom["accuracy_rate"], mode="markers",
                name="Anomaly (z ≥ 2.0)",
                marker=dict(color=ANOM_COLOR, size=11, line=dict(color="#fff", width=1.2)),
            )
        )
    fig.add_hline(
        y=d["accuracy_rate"].mean(), line_dash="dot", line_color="#475569",
        annotation_text="period average", annotation_font_color=MUTED,
        annotation_position="bottom right",
    )
    lo = max(0.0, d["accuracy_rate"].min() - 0.02)
    fig.update_yaxes(tickformat=".1%", range=[lo, 1.005])
    return style_plotly(fig, height=400)


def stacked_bar(df, cat, orientation="v", height=340):
    g = (
        df.groupby(cat, as_index=False)
        .agg(fn_count=("fn_count", "sum"), fp_count=("fp_count", "sum"))
        .rename(columns={"fn_count": FN_LABEL, "fp_count": FP_LABEL})
    )
    g["_t"] = g[FN_LABEL] + g[FP_LABEL]
    g = g.sort_values("_t", ascending=(orientation == "h"))
    kw = dict(y=cat, x=[FN_LABEL, FP_LABEL]) if orientation == "h" else dict(x=cat, y=[FN_LABEL, FP_LABEL])
    fig = px.bar(
        g, orientation=orientation, barmode="stack",
        labels={"value": "Errors", cat: ""},
        color_discrete_map={FN_LABEL: FN_COLOR, FP_LABEL: FP_COLOR},
        **kw,
    )
    fig.update_traces(marker_line_width=0)
    fig.update_layout(bargap=0.28)
    return style_plotly(fig, height=height)


def error_mix_donut(fn, fp):
    fig = go.Figure(
        go.Pie(
            labels=[FN_LABEL, FP_LABEL], values=[fn, fp], hole=0.66, sort=False,
            marker=dict(colors=[FN_COLOR, FP_COLOR], line=dict(color=PANEL, width=3)),
            textinfo="percent", textfont=dict(color="#08101f", size=13),
        )
    )
    fig.add_annotation(
        text=f"<b>{fn + fp:,}</b><br><span style='font-size:11px;color:{MUTED}'>errors</span>",
        showarrow=False, font=dict(size=22, color="#f8fafc"),
    )
    fig = style_plotly(fig, height=320, legend=True)
    fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.02, xanchor="center", x=0.5))
    return fig


def browser_ip_heatmap(f_root):
    t = f_root.assign(total=f_root["fn_count"] + f_root["fp_count"])
    pv = t.pivot_table(index="browser_full", columns="ip_type", values="total", aggfunc="sum", fill_value=0)
    pv = pv.loc[pv.sum(axis=1).sort_values(ascending=False).index, pv.sum(axis=0).sort_values(ascending=False).index]
    fig = px.imshow(
        pv, aspect="auto", text_auto=True,
        color_continuous_scale=[[0, PANEL], [0.45, "#1e3a8a"], [1, FN_COLOR]],
        labels=dict(x="", y="", color="Errors"),
    )
    fig.update_coloraxes(showscale=False)
    fig.update_xaxes(side="top", showgrid=False)
    fig.update_yaxes(showgrid=False)
    return style_plotly(fig, height=320, legend=False)


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------
def customer_health_table(f_daily):
    g = (
        f_daily.sort_values("event_date")
        .groupby(["customer_id", "industry"], as_index=False)
        .agg(
            requests=("total_requests", "sum"),
            errors=("total_errors", "sum"),
            anomaly_days=("is_anomaly", "sum"),
            trend=("accuracy_rate", list),
        )
    )
    g["accuracy_pct"] = (1.0 - g["errors"] / g["requests"]) * 100
    g = g.sort_values("accuracy_pct")  # least healthy first
    lo = float(max(0, (g["accuracy_pct"].min() // 5) * 5))
    st.dataframe(
        g[["customer_id", "industry", "requests", "accuracy_pct", "trend", "anomaly_days"]],
        hide_index=True,
        column_config={
            "customer_id": st.column_config.TextColumn("Customer", width="medium"),
            "industry": st.column_config.TextColumn("Industry"),
            "requests": st.column_config.NumberColumn("Requests", format="%d"),
            "accuracy_pct": st.column_config.ProgressColumn(
                "Accuracy", min_value=lo, max_value=100.0, format="%.2f%%"
            ),
            "trend": st.column_config.LineChartColumn("Daily trend"),
            "anomaly_days": st.column_config.NumberColumn("Anomaly days", format="%d"),
        },
        **STRETCH,
    )


def incident_table(anom):
    t = anom.copy()
    t["event_date"] = t["event_date"].dt.date
    t["accuracy_pct"] = t["accuracy_rate"] * 100
    st.dataframe(
        t[
            [
                "event_date", "customer_id", "industry", "total_requests",
                "fn_fragmentation_count", "fp_collision_count", "accuracy_pct", "z_score",
            ]
        ],
        hide_index=True,
        column_config={
            "event_date": st.column_config.DateColumn("Date", format="YYYY-MM-DD"),
            "customer_id": st.column_config.TextColumn("Customer", width="medium"),
            "industry": st.column_config.TextColumn("Industry"),
            "total_requests": st.column_config.NumberColumn("Requests", format="%d"),
            "fn_fragmentation_count": st.column_config.NumberColumn("FN", format="%d", help="Fragmentation"),
            "fp_collision_count": st.column_config.NumberColumn("FP", format="%d", help="Collision"),
            "accuracy_pct": st.column_config.ProgressColumn(
                "Accuracy", min_value=80.0, max_value=100.0, format="%.1f%%"
            ),
            "z_score": st.column_config.NumberColumn("z-score", format="%.2f"),
        },
        **STRETCH,
    )


# ---------------------------------------------------------------------------
# CS brief
# ---------------------------------------------------------------------------
def build_cs_brief(customer_id, c_daily, c_root, c_anomalies, days):
    avg_acc = c_daily["accuracy_rate"].mean() * 100
    total_reqs = int(c_daily["total_requests"].sum())
    total_fn = int(c_daily["fn_fragmentation_count"].sum())
    total_fp = int(c_daily["fp_collision_count"].sum())

    ins = root_insights(c_root)
    top_b_name, top_b_errs = ins["browser"]
    top_ip_name, top_ip_errs = ins["ip"]
    incognito_share = ins["incognito_errs"] / max(ins["total"], 1) * 100

    lines = [
        f"Customer Accuracy Brief: {customer_id}",
        f"- {days}-day volume: {total_reqs:,} identification requests",
        f"- Average accuracy: {avg_acc:.2f}%",
        f"- Error breakdown: {total_fn:,} false-negative fragmentations, {total_fp:,} false-positive collisions",
        f"- Anomaly days flagged (z >= 2.0, error >= 5%): {len(c_anomalies)}",
        f"- Top affected browser: {top_b_name} ({top_b_errs:,} errors)",
        f"- Top affected IP segment: {top_ip_name} ({top_ip_errs:,} errors)",
        f"- Incognito share of errors: {incognito_share:.1f}%",
        "",
        "Recommended next step for Customer Success:",
    ]
    if total_fn > total_fp:
        lines.append(
            f"Check whether {top_b_name} privacy changes or incognito sessions are splitting returning accounts across multiple visitor IDs. Share the exported CSV with the customer engineering team to reconcile against their account_id logs."
        )
    else:
        lines.append(
            f"Review {top_ip_name} traffic clusters where shared network signals merge distinct accounts into a single visitor ID. Recommend pairing visitor_id with secondary risk signals on high-value flows."
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------
def main():
    daily_df, root_df = load_data()
    max_date = daily_df["event_date"].max().normalize()
    min_date = daily_df["event_date"].min().normalize()

    # ---- Sidebar ----------------------------------------------------------
    st.sidebar.header("Investigation filters")
    customers = ["All Customers"] + sorted(daily_df["customer_id"].unique().tolist())
    selected_cust = st.sidebar.selectbox("Customer", customers)

    preset = st.sidebar.radio(
        "Time window",
        ["All data", "Last 30 days", "Last 14 days", "Last 7 days", "Custom"],
        index=0,
    )
    if preset == "Custom":
        picked = st.sidebar.date_input(
            "Date range",
            value=(min_date.date(), max_date.date()),
            min_value=min_date.date(),
            max_value=max_date.date(),
        )
        if isinstance(picked, (tuple, list)) and len(picked) == 2:
            start_d, end_d = pd.to_datetime(picked[0]), pd.to_datetime(picked[1])
        else:
            start_d, end_d = min_date, max_date
    else:
        n = {"Last 30 days": 30, "Last 14 days": 14, "Last 7 days": 7}.get(preset)
        start_d = max(min_date, max_date - timedelta(days=n - 1)) if n else min_date
        end_d = max_date

    st.sidebar.markdown(
        f'<p class="side-note">Showing {start_d:%b %d, %Y} to {end_d:%b %d, %Y}.<br>'
        f"Data runs through {max_date:%b %d, %Y}.</p>",
        unsafe_allow_html=True,
    )

    # ---- Filtering --------------------------------------------------------
    scope_daily, scope_root = daily_df, root_df
    if selected_cust != "All Customers":
        scope_daily = daily_df[daily_df["customer_id"] == selected_cust]
        scope_root = root_df[root_df["customer_id"] == selected_cust]

    in_range = lambda df: df[(df["event_date"] >= start_d) & (df["event_date"] <= end_d)]
    f_daily, f_root = in_range(scope_daily).copy(), in_range(scope_root).copy()

    # Prior period of equal length, for the KPI deltas
    span = (end_d - start_d).days + 1
    prev_end = start_d - timedelta(days=1)
    prev_start = prev_end - timedelta(days=span - 1)
    prev_daily = scope_daily[(scope_daily["event_date"] >= prev_start) & (scope_daily["event_date"] <= prev_end)]

    # ---- Page header ------------------------------------------------------
    recent = int(scope_daily.loc[scope_daily["event_date"] > max_date - timedelta(days=7), "is_anomaly"].sum())
    status_color = ANOM_COLOR if recent else GOOD_COLOR
    status_text = (
        f"{recent} anomaly {'day' if recent == 1 else 'days'} in the last 7 days"
        if recent
        else "No anomalies in the last 7 days"
    )
    st.markdown(
        f"""
        <div class="page-head">
            <div>
                <div class="page-title">Device ID Accuracy &amp; Customer Health</div>
                <p class="page-sub">Self-service investigation portal backed by MS SQL Server (DeviceAccuracyDW) daily rollups and rolling z-score anomaly detection.</p>
            </div>
            <div class="status" style="--c:{status_color}"><span class="dot"></span>{status_text}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if f_daily.empty:
        st.warning("No data for this customer and date range. Widen the time window in the sidebar.")
        return

    cur = summarize(f_daily)
    kpi_strip(cur, summarize(prev_daily) if not prev_daily.empty else None)

    anom_table = f_daily[f_daily["is_anomaly"] == 1].sort_values("error_rate", ascending=False)
    ins = root_insights(f_root)

    tab_over, tab_root, tab_inc, tab_brief = st.tabs(
        ["Overview", "Root causes", f"Incidents ({len(anom_table)})", "Customer Success brief"]
    )

    # ---- Overview ---------------------------------------------------------
    with tab_over:
        section(
            "Daily identification accuracy",
            "Red markers and bars show days where a customer's accuracy fell sharply against its own recent history.",
        )
        show_chart(portfolio_trend(f_daily) if selected_cust == "All Customers" else customer_trend(f_daily, selected_cust))

        if selected_cust == "All Customers":
            section(
                "Customer health",
                "Sorted with the least accurate customers first. The trend line shows each customer's daily accuracy.",
            )
            customer_health_table(f_daily)

    # ---- Root causes ------------------------------------------------------
    with tab_root:
        if f_root.empty:
            st.info("No root-cause records for this selection.")
        else:
            total = max(ins["total"], 1)
            f1, f2, f3 = st.columns(3)
            for col, color, headline, detail in [
                (f1, LINE_COLOR, ins["browser"][0], f"Top affected browser, {ins['browser'][1] / total * 100:.0f}% of errors"),
                (f2, FP_COLOR, ins["ip"][0], f"Top affected IP segment, {ins['ip'][1] / total * 100:.0f}% of errors"),
                (f3, FN_COLOR, f"{ins['incognito_errs'] / total * 100:.0f}%", "of errors come from incognito sessions"),
            ]:
                col.markdown(
                    f'<div class="finding" style="--c:{color}"><b>{headline}</b><div>{detail}</div></div>',
                    unsafe_allow_html=True,
                )

            st.caption(
                "FN (fragmentation): one person split across several visitor IDs. "
                "FP (collision): different people merged into one visitor ID."
            )

            col_l, col_r = st.columns(2)
            with col_l:
                section("Errors by browser version")
                show_chart(stacked_bar(f_root, "browser_full", orientation="h"))
            with col_r:
                section("Errors by IP segment")
                show_chart(stacked_bar(f_root, "ip_type", orientation="v"))

            col_a, col_b = st.columns([1, 2])
            with col_a:
                section("Error mix")
                show_chart(error_mix_donut(cur["fn"], cur["fp"]))
            with col_b:
                section("Where browser and network overlap", "Total errors for each browser and IP segment pair.")
                show_chart(browser_ip_heatmap(f_root))

    # ---- Incidents --------------------------------------------------------
    with tab_inc:
        if anom_table.empty:
            st.info("No anomaly days flagged for the current selection.")
        else:
            worst = anom_table.iloc[0]
            section(
                "Flagged incident queue",
                f"{len(anom_table)} flagged {'day' if len(anom_table) == 1 else 'days'} across "
                f"{anom_table['customer_id'].nunique()} {'customer' if anom_table['customer_id'].nunique() == 1 else 'customers'}. "
                f"Highest error rate: {worst['customer_id']} on {worst['event_date']:%b %d} "
                f"({worst['accuracy_rate'] * 100:.1f}% accurate).",
            )
            incident_table(anom_table)

            cols = [
                "event_date", "customer_id", "industry", "total_requests",
                "fn_fragmentation_count", "fp_collision_count", "accuracy_rate", "z_score",
            ]
            st.download_button(
                label="Download incidents (CSV)",
                data=anom_table[cols].to_csv(index=False).encode("utf-8"),
                file_name="flagged_accuracy_incidents.csv",
                mime="text/csv",
            )

    # ---- CS brief ---------------------------------------------------------
    with tab_brief:
        section(
            "Customer Success brief",
            "A plain-English summary of this selection that you can paste into a ticket or an email.",
        )
        key = (selected_cust, str(start_d.date()), str(end_d.date()))
        if st.button("Generate brief"):
            st.session_state["brief"] = (key, build_cs_brief(selected_cust, f_daily, f_root, anom_table, span))
        saved = st.session_state.get("brief")
        if saved and saved[0] == key:
            st.code(saved[1], language="text")
            st.download_button(
                "Download brief (.txt)", saved[1].encode("utf-8"),
                file_name="accuracy_brief.txt", mime="text/plain",
            )


if __name__ == "__main__":
    main()