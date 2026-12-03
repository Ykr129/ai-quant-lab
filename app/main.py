import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os

st.set_page_config(page_title="AI Quant Lab", page_icon="📈", layout="wide")
st.title("📈 AI Quant Lab - 策略信号图")

symbol = st.selectbox("选择币种", ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"])
filename = f"{symbol.replace('/', '_')}_5m.parquet"
DATA_FILE = f"data/raw/{filename}"

if os.path.exists(DATA_FILE):
    df = pd.read_parquet(DATA_FILE)
    
    # 1. 计算指标
    df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
    df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean() # 新增 EMA 50
    
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi_14'] = 100 - (100 / (1 + rs))

    exp1 = df['close'].ewm(span=12, adjust=False).mean()
    exp2 = df['close'].ewm(span=26, adjust=False).mean()
    df['macd_dif'] = exp1 - exp2
    df['macd_dea'] = df['macd_dif'].ewm(span=9, adjust=False).mean()
    df['macd_hist'] = 2 * (df['macd_dif'] - df['macd_dea'])

    # ================= 核心：策略逻辑 =================
    # 买入信号：20均线上穿50均线（金叉），且 RSI 不超买 (< 70)
    # 卖出信号：20均线下穿50均线（死叉），且 RSI 不超卖 (> 30)
    df['signal'] = 0
    df.loc[(df['ema_20'] > df['ema_50']) & (df['ema_20'].shift(1) <= df['ema_50'].shift(1)) & (df['rsi_14'] < 70), 'signal'] = 1  # 1为买入
    df.loc[(df['ema_20'] < df['ema_50']) & (df['ema_20'].shift(1) >= df['ema_50'].shift(1)) & (df['rsi_14'] > 30), 'signal'] = -1 # -1为卖出

    # 提取具体的买卖点坐标，用于在图表上画箭头
    buy_signals = df[df['signal'] == 1]
    sell_signals = df[df['signal'] == -1]
    # ==================================================

    col1, col2 = st.columns(2)
    col1.metric(label=f"{symbol} 最新收盘价", value=f"${df['close'].iloc[-1]:,.2f}")
    col2.metric(label="最新数据时间 (UTC)", value=str(df['timestamp'].iloc[-1]))

    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.5, 0.25, 0.25])

    # 第 1 层：K线 和 均线
    fig.add_trace(go.Candlestick(
        x=df['timestamp'], open=df['open'], high=df['high'],
        low=df['low'], close=df['close'],
        increasing_line_color='red', decreasing_line_color='green', name='K线'
    ), row=1, col=1)

    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['ema_20'], mode='lines', name='EMA 20', line=dict(color='orange', width=1)), row=1, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['ema_50'], mode='lines', name='EMA 50', line=dict(color='blue', width=1)), row=1, col=1)

    # 在 K 线图上画出买卖箭头
    fig.add_trace(go.Scatter(
        x=buy_signals['timestamp'], y=buy_signals['low'] * 0.998, # 放在K线低点下方一点
        mode='markers', name='买入信号',
        marker=dict(symbol='triangle-up', color='lime', size=12, line=dict(color='black', width=1))
    ), row=1, col=1)

    fig.add_trace(go.Scatter(
        x=sell_signals['timestamp'], y=sell_signals['high'] * 1.002, # 放在K线高点上方一点
        mode='markers', name='卖出信号',
        marker=dict(symbol='triangle-down', color='red', size=12, line=dict(color='black', width=1))
    ), row=1, col=1)

    # 第 2 层：RSI
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['rsi_14'], mode='lines', name='RSI 14', line=dict(color='purple', width=1)), row=2, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=2, col=1)

    # 第 3 层：MACD
    colors = ['red' if val > 0 else 'green' for val in df['macd_hist']]
    fig.add_trace(go.Bar(x=df['timestamp'], y=df['macd_hist'], name='MACD 柱', marker_color=colors), row=3, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['macd_dif'], mode='lines', name='DIF', line=dict(color='blue', width=1)), row=3, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['macd_dea'], mode='lines', name='DEA', line=dict(color='orange', width=1)), row=3, col=1)

    fig.update_layout(
        xaxis_rangeslider_visible=False,
        height=800,
        margin=dict(l=10, r=10, t=10, b=10)
    )
    fig.update_xaxes(showticklabels=False, row=1, col=1)
    fig.update_xaxes(showticklabels=False, row=2, col=1)

    st.plotly_chart(fig, use_container_width=True)
else:
    st.error("找不到数据文件，请先运行抓取脚本。")