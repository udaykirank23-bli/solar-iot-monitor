import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import os
import json
import boto3
from dotenv import load_dotenv

load_dotenv()

st.set_page_config(
    page_title="SolarSense | Fault Monitor",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@400;600;800&display=swap');
html, body, [class*="css"] {
    font-family: 'Syne', sans-serif;
    background-color: #0a0f1e;
    color: #e2e8f0;
}
.main { background-color: #0a0f1e; }
.stApp { background-color: #0a0f1e; }
section[data-testid="stSidebar"] {
    background-color: #0d1424;
    border-right: 1px solid #1e2d4a;
}
[data-testid="metric-container"] {
    background: linear-gradient(135deg, #0d1a2e 0%, #112240 100%);
    border: 1px solid #1e3a5f;
    border-radius: 12px;
    padding: 16px;
    box-shadow: 0 4px 24px rgba(0,0,0,0.3);
}
[data-testid="stMetricValue"] {
    font-family: 'Space Mono', monospace !important;
    font-size: 2rem !important;
    color: #38bdf8 !important;
}
[data-testid="stMetricLabel"] {
    color: #64748b !important;
    font-size: 0.75rem !important;
    text-transform: uppercase;
    letter-spacing: 0.1em;
}
h1 { font-family: 'Syne', sans-serif !important; font-weight: 800 !important; color: #f1f5f9 !important; }
h2, h3 { font-family: 'Syne', sans-serif !important; color: #cbd5e1 !important; }
hr { border-color: #1e2d4a !important; }
</style>
""", unsafe_allow_html=True)

# ─── Load Data ────────────────────────────────────────────────────────────────
@st.cache_data(ttl=300)
def load_data_from_dynamodb():
    try:
        dynamodb = boto3.resource(
            'dynamodb',
            region_name='ap-south-1',
            aws_access_key_id=os.getenv('AWS_ACCESS_KEY_ID'),
            aws_secret_access_key=os.getenv('AWS_SECRET_ACCESS_KEY')
        )
        table = dynamodb.Table('growatt_telemetry')
        response = table.scan()
        items = response['Items']
        while 'LastEvaluatedKey' in response:
            response = table.scan(ExclusiveStartKey=response['LastEvaluatedKey'])
            items.extend(response['Items'])

        # Extract from payload if nested
        # Extract from payload - it's a dict not a string
        extracted = []
        for item in items:
            if 'payload' in item:
                payload = item['payload']
                # Convert Decimal to float for all values
                cleaned = {k: float(v) if hasattr(v, 'is_nan') else v for k, v in payload.items()}
                extracted.append(cleaned)
            else:
                 extracted.append(item)

        df = pd.DataFrame(extracted)
        if len(df) == 0:
            raise Exception("No data in DynamoDB")

        df['Time'] = pd.to_datetime(df['timestamp'])
        df['Power_W'] = pd.to_numeric(df['power_w'], errors='coerce')
        df['V_MPPT1'] = pd.to_numeric(df['v_mppt1'], errors='coerce')
        df['V_MPPT2'] = pd.to_numeric(df['v_mppt2'], errors='coerce')
        df['V_imbalance_12'] = pd.to_numeric(df['v_imbalance'], errors='coerce')
        df['I_imbalance_12'] = pd.to_numeric(df['i_imbalance'], errors='coerce')
        df['Temperature'] = pd.to_numeric(df['temperature'], errors='coerce')
        df['ANOMALY'] = pd.to_numeric(df['anomaly'], errors='coerce')
        df['FAULT_TYPE'] = df['fault_type'].astype(str)
        df = df.sort_values('Time')
        return df, "🟢 AWS DynamoDB Live"

    except Exception as e:
        df = pd.read_csv('data/real_processed_data.csv')
        df['Time'] = pd.to_datetime(df['Time'])
        return df, f"🟡 Local CSV (DynamoDB error: {str(e)[:50]})"

df, data_source = load_data_from_dynamodb()

# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚡ SolarSense")
    st.markdown("**Fault Detection System**")
    st.markdown("---")
    st.markdown("**Inverter**")
    st.code("5025KMTV256W0044", language=None)
    st.markdown("**Plant**")
    st.markdown("25kWp GK Ramaiah")
    st.markdown("**Location**")
    st.markdown("Andhra Pradesh, India")
    st.markdown("**Strings**")
    st.markdown("MPPT 1 & MPPT 2 Active")
    st.markdown("---")

    if st.button("🔄 Refresh Data"):
        st.cache_data.clear()
        st.rerun()

    st.markdown("**Data Source**")
    st.markdown(data_source)
    st.markdown(f"**{len(df):,}** records loaded")
    st.markdown("---")

    min_date = df['Time'].min().date()
    max_date = df['Time'].max().date()
    date_range = st.date_input("Filter by Date",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date)

    fault_filter = st.multiselect(
        "Fault Types",
        options=['String 1 Fault', 'String 2 Fault', 'Inverter Fault'],
        default=['String 1 Fault', 'String 2 Fault', 'Inverter Fault']
    )

# ─── Filter ───────────────────────────────────────────────────────────────────
if len(date_range) == 2:
    df_filtered = df[(df['Time'].dt.date >= date_range[0]) &
                     (df['Time'].dt.date <= date_range[1])]
else:
    df_filtered = df.copy()

# ─── Header ───────────────────────────────────────────────────────────────────
st.markdown("# ⚡ SolarSense Fault Monitor")
st.markdown(f"Live string-level fault detection | Growatt `5025KMTV256W0044` | `{len(df_filtered):,}` readings")
st.markdown("---")

# ─── KPIs ─────────────────────────────────────────────────────────────────────
total = len(df_filtered)
faults = len(df_filtered[df_filtered['ANOMALY'] == -1])
normal = len(df_filtered[df_filtered['ANOMALY'] == 1])
str1 = len(df_filtered[df_filtered['FAULT_TYPE'] == 'String 1 Fault'])
str2 = len(df_filtered[df_filtered['FAULT_TYPE'] == 'String 2 Fault'])
inv_fault = len(df_filtered[df_filtered['FAULT_TYPE'] == 'Inverter Fault'])
fault_rate = faults / total * 100 if total > 0 else 0
max_power = df_filtered['Power_W'].max()

col1, col2, col3, col4, col5, col6 = st.columns(6)
col1.metric("Total Readings", f"{total:,}")
col2.metric("Fault Rate", f"{fault_rate:.1f}%", delta=f"{faults} faults", delta_color="inverse")
col3.metric("String 1 Faults", f"{str1}", delta="MPPT 1")
col4.metric("String 2 Faults", f"{str2}", delta="MPPT 2")
col5.metric("Inverter Faults", f"{inv_fault}")
col6.metric("Peak Power", f"{max_power/1000:.1f} kW")

st.markdown("---")

# ─── String Health ────────────────────────────────────────────────────────────
st.markdown("### 🔌 Live String Health Status")
col1, col2, col3 = st.columns(3)

with col1:
    str1_health = 100 - (str1 / total * 100)
    color1 = "#22c55e" if str1_health > 95 else "#f59e0b" if str1_health > 90 else "#ef4444"
    st.markdown(f"""
    <div style="background:linear-gradient(135deg,#0d1a2e,#112240);
                border:1px solid {color1};border-radius:12px;padding:20px;text-align:center;">
        <div style="font-size:2.5rem;">{'🟢' if str1_health > 95 else '🟡' if str1_health > 90 else '🔴'}</div>
        <div style="font-family:'Space Mono',monospace;font-size:1.8rem;color:{color1};font-weight:700;">
            {str1_health:.1f}%</div>
        <div style="color:#64748b;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.1em;">
            String 1 Health</div>
        <div style="color:#94a3b8;font-size:0.85rem;margin-top:8px;">MPPT 1 | {str1} faults</div>
    </div>""", unsafe_allow_html=True)

with col2:
    str2_health = 100 - (str2 / total * 100)
    color2 = "#22c55e" if str2_health > 95 else "#f59e0b" if str2_health > 90 else "#ef4444"
    st.markdown(f"""
    <div style="background:linear-gradient(135deg,#0d1a2e,#112240);
                border:1px solid {color2};border-radius:12px;padding:20px;text-align:center;">
        <div style="font-size:2.5rem;">{'🟢' if str2_health > 95 else '🟡' if str2_health > 90 else '🔴'}</div>
        <div style="font-family:'Space Mono',monospace;font-size:1.8rem;color:{color2};font-weight:700;">
            {str2_health:.1f}%</div>
        <div style="color:#64748b;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.1em;">
            String 2 Health</div>
        <div style="color:#94a3b8;font-size:0.85rem;margin-top:8px;">MPPT 2 | {str2} faults</div>
    </div>""", unsafe_allow_html=True)

with col3:
    inv_health = 100 - (inv_fault / total * 100)
    color3 = "#22c55e" if inv_health > 95 else "#f59e0b" if inv_health > 90 else "#ef4444"
    st.markdown(f"""
    <div style="background:linear-gradient(135deg,#0d1a2e,#112240);
                border:1px solid {color3};border-radius:12px;padding:20px;text-align:center;">
        <div style="font-size:2.5rem;">{'🟢' if inv_health > 95 else '🟡' if inv_health > 90 else '🔴'}</div>
        <div style="font-family:'Space Mono',monospace;font-size:1.8rem;color:{color3};font-weight:700;">
            {inv_health:.1f}%</div>
        <div style="color:#64748b;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.1em;">
            Inverter Health</div>
        <div style="color:#94a3b8;font-size:0.85rem;margin-top:8px;">General | {inv_fault} faults</div>
    </div>""", unsafe_allow_html=True)

st.markdown("---")

# ─── Charts ───────────────────────────────────────────────────────────────────
plt.style.use('dark_background')
col1, col2 = st.columns([2, 1])

with col1:
    st.markdown("### ⚡ Power Output with Fault Overlay")
    fig, ax = plt.subplots(figsize=(10, 4))
    fig.patch.set_facecolor('#0d1424')
    ax.set_facecolor('#0a0f1e')
    normal_data = df_filtered[df_filtered['ANOMALY'] == 1]
    fault_data = df_filtered[df_filtered['ANOMALY'] == -1]
    ax.scatter(normal_data['Time'], normal_data['Power_W'], c='#38bdf8', s=1, alpha=0.4, label='Normal')
    ax.scatter(fault_data['Time'], fault_data['Power_W'], c='#ef4444', s=3, alpha=0.8, label='Fault', zorder=5)
    ax.set_xlabel("Date", color='#64748b')
    ax.set_ylabel("Power (W)", color='#64748b')
    ax.tick_params(colors='#64748b')
    ax.spines['bottom'].set_color('#1e2d4a')
    ax.spines['left'].set_color('#1e2d4a')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.legend(facecolor='#0d1424', edgecolor='#1e2d4a', labelcolor='#94a3b8')
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
    plt.xticks(rotation=30)
    st.pyplot(fig)

with col2:
    st.markdown("### 📊 Fault Distribution")
    fig2, ax2 = plt.subplots(figsize=(4, 4))
    fig2.patch.set_facecolor('#0d1424')
    ax2.set_facecolor('#0a0f1e')
    fault_only = df_filtered[df_filtered['ANOMALY'] == -1]['FAULT_TYPE'].value_counts()
    if len(fault_only) > 0:
        colors_pie = ['#ef4444', '#f59e0b', '#8b5cf6']
        wedges, texts, autotexts = ax2.pie(
            fault_only.values, labels=fault_only.index,
            colors=colors_pie[:len(fault_only)],
            autopct='%1.0f%%', textprops={'color': '#94a3b8', 'fontsize': 9})
        for at in autotexts:
            at.set_color('white')
            at.set_fontsize(9)
    st.pyplot(fig2)

st.markdown("---")

# ─── String Voltage Comparison ────────────────────────────────────────────────
st.markdown("### 🔍 String Voltage Comparison (MPPT1 vs MPPT2)")
fig3, axes = plt.subplots(2, 1, figsize=(12, 6))
fig3.patch.set_facecolor('#0d1424')
for ax in axes:
    ax.set_facecolor('#0a0f1e')
    ax.spines['bottom'].set_color('#1e2d4a')
    ax.spines['left'].set_color('#1e2d4a')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.tick_params(colors='#64748b')

axes[0].plot(df_filtered['Time'], df_filtered['V_MPPT1'], color='#38bdf8', linewidth=0.5, alpha=0.8, label='MPPT 1 (String 1)')
axes[0].plot(df_filtered['Time'], df_filtered['V_MPPT2'], color='#f59e0b', linewidth=0.5, alpha=0.8, label='MPPT 2 (String 2)')
axes[0].set_ylabel("Voltage (V)", color='#64748b')
axes[0].legend(facecolor='#0d1424', edgecolor='#1e2d4a', labelcolor='#94a3b8')
axes[0].set_title("String Voltages", color='#94a3b8')

axes[1].fill_between(df_filtered['Time'], df_filtered['V_imbalance_12'], color='#ef4444', alpha=0.3)
axes[1].plot(df_filtered['Time'], df_filtered['V_imbalance_12'], color='#ef4444', linewidth=0.8)
axes[1].axhline(y=50, color='#f59e0b', linestyle='--', linewidth=1, label='Fault threshold (50V)')
axes[1].set_ylabel("Imbalance (V)", color='#64748b')
axes[1].set_xlabel("Date", color='#64748b')
axes[1].legend(facecolor='#0d1424', edgecolor='#1e2d4a', labelcolor='#94a3b8')
axes[1].set_title("Voltage Imbalance between Strings", color='#94a3b8')
plt.tight_layout()
st.pyplot(fig3)

st.markdown("---")

# ─── Fault Records ────────────────────────────────────────────────────────────
st.markdown("### 🚨 Recent Fault Events")
faults_df = df_filtered[df_filtered['FAULT_TYPE'].isin(fault_filter)]
faults_df = faults_df[faults_df['FAULT_TYPE'] != 'No Fault']

if len(faults_df) > 0:
    display_df = faults_df[['Time', 'Power_W', 'V_MPPT1', 'V_MPPT2',
                             'V_imbalance_12', 'I_imbalance_12', 'FAULT_TYPE']].copy()
    display_df.columns = ['Timestamp', 'Power (W)', 'V String1 (V)', 'V String2 (V)',
                          'V Imbalance (V)', 'I Imbalance (A)', 'Fault Type']
    display_df = display_df.sort_values('Timestamp', ascending=False).head(50)
    st.dataframe(display_df, use_container_width=True, height=400)
else:
    st.success("No faults in selected range!")

st.markdown("---")
st.markdown(
    "<div style='text-align:center;color:#334155;font-family:Space Mono,monospace;font-size:11px;'>"
    "SolarSense v2.0 | Live from AWS DynamoDB | Built by Uday Kiran Kummari"
    "</div>", unsafe_allow_html=True)