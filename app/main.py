import streamlit as st
import pandas as pd
import ccxt
import json
from datetime import datetime

st.set_page_config(page_title="AI Quant Lab - 实盘监控", page_icon="🖥️", layout="wide")
st.title("🖥️ AI Quant Lab - 机器人实盘监控")

# 1. 读取后台机器人的账本
try:
    with open("account.json", "r") as f:
        account = json.load(f)
except Exception as e:
    st.error(f"读取账本失败，请确保 account.json 存在！错误：{e}")
    st.stop()

# 2. 获取实时价格计算当前估值
@st.cache_data(ttl=30)
def get_latest_price():
    exchange = ccxt.okx()
    ticker = exchange.fetch_ticker('BTC/USDT')
    return ticker['last']

try:
    current_price = get_latest_price()
except Exception as e:
    st.warning(f"行情获取失败，使用账本中最后一次记录：{e}")
    current_price = 0

# 3. 解析账本数据
balance = account.get("balance", 10000.0)
position = account.get("position", 0.0)
peak_equity = account.get("peak_equity", 10000.0)
trade_logs = account.get("trade_logs", [])

total_equity = balance + (position * current_price) if current_price > 0 else balance
current_drawdown = (peak_equity - total_equity) / peak_equity * 100 if peak_equity > 0 else 0

# 4. 展示账户面板
st.info("💡 提示：此网页的数据由后台 `bot.py` 机器人实时更新。只要机器人不停，账本就会自动变化。")

col1, col2, col3, col4 = st.columns(4)
col1.metric("可用资金 (USDT)", f"${balance:,.2f}")
col2.metric("持仓数量 (BTC)", f"{position:.4f}")
col3.metric("总资产估值", f"${total_equity:,.2f}")
col4.metric("当前回撤", f"{current_drawdown:.2f}%")

# 5. 展示机器人的交易记录
st.divider()
st.subheader("📜 机器人交易历史记录")
if trade_logs:
    for log in reversed(trade_logs):
        st.write(log)
else:
    st.write("机器人暂无交易记录，正在耐心等待信号...")

# 6. 手动刷新按钮
if st.button("🔄 刷新获取机器人最新状态"):
    st.cache_data.clear()
    st.rerun()