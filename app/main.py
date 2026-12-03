import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import os

# 设置网页配置
st.set_page_config(page_title="AI Quant Lab", page_icon="📈", layout="wide")

st.title("📈 AI Quant Lab - 行情看板")
st.markdown("当前数据源：**OKX** | 阶段：**第一阶段**")

# 1. 添加下拉菜单选择币种
symbol = st.selectbox(
    "选择币种",
    ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"]
)

# 2. 根据选择拼出文件名
filename = f"{symbol.replace('/', '_')}_5m.parquet"
DATA_FILE = f"data/raw/{filename}"

# 检查文件是否存在
if not os.path.exists(DATA_FILE):
    st.error(f"找不到数据文件：{DATA_FILE}。请确认是否已下载该币种数据。")
else:
    # 读取数据
    df = pd.read_parquet(DATA_FILE)
    
    # 顶部指标卡
    latest_close = df['close'].iloc[-1]
    latest_time = df['timestamp'].iloc[-1]
    
    col1, col2 = st.columns(2)
    col1.metric(label=f"{symbol} 最新收盘价", value=f"${latest_close:,.2f}")
    col2.metric(label="最新数据时间 (UTC)", value=str(latest_time))

    # 画 K 线图
    st.subheader(f"{symbol} K 线走势图 (5m)")
    
    fig = go.Figure(data=[go.Candlestick(
        x=df['timestamp'],
        open=df['open'], high=df['high'],
        low=df['low'], close=df['close'],
        increasing_line_color='red', decreasing_line_color='green'
    )])
    
    fig.update_layout(
        xaxis_rangeslider_visible=False,
        height=500,
        margin=dict(l=10, r=10, t=10, b=10)
    )
    st.plotly_chart(fig, use_container_width=True)

    # 展示原始数据表格
    st.subheader(f"{symbol} 最新 10 条 K 线数据")
    st.dataframe(df.tail(10), use_container_width=True)