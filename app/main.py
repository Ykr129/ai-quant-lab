import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os

st.set_page_config(page_title="AI Quant Lab", page_icon="📈", layout="wide")
st.title("📈 AI Quant Lab - 行情看板")

symbol = st.selectbox("选择币种", ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"])
filename = f"{symbol.replace('/', '_')}_5m.parquet"
DATA_FILE = f"data/raw/{filename}"

if os.path.exists(DATA_FILE):
    df = pd.read_parquet(DATA_FILE)
    
    # 计算 EMA 20
    df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
    
    # 计算 RSI 14
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi_14'] = 100 - (100 / (1 + rs))

    col1, col2 = st.columns(2)
    col1.metric(label=f"{symbol} 最新收盘价", value=f"${df['close'].iloc[-1]:,.2f}")
    col2.metric(label="最新数据时间 (UTC)", value=str(df['timestamp'].iloc[-1]))

    # 创建上下两个图表 (上面K线，下面RSI)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.7, 0.3])

    # 1. 上面画 K 线
    fig.add_trace(go.Candlestick(
        x=df['timestamp'], open=df['open'], high=df['high'],
        low=df['low'], close=df['close'],
        increasing_line_color='red', decreasing_line_color='green',
        name='K线'
    ), row=1, col=1)

    # 2. 上面画 EMA 20
    fig.add_trace(go.Scatter(
        x=df['timestamp'], y=df['ema_20'], mode='lines', name='EMA 20',
        line=dict(color='orange', width=2)
    ), row=1, col=1)

    # 3. 下面画 RSI 14
    fig.add_trace(go.Scatter(
        x=df['timestamp'], y=df['rsi_14'], mode='lines', name='RSI 14',
        line=dict(color='purple', width=2)
    ), row=2, col=1)

    # 4. 画超买(70)和超卖(30)的警戒线
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=2, col=1)

    fig.update_layout(
        xaxis_rangeslider_visible=False,
        height=600,
        margin=dict(l=10, r=10, t=10, b=10)
    )
    # 隐藏上方图表的 X 轴时间，保持干净
    fig.update_xaxes(showticklabels=False, row=1, col=1)

    st.plotly_chart(fig, use_container_width=True)
else:
    st.error("找不到数据文件，请先运行抓取脚本。")