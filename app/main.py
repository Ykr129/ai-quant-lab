import streamlit as st
import pandas as pd
import ccxt
import json
import os
import plotly.graph_objects as go
from plotly.subplots import make_subplots

st.set_page_config(page_title="AI Quant Lab", page_icon="📈", layout="wide")

st.sidebar.title("🧭 导航菜单")
page = st.sidebar.radio("请选择页面", ["📊 五币机器人监控", "📈 行情与历史回测"])

# ================= 页面一：五币机器人监控 =================
if page == "📊 五币机器人监控":
    st.title("📊 五币实盘监控")
    st.info("💡 数据由后台 `bot.py` 机器人实时更新。")

    try:
        with open("account.json", "r") as f:
            account_data = json.load(f)
    except Exception as e:
        st.error(f"读取账本失败：{e}")
        st.stop()

    symbols = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"]

    @st.cache_data(ttl=30)
    def get_all_prices():
        exchange = ccxt.okx()
        prices = {}
        for sym in symbols:
            try:
                prices[sym] = exchange.fetch_ticker(sym)['last']
            except:
                prices[sym] = 0
        return prices

    prices = get_all_prices()

    # 计算全局总资产
    total_all = 0
    for sym in symbols:
        if sym in account_data:
            eq = account_data[sym]["balance"] + (account_data[sym]["position"] * prices.get(sym, 0))
            total_all += eq

    st.metric("🌐 全局总资产估值 (5个独立账户合计)", f"${total_all:,.2f}")

    # 用标签页展示每个币的详情
    tabs = st.tabs(symbols)
    for i, sym in enumerate(symbols):
        with tabs[i]:
            if sym not in account_data:
                st.warning("该币种暂无账本记录")
                continue
            
            data = account_data[sym]
            current_price = prices.get(sym, 0)
            balance = data.get("balance", 0)
            position = data.get("position", 0)
            peak_equity = data.get("peak_equity", 10000)
            logs = data.get("trade_logs", [])

            total_equity = balance + (position * current_price) if current_price > 0 else balance
            drawdown = (peak_equity - total_equity) / peak_equity * 100 if peak_equity > 0 else 0

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("可用资金 (USDT)", f"${balance:,.2f}")
            col2.metric(f"持仓 ({sym.split('/')[0]})", f"{position:.4f}")
            col3.metric("总资产估值", f"${total_equity:,.2f}")
            col4.metric("当前回撤", f"{drawdown:.2f}%")

            st.write("**交易历史记录：**")
            if logs:
                for log in reversed(logs):
                    st.write(log)
            else:
                st.write("暂无交易记录。")

# ================= 页面二：行情与回测 =================
elif page == "📈 行情与历史回测":
    st.title("📈 行情与历史回测")
    
    symbol = st.selectbox("选择币种", ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"])
    filename = f"{symbol.replace('/', '_')}_5m.parquet"
    DATA_FILE = f"data/raw/{filename}"

    if not os.path.exists(DATA_FILE):
        st.warning(f"找不到 {symbol} 的历史数据文件，请先运行抓取脚本。")
        st.stop()

    df = pd.read_parquet(DATA_FILE)
    df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
    df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()
    delta = df['close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['rsi_14'] = 100 - (100 / (1 + rs))

    df['signal'] = 0
    df.loc[(df['ema_20'] > df['ema_50']) & (df['ema_20'].shift(1) <= df['ema_50'].shift(1)) & (df['rsi_14'] < 70), 'signal'] = 1
    df.loc[(df['ema_20'] < df['ema_50']) & (df['ema_20'].shift(1) >= df['ema_50'].shift(1)) & (df['rsi_14'] > 30), 'signal'] = -1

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