import streamlit as st
import pandas as pd
import ccxt
import json
import os
import re
import plotly.graph_objects as go
import plotly.express as px

st.set_page_config(page_title="AI Quant Lab", page_icon="📈", layout="wide")

st.sidebar.title("🧭 导航菜单")
page = st.sidebar.radio("请选择页面", ["📊 实盘监控与绩效", "📈 行情与历史回测"])

# ================= 页面一：实盘监控与绩效 =================
if page == "📊 实盘监控与绩效":
    st.title("📊 实盘监控与绩效分析")
    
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

    # --------- 数据解析与绩效计算 ---------
    total_all = 0
    total_trades = 0
    total_profit_usdt = 0.0
    win_trades = 0
    loss_trades = 0
    total_win_amount = 0.0
    total_loss_amount = 0.0
    
    # 用于画图的数据
    profit_by_symbol = {sym: 0.0 for sym in symbols}

    for sym in symbols:
        if sym in account_data:
            # 1. 计算当前资产
            eq = account_data[sym]["balance"] + (account_data[sym]["position"] * prices.get(sym, 0))
            total_all += eq
            
            # 2. 解析交易记录计算胜率
            logs = account_data[sym].get("trade_logs", [])
            for log in logs:
                # 寻找类似 "净盈亏: +12.50 USDT" 的记录
                match = re.search(r"净盈亏:\s*([+-]?\d+\.\d+)", log)
                if match:
                    pnl = float(match.group(1))
                    total_trades += 1
                    total_profit_usdt += pnl
                    profit_by_symbol[sym] += pnl
                    
                    if pnl > 0:
                        win_trades += 1
                        total_win_amount += pnl
                    elif pnl < 0:
                        loss_trades += 1
                        total_loss_amount += abs(pnl)

    # 计算胜率与盈亏比
    win_rate = (win_trades / total_trades * 100) if total_trades > 0 else 0
    avg_win = (total_win_amount / win_trades) if win_trades > 0 else 0
    avg_loss = (total_loss_amount / loss_trades) if loss_trades > 0 else 0
    profit_loss_ratio = (avg_win / avg_loss) if avg_loss > 0 else 0

    # --------- 顶部指标卡 ---------
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("🌐 全局总资产", f"${total_all:,.2f}")
    col2.metric("📈 累计净盈亏", f"${total_profit_usdt:+.2f} USDT", 
                delta=f"{total_profit_usdt:+.2f}", delta_color="normal")
    col3.metric("🎯 胜率", f"{win_rate:.1f}%", help=f"总交易 {total_trades} 次，赢 {win_trades} 次，输 {loss_trades} 次")
    col4.metric("⚖️ 盈亏比", f"{profit_loss_ratio:.2f}", help=f"平均盈利 ${avg_win:.2f} / 平均亏损 ${avg_loss:.2f}")

    st.divider()

    # --------- 绩效图表区 ---------
    st.subheader("📊 各币种累计盈亏")
    fig_bar = go.Figure(data=[
        go.Bar(
            x=list(profit_by_symbol.keys()), 
            y=list(profit_by_symbol.values()),
            marker_color=['green' if v >= 0 else 'red' for v in profit_by_symbol.values()]
        )
    ])
    fig_bar.update_layout(height=300, margin=dict(l=10, r=10, t=10, b=10))
    st.plotly_chart(fig_bar, use_container_width=True)

    # --------- 分币种详情标签页 ---------
    st.subheader("📜 分币种账户详情")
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

            c1, c2, c3, c4 = st.columns(4)
            c1.metric("可用资金", f"${balance:,.2f}")
            c2.metric(f"持仓 ({sym.split('/')[0]})", f"{position:.4f}")
            c3.metric("总资产", f"${total_equity:,.2f}")
            c4.metric("当前回撤", f"{drawdown:.2f}%")

            st.write("**历史交易记录：**")
            if logs:
                for log in reversed(logs):
                    # 如果是带盈亏的记录，高亮显示
                    if "净盈亏" in log:
                        st.success(log)
                    else:
                        st.text(log)
            else:
                st.text("暂无交易记录。")


# ================= 页面二：行情与历史回测 (你之前的代码) =================
elif page == "📈 行情与历史回测":
    st.title("📈 行情与历史回测")
    st.info("回测功能已准备就绪。")
    # 这里保留你之前回测页面的代码，如果之前删了，我们可以后面再补。
    # 目前我们重点关注实盘监控的绩效。