import streamlit as st
import pandas as pd
import ccxt
import json
import os
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# 设置网页宽屏显示
st.set_page_config(page_title="AI Quant Lab", page_icon="📈", layout="wide")

# ================= 左侧侧边栏导航 =================
st.sidebar.title("🧭 导航菜单")
st.sidebar.markdown("欢迎使用 AI Quant Lab")
page = st.sidebar.radio("请选择页面", ["📊 机器人实盘监控", "📈 行情与历史回测"])

# =================================================
# 页面一：机器人实盘监控
# =================================================
if page == "📊 机器人实盘监控":
    st.title("📊 机器人实盘监控")
    st.info("💡 数据由后台 `bot.py` 机器人实时更新。")

    # 读取账本
    try:
        with open("account.json", "r") as f:
            account = json.load(f)
    except Exception as e:
        st.error(f"读取账本失败：{e}")
        st.stop()

    # 获取实时价格
    @st.cache_data(ttl=30)
    def get_latest_price():
        exchange = ccxt.okx()
        return exchange.fetch_ticker('BTC/USDT')['last']

    try:
        current_price = get_latest_price()
    except:
        current_price = 0

    balance = account.get("balance", 10000.0)
    position = account.get("position", 0.0)
    peak_equity = account.get("peak_equity", 10000.0)
    trade_logs = account.get("trade_logs", [])

    total_equity = balance + (position * current_price) if current_price > 0 else balance
    current_drawdown = (peak_equity - total_equity) / peak_equity * 100 if peak_equity > 0 else 0

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("可用资金 (USDT)", f"${balance:,.2f}")
    col2.metric("持仓数量 (BTC)", f"{position:.4f}")
    col3.metric("总资产估值", f"${total_equity:,.2f}")
    col4.metric("当前回撤", f"{current_drawdown:.2f}%")

    st.divider()
    st.subheader("📜 机器人交易历史记录")
    if trade_logs:
        for log in reversed(trade_logs):
            st.write(log)
    else:
        st.write("机器人暂无交易记录，正在耐心等待信号...")

    if st.button("🔄 刷新获取机器人最新状态"):
        st.cache_data.clear()
        st.rerun()


# =================================================
# 页面二：行情与历史回测
# =================================================
elif page == "📈 行情与历史回测":
    st.title("📈 行情与历史回测")
    
    symbol = st.selectbox("选择币种", ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"])
    filename = f"{symbol.replace('/', '_')}_5m.parquet"
    DATA_FILE = f"data/raw/{filename}"

    if not os.path.exists(DATA_FILE):
        st.warning(f"找不到 {symbol} 的历史数据文件，请先运行抓取脚本。")
        st.stop()

    df = pd.read_parquet(DATA_FILE)
    
    # 计算指标
    df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
    df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi_14'] = 100 - (100 / (1 + rs))

    # 生成信号
    df['signal'] = 0
    df.loc[(df['ema_20'] > df['ema_50']) & (df['ema_20'].shift(1) <= df['ema_50'].shift(1)) & (df['rsi_14'] < 70), 'signal'] = 1
    df.loc[(df['ema_20'] < df['ema_50']) & (df['ema_20'].shift(1) >= df['ema_50'].shift(1)) & (df['rsi_14'] > 30), 'signal'] = -1

    # 简易回测资金曲线
    initial_capital = 10000.0
    balance = initial_capital
    position = 0.0
    fee_rate = 0.001
    equity_curve = []

    for index, row in df.iterrows():
        if row['signal'] == 1 and position == 0:
            position = (balance * (1 - fee_rate)) / row['close']
            balance = 0
        elif row['signal'] == -1 and position > 0:
            balance = position * row['close'] * (1 - fee_rate)
            position = 0
        equity_curve.append(balance + (position * row['close']))

    df['equity'] = equity_curve
    final_equity = balance if position == 0 else position * df['close'].iloc[-1]
    
    buy_signals = df[df['signal'] == 1]
    sell_signals = df[df['signal'] == -1]

    st.subheader(f"📊 {symbol} 回测结果 (初始 $10,000)")
    col1, col2, col3 = st.columns(3)
    col1.metric("最终总资产", f"${final_equity:,.2f}", delta=f"{(final_equity-initial_capital)/initial_capital*100:.2f}%")
    col2.metric("买入次数", len(buy_signals))
    col3.metric("卖出次数", len(sell_signals))

    # 画图
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.7, 0.3])
    fig.add_trace(go.Candlestick(x=df['timestamp'], open=df['open'], high=df['high'], low=df['low'], close=df['close'], increasing_line_color='red', decreasing_line_color='green', name='K线'), row=1, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['ema_20'], mode='lines', name='EMA 20', line=dict(color='orange', width=1)), row=1, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['ema_50'], mode='lines', name='EMA 50', line=dict(color='blue', width=1)), row=1, col=1)
    fig.add_trace(go.Scatter(x=buy_signals['timestamp'], y=buy_signals['low'] * 0.998, mode='markers', name='买入', marker=dict(symbol='triangle-up', color='lime', size=12)), row=1, col=1)
    fig.add_trace(go.Scatter(x=sell_signals['timestamp'], y=sell_signals['high'] * 1.002, mode='markers', name='卖出', marker=dict(symbol='triangle-down', color='red', size=12)), row=1, col=1)
    fig.add_trace(go.Scatter(x=df['timestamp'], y=df['equity'], mode='lines', name='资金曲线', line=dict(color='cyan', width=2)), row=2, col=1)

    fig.update_layout(xaxis_rangeslider_visible=False, height=600, margin=dict(l=10, r=10, t=10, b=10))
    fig.update_xaxes(showticklabels=False, row=1, col=1)
    st.plotly_chart(fig, use_container_width=True)