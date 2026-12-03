import streamlit as st
import pandas as pd
import ccxt
from datetime import datetime

st.set_page_config(page_title="AI Quant Lab - 风控与模拟交易", page_icon="🛡️", layout="wide")
st.title("🛡️ AI Quant Lab - 风控与模拟交易")

# 1. 初始化状态
if "balance" not in st.session_state:
    st.session_state.balance = 10000.0
if "position" not in st.session_state:
    st.session_state.position = 0.0
if "trade_logs" not in st.session_state:
    st.session_state.trade_logs = []
if "peak_equity" not in st.session_state:
    st.session_state.peak_equity = 10000.0 # 记录历史最高资产

# 2. 获取实时数据
@st.cache_data(ttl=30)
def get_latest_data():
    exchange = ccxt.okx()
    ohlcv = exchange.fetch_ohlcv('BTC/USDT', timeframe='5m', limit=100)
    df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
    return df

try:
    df = get_latest_data()
    current_price = df['close'].iloc[-1]
    current_time = df['timestamp'].iloc[-1]
except Exception as e:
    st.error(f"获取行情失败：{e}")
    st.stop()

# 3. 计算指标和信号
df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()

last_kline = df.iloc[-2] 
prev_kline = df.iloc[-3]

signal = 0
if prev_kline['ema_20'] <= prev_kline['ema_50'] and last_kline['ema_20'] > last_kline['ema_50']:
    signal = 1 # 金叉
elif prev_kline['ema_20'] >= prev_kline['ema_50'] and last_kline['ema_20'] < last_kline['ema_50']:
    signal = -1 # 死叉

# ================= 风控核心逻辑 =================
total_equity = st.session_state.balance + (st.session_state.position * current_price)

# 更新历史最高资产
if total_equity > st.session_state.peak_equity:
    st.session_state.peak_equity = total_equity

# 计算当前回撤
current_drawdown = (st.session_state.peak_equity - total_equity) / st.session_state.peak_equity * 100

# 风控面板
st.subheader("🛡️ 风控中心")
kill_switch = st.toggle("🚨 开启紧急熔断 (强制停止策略)", value=False)

if kill_switch:
    st.error("风控拦截：紧急熔断已开启，系统禁止开仓！")
    risk_blocked = True
elif current_drawdown >= 5.0:
    st.warning(f"风控拦截：当前回撤 {current_drawdown:.2f}%，已超过 5% 的上限！系统禁止开仓！")
    risk_blocked = True
else:
    st.success("风控状态：安全 (允许交易)")
    risk_blocked = False
# ===============================================

# 4. 执行交易 (必须通过风控检查)
action_taken = "无 (等待信号)"
fee_rate = 0.001

if not risk_blocked:
    if signal == 1 and st.session_state.balance > 0:
        st.session_state.position = (st.session_state.balance * (1 - fee_rate)) / current_price
        st.session_state.balance = 0
        action_taken = "🟢 自动买入 (金叉)"
        st.session_state.trade_logs.append(f"{datetime.now().strftime('%H:%M:%S')} - 买入 - 价格: ${current_price:.2f}")
    elif signal == -1 and st.session_state.position > 0:
        st.session_state.balance = st.session_state.position * current_price * (1 - fee_rate)
        st.session_state.position = 0
        action_taken = "🔴 自动卖出 (死叉)"
        st.session_state.trade_logs.append(f"{datetime.now().strftime('%H:%M:%S')} - 卖出 - 价格: ${current_price:.2f}")
elif signal != 0:
    action_taken = "⚠️ 策略想交易，但被风控拦截"
    st.session_state.trade_logs.append(f"{datetime.now().strftime('%H:%M:%S')} - 策略发出信号被风控拦截")

# 5. 展示账户
st.divider()
st.subheader("📊 我的虚拟账户")
st.write(f"最新 K 线时间：**{current_time}** | 价格：**${current_price:,.2f}**")
st.write(f"当前策略状态：{action_taken}")

col1, col2, col3, col4 = st.columns(4)
col1.metric("可用资金", f"${st.session_state.balance:,.2f}")
col2.metric("持仓数量", f"{st.session_state.position:.4f}")
col3.metric("总资产", f"${total_equity:,.2f}")
col4.metric("当前回撤", f"{current_drawdown:.2f}%")

# 6. 交易记录
st.subheader("📜 交易历史记录")
if st.session_state.trade_logs:
    for log in reversed(st.session_state.trade_logs):
        st.write(log)
else:
    st.write("暂无记录。")

if st.button("🔄 刷新行情并重新判断"):
    st.cache_data.clear()
    st.rerun()