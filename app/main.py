import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import os

st.set_page_config(page_title="AI Quant Lab", page_icon="📈", layout="wide")
st.title("📈 AI Quant Lab - 简单回测面板")

symbol = st.selectbox("选择币种", ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"])
filename = f"{symbol.replace('/', '_')}_5m.parquet"
DATA_FILE = f"data/raw/{filename}"

if os.path.exists(DATA_FILE):
    df = pd.read_parquet(DATA_FILE)
    
    # 1. 计算指标
    df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
    df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()
    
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

    # 2. 生成信号
    df['signal'] = 0
    df.loc[(df['ema_20'] > df['ema_50']) & (df['ema_20'].shift(1) <= df['ema_50'].shift(1)) & (df['rsi_14'] < 70), 'signal'] = 1
    df.loc[(df['ema_20'] < df['ema_50']) & (df['ema_20'].shift(1) >= df['ema_50'].shift(1)) & (df['rsi_14'] > 30), 'signal'] = -1

    # 3. 【新增】极简回测引擎计算
    initial_capital = 10000.0 # 初始资金 10000 USDT
    balance = initial_capital
    position = 0.0
    fee_rate = 0.001 # 千分之一手续费

    for index, row in df.iterrows():
        # 出现买入信号且空仓
        if row['signal'] == 1 and position == 0:
            position = (balance * (1 - fee_rate)) / row['close']
            balance = 0
        # 出现卖出信号且持仓
        elif row['signal'] == -1 and position > 0:
            balance = position * row['close'] * (1 - fee_rate)
            position = 0

    # 如果最后还持仓，按最后一根K线价格平仓计算总资产
    if position > 0:
        final_equity = position * df['close'].iloc[-1]
    else:
        final_equity = balance

    total_return = (final_equity - initial_capital) / initial_capital * 100
    buy_signals = df[df['signal'] == 1]
    sell_signals = df[df['signal'] == -1]

    # 4. 顶部数据展示区
    st.subheader("📊 回测结果 (初始资金 $10,000)")
    col1, col2, col3 = st.columns(3)
    col1.metric(label="最终总资产", value=f"${final_equity:,.2f}", delta=f"{total_return:.2f}%")
    col2.metric(label="买入次数", value=len(buy_signals))
    col3.metric(label="卖出次数", value=len(sell_signals))
    
    st.divider() # 分割线

    # 5. 画图
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.5, 0.25, 0.25])

    fig.add_trace(go.Candlestick(x=df['timestamp'], open=df['open'], high=df['high'], low=df['low'], close=df['close'], increasing_line_color='red', decreasing_line_color='green', name='K线'), row=1, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['ema_20'], mode='lines', name='EMA 20', line=dict(color='orange', width=1)), row=1, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['ema_50'], mode='lines', name='EMA 50', line=dict(color='blue', width=1)), row=1, col=1)

    fig.add_trace(go.Scatter(x=buy_signals['timestamp'], y=buy_signals['low'] * 0.998, mode='markers', name='买入', marker=dict(symbol='triangle-up', color='lime', size=12, line=dict(color='black', width=1))), row=1, col=1)
    fig.add_trace(go.Scatter(x=sell_signals['timestamp'], y=sell_signals['high'] * 1.002, mode='markers', name='卖出', marker=dict(symbol='triangle-down', color='red', size=12, line=dict(color='black', width=1))), row=1, col=1)

    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['rsi_14'], mode='lines', name='RSI 14', line=dict(color='purple', width=1)), row=2, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=2, col=1)

    colors = ['red' if val > 0 else 'green' for val in df['macd_hist']]
    fig.add_trace(go.Bar(x=df['timestamp'], y=df['macd_hist'], name='MACD 柱', marker_color=colors), row=3, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['macd_dif'], mode='lines', name='DIF', line=dict(color='blue', width=1)), row=3, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['macd_dea'], mode='lines', name='DEA', line=dict(color='orange', width=1)), row=3, col=1)

    fig.update_layout(xaxis_rangeslider_visible=False, height=800, margin=dict(l=10, r=10, t=10, b=10))
    fig.update_xaxes(showticklabels=False, row=1, col=1)
    fig.update_xaxes(showticklabels=False, row=2, col=1)

    st.plotly_chart(fig, use_container_width=True)
else:
    st.error("找不到数据文件，请先运行抓取脚本。")