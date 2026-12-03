import streamlit as st
import pandas as pd
import ccxt
from datetime import datetime

st.set_page_config(page_title="AI Quant Lab - 智能研判", page_icon="🤖", layout="wide")
st.title("🤖 AI Quant Lab - 智能模拟与研判")

# 1. 初始化状态
if "balance" not in st.session_state:
    st.session_state.balance = 10000.0
if "position" not in st.session_state:
    st.session_state.position = 0.0
if "trade_logs" not in st.session_state:
    st.session_state.trade_logs = []
if "peak_equity" not in st.session_state:
    st.session_state.peak_equity = 10000.0 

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
    signal = 1
elif prev_kline['ema_20'] >= prev_kline['ema_50'] and last_kline['ema_20'] < last_kline['ema_50']:
    signal = -1

total_equity = st.session_state.balance + (st.session_state.position * current_price)
if total_equity > st.session_state.peak_equity:
    st.session_state.peak_equity = total_equity
current_drawdown = (st.session_state.peak_equity - total_equity) / st.session_state.peak_equity * 100

# 4. 风控
kill_switch = st.toggle("🚨 开启紧急熔断 (强制停止策略)", value=False)
if kill_switch or current_drawdown >= 5.0:
    risk_blocked = True
else:
    risk_blocked = False

# 5. 执行交易
action_taken = "无 (等待信号)"
fee_rate = 0.001
if not risk_blocked:
    if signal == 1 and st.session_state.balance > 0:
        st.session_state.position = (st.session_state.balance * (1 - fee_rate)) / current_price
        st.session_state.balance = 0
        action_taken = "🟢 自动买入"
        st.session_state.trade_logs.append(f"{datetime.now().strftime('%H:%M:%S')} - 买入 - 价格: ${current_price:.2f}")
    elif signal == -1 and st.session_state.position > 0:
        st.session_state.balance = st.session_state.position * current_price * (1 - fee_rate)
        st.session_state.position = 0
        action_taken = "🔴 自动卖出"
        st.session_state.trade_logs.append(f"{datetime.now().strftime('%H:%M:%S')} - 卖出 - 价格: ${current_price:.2f}")

# ================= 新增：AI 自动研判报告 =================
st.divider()
st.subheader("📝 AI 策略研判报告")

# 根据数据生成智能文本
report_text = ""
if st.session_state.position > 0:
    trend = "多头排列 (EMA20 > EMA50)" if last_kline['ema_20'] > last_kline['ema_50'] else "趋势转弱"
    report_text += f"1. **持仓状态**：当前系统持有 {st.session_state.position:.4f} BTC，处于{trend}状态。\n"
else:
    report_text += "1. **持仓状态**：当前空仓（全部为 USDT），系统在耐心等待下一次金叉信号。\n"

if current_drawdown > 3:
    report_text += f"2. **风险提示**：当前回撤达到 {current_drawdown:.2f}%，请注意风险，若触及 5% 将触发风控停止开仓。\n"
else:
    report_text += f"2. **风险提示**：账户状态健康，当前回撤仅 {current_drawdown:.2f}%，风控处于安全状态。\n"

if last_kline['ema_20'] > last_kline['ema_50']:
    report_text += "3. **行情研判**：短期均线在长期均线之上，市场目前由多头主导。\n"
else:
    report_text += "3. **行情研判**：短期均线在长期均线之下，市场目前偏弱，需警惕下行风险。\n"

st.info(report_text)
# =========================================================

# 6. 展示面板
st.divider()
st.subheader("📊 我的虚拟账户")
col1, col2, col3, col4 = st.columns(4)
col1.metric("可用资金", f"${st.session_state.balance:,.2f}")
col2.metric("持仓数量", f"{st.session_state.position:.4f}")
col3.metric("总资产", f"${total_equity:,.2f}")
col4.metric("当前回撤", f"{current_drawdown:.2f}%")

if st.button("🔄 刷新行情并重新判断"):
    st.cache_data.clear()
    st.rerun()