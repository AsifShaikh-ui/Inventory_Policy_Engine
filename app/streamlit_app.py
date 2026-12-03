import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import config  # noqa: E402

PROCESSED = config.PROCESSED_DIR
RULE_NAMES = {
    "current": "Order up to reorder point + 1 week",
    "batch4": "Order up to reorder point + 4 weeks",
    "batch8": "Order up to reorder point + 8 weeks",
    "batch4_moq6": "4 weeks, minimum 6 units per order",
}
POLICY_NAMES = {
    "ours_low": "Ours, low service",
    "ours_default": "Ours, default service",
    "ours_high": "Ours, high service",
}

st.set_page_config(page_title="Inventory Policy Engine", layout="wide")


@st.cache_data
def load_policy():
    return pd.read_parquet(PROCESSED / "policy_params.parquet")


@st.cache_data
def load_recent():
    return pd.read_parquet(PROCESSED / "app_recent_sales.parquet")


@st.cache_data
def load_tradeoff():
    return pd.read_parquet(PROCESSED / "app_tradeoff.parquet")


def label(s: str) -> str:
    if s in POLICY_NAMES:
        return POLICY_NAMES[s]
    return f"Baseline {s.replace('base_', '').replace('d', '')} days"


st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&display=swap');
    :root {
        --navy: #132238;
        --blue: #2867e8;
        --muted: #667085;
        --line: #e7eaf0;
        --surface: #ffffff;
        --soft: #f5f7fb;
        --green: #16856b;
    }
    html, body, [class*="css"] {
        font-family: "DM Sans", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    }
    .stApp { background: #f4f6fa; }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stSidebar"] {
        background: #101c30;
        border-right: 1px solid rgba(255,255,255,.06);
    }
    [data-testid="stSidebar"] * { color: #e8edf7; }
    [data-testid="stSidebar"] [data-baseweb="select"] * { color: #172033; }
    [data-testid="stSidebar"] .stSlider [data-testid="stTickBar"] { color: #aab5c7; }
    [data-testid="stMainBlockContainer"] {
        max-width: 1280px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }
    .brand {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 4px 2px 22px;
        font-size: 17px;
        font-weight: 700;
        letter-spacing: -.2px;
    }
    .brand-mark {
        width: 34px;
        height: 34px;
        border-radius: 10px;
        display: grid;
        place-items: center;
        background: #2867e8;
        color: white !important;
        font-size: 18px;
        box-shadow: 0 8px 22px rgba(40,103,232,.28);
    }
    .sidebar-label {
        color: #94a3b8;
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 1.2px;
        margin: 10px 0 8px;
    }
    .assumption-box {
        margin-top: 22px;
        padding: 14px;
        border: 1px solid rgba(255,255,255,.09);
        border-radius: 12px;
        background: rgba(255,255,255,.035);
        color: #abb7c9;
        font-size: 12px;
        line-height: 1.55;
    }
    .assumption-box strong { color: #f7f9fc; }
    .page-header {
        margin-bottom: 18px;
    }
    .page-header h1 {
        margin: 0 0 5px;
        color: var(--navy);
        font-size: 32px;
        line-height: 1.15;
        letter-spacing: -.8px;
    }
    .page-header p {
        margin: 0;
        color: var(--muted);
        font-size: 14px;
    }
    [data-testid="stTabs"] { border-bottom: 1px solid var(--line); }
    button[data-baseweb="tab"] {
        height: 44px;
        font-weight: 600;
    }
    [data-testid="stMetric"] {
        background: var(--surface);
        border: 1px solid var(--line);
        border-radius: 14px;
        padding: 16px 18px;
        box-shadow: 0 4px 16px rgba(20,34,56,.035);
    }
    [data-testid="stMetricLabel"] {
        color: var(--muted);
        font-size: 12px;
        font-weight: 600;
    }
    [data-testid="stMetricValue"] {
        color: var(--navy);
        font-size: 24px;
        font-weight: 700;
    }
    [data-testid="stDataFrame"] {
        border: 1px solid var(--line);
        border-radius: 12px;
        overflow: hidden;
    }
    [data-testid="stAlert"] {
        border-radius: 10px;
        border: 1px solid #dce4f2;
        background: #f8faff;
    }
    .section-label {
        color: var(--muted);
        font-size: 12px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: .9px;
        margin: 8px 0 14px;
    }
    .decision-card {
        background: linear-gradient(135deg, #edf4ff 0%, #f8fbff 100%);
        border: 1px solid #dbe7fb;
        border-radius: 14px;
        padding: 16px 18px;
        margin: 12px 0 18px;
        color: #344054;
    }
    .decision-card strong { color: #1f4fa3; }
    .caption-muted { color: #7b8493; font-size: 12px; }
    #MainMenu, footer { visibility: hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="brand-mark">⌁</div><span>Inventory Engine</span></div>',
        unsafe_allow_html=True,
    )
    st.markdown('<div class="sidebar-label">Analysis workspace</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="assumption-box"><strong>Model assumptions</strong><br>'
        f'{config.LEAD_TIME_DAYS}-day lead time<br>224-day backtest window'
        '</div>',
        unsafe_allow_html=True,
    )

st.markdown(
    """
    <div class="page-header">
        <h1>Inventory policy overview</h1>
        <p>M5 Walmart demand · Reorder sizing and policy backtest</p>
    </div>
    """,
    unsafe_allow_html=True,
)

policy = load_policy()
tab1, tab2 = st.tabs(["Item reorder point", "Policy trade-off"])

# ---------------- Tab 1 ----------------
with tab1:
    st.markdown('<div class="section-label">Item selection</div>', unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    store = c1.selectbox("Store", sorted(policy["store_id"].unique()))
    items = sorted(policy.loc[policy["store_id"] == store, "item_id"])
    item = c2.selectbox("Item", items)

    row = policy[(policy["store_id"] == store) & (policy["item_id"] == item)].iloc[0]
    rop = int(np.ceil(row["reorder_point"]))
    target = config.SERVICE_LEVELS[row["abc"]]

    st.markdown('<div class="section-label">Policy summary</div>', unsafe_allow_html=True)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Class", f"{row['abc']} / {row['demand_class']}")
    m2.metric("Forecast, next 7 days", f"{row['forecast_7d']:.1f} units")
    m3.metric("Safety stock", f"{row['safety_stock']:.1f} units")
    m4.metric("Reorder point", f"{rop} units")

    st.markdown(
        f'<div class="decision-card"><strong>Reorder action:</strong> '
        f'When inventory position reaches <strong>{rop} units or fewer</strong>, place an order. '
        f'The buffer targets {target:.0%} coverage over a {config.LEAD_TIME_DAYS}-day lead time '
        f'for this class {row["abc"]} item.</div>',
        unsafe_allow_html=True,
    )
    if row["source"] == "pooled":
        st.caption(
            "Pooled estimate: not enough comparable items were available, so this item uses "
            "the whole ABC-class buffer."
        )

    recent = load_recent()
    hist = recent[(recent["store_id"] == store) & (recent["item_id"] == item)]
    st.markdown('<div class="section-label">Recent demand</div>', unsafe_allow_html=True)
    fig = px.bar(hist, x="date", y="units_sold")
    fig.update_traces(
        marker_color="#2867e8",
        marker_line_width=0,
        hovertemplate="<b>%{x|%d %b %Y}</b><br>%{y:.0f} units<extra></extra>",
    )
    fig.update_layout(
        title=None,
        height=330,
        margin=dict(l=20, r=20, t=10, b=20),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="Units sold",
        xaxis_title=None,
        font=dict(family="DM Sans, sans-serif", color="#667085"),
        bargap=0.35,
        hoverlabel=dict(bgcolor="#132238", font_color="white"),
    )
    fig.update_xaxes(showgrid=False, zeroline=False, tickformat="%d %b")
    fig.update_yaxes(gridcolor="#edf0f5", zeroline=False)
    st.plotly_chart(fig, use_container_width=True)

# ---------------- Tab 2 ----------------
with tab2:
    st.markdown('<div class="section-label">Scenario controls</div>', unsafe_allow_html=True)
    tr = load_tradeoff()
    c1, c2, c3 = st.columns(3)
    rule = c1.selectbox(
        "Order rule", list(RULE_NAMES), format_func=lambda r: RULE_NAMES[r]
    )
    order_cost = c2.slider("Cost per order ($)", 0.0, 10.0, float(config.ORDER_COST), 0.5)
    classes = c3.multiselect("ABC classes", ["A", "B", "C"], default=["A", "B", "C"])

    t = tr[(tr["rule"] == rule) & (tr["abc"].isin(classes))]
    if t.empty:
        st.warning("Pick at least one class.")
    else:
        g = t.groupby("scenario")[
            ["demand", "sold", "inv_value", "orders", "lost_margin"]
        ].sum()
        out = pd.DataFrame(index=g.index)
        out["Fill rate"] = g["sold"] / g["demand"]
        out["Stock value ($)"] = g["inv_value"] / config.TEST_DAYS
        out["Holding ($)"] = g["inv_value"] * config.HOLDING_RATE / 365
        out["Ordering ($)"] = g["orders"] * order_cost
        out["Lost margin ($)"] = g["lost_margin"]
        out["Total cost ($)"] = (
            out["Holding ($)"] + out["Ordering ($)"] + out["Lost margin ($)"]
        )
        out["Policy"] = [label(s) for s in out.index]
        out["Type"] = np.where(out.index.str.startswith("ours"), "Our policy", "Baseline")

        best_base = out[out["Type"] == "Baseline"]["Total cost ($)"].min()
        best_ours = out[out["Type"] == "Our policy"]["Total cost ($)"].min()
        improvement = 1 - best_ours / best_base
        st.markdown('<div class="section-label">Backtest result</div>', unsafe_allow_html=True)
        k1, k2, k3 = st.columns(3)
        k1.metric("Best baseline total cost", f"${best_base:,.0f}")
        k2.metric("Best of our policies", f"${best_ours:,.0f}")
        k3.metric("Ours is lower by", f"{improvement:.1%}")
        st.markdown(
            f'<div class="decision-card"><strong>Result:</strong> For this order rule and selected '
            f'ABC classes, the best proposed policy costs <strong>{improvement:.1%} less</strong> '
            f'than the best baseline scenario.</div>',
            unsafe_allow_html=True,
        )

        fig = px.scatter(
            out, x="Stock value ($)", y="Fill rate", color="Type", text="Policy",
            color_discrete_map={"Our policy": "#2867e8", "Baseline": "#98a2b3"},
        )
        fig.update_traces(
            textposition="top center",
            marker=dict(size=12, line=dict(width=2, color="white")),
            hovertemplate="<b>%{text}</b><br>Stock: $%{x:,.0f}<br>Fill rate: %{y:.1%}<extra></extra>",
        )
        fig.update_layout(
            title=None,
            height=390,
            margin=dict(l=20, r=20, t=18, b=20),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="DM Sans, sans-serif", color="#667085"),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
            hoverlabel=dict(bgcolor="#132238", font_color="white"),
        )
        fig.update_xaxes(title="Average stock value", gridcolor="#edf0f5", zeroline=False)
        fig.update_yaxes(title="Fill rate", tickformat=".0%", gridcolor="#edf0f5", zeroline=False)
        st.markdown('<div class="section-label">Service vs stock efficiency</div>', unsafe_allow_html=True)
        st.plotly_chart(fig, use_container_width=True)

        show = out.set_index("Policy").drop(columns="Type")
        st.markdown('<div class="section-label">Detailed cost comparison</div>', unsafe_allow_html=True)
        st.dataframe(
            show.style.format({
                "Fill rate": "{:.3f}", "Stock value ($)": "{:,.0f}",
                "Holding ($)": "{:,.0f}", "Ordering ($)": "{:,.0f}",
                "Lost margin ($)": "{:,.0f}", "Total cost ($)": "{:,.0f}",
            }),
            use_container_width=True,
        )
        st.caption(
            "Backtest on the last 224 days, 7-day delivery, lost sales not backordered. "
            "Compare policies within one order rule, not across rules."
        )