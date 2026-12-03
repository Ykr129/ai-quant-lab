import streamlit as st
import pandas as pd
import ccxt
from datetime import datetime

st.set_page_config(page_title="AI Quant Lab - 模拟交易", page_icon="💼", layout="wide")
st.title("💼 AI Quant Lab - 自动模拟交易")

# 1. 初始化虚拟账户（持久化记忆）
if "balance" not in st.session_state:
    st.session_state.balance = 10000.0
if "position" not in st.session_state:
    st.session_state.position = 0.0
if "trade_logs" not in st.session_state:
    st.session_state.trade_logs = [] # 记录交易历史

# 2. 获取 OKX 最近 100 根 5m K线数据
@st.cache_data(ttl=30) # 缓存 30 秒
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

# 3. 计算策略指标 (EMA 20 和 EMA 50)
df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()

# 4. 判断最新一根已完结 K 线的信号
# 注意：我们为了演示，直接使用倒数第二根K线（因为最后一根可能还在走）
last_finished_kline = df.iloc[-2] 
prev_finished_kline = df.iloc[-3]

signal = 0
# 金叉：上一根 20在50下，这一根 20在50上
if prev_finished_kline['ema_20'] <= prev_finished_kline['ema_50'] and last_finished_kline['ema_20'] > last_finished_kline['ema_50']:
    signal = 1 
# 死叉：上一根 20在50上，这一根 20在50下
elif prev_finished_kline['ema_20'] >= prev_finished_kline['ema_50'] and last_finished_kline['ema_20'] < last_finished_kline['ema_50']:
    signal = -1

# 5. 自动执行交易
fee_rate = 0.001
action_taken = "无 (等待信号)"

if signal == 1 and st.session_state.balance > 0:
    # 全仓买入
    st.session_state.position = (st.session_state.balance * (1 - fee_rate)) / current_price
    st.session_state.balance = 0
    action_taken = "🟢 自动买入 (金叉)"
    st.session_state.trade_logs.append(f"{datetime.now().strftime('%H:%M:%S')} - 买入 - 价格: ${current_price:.2f}")
    
elif signal == -1 and st.session_state.position > 0:
    # 全仓卖出
    st.session_state.balance = st.session_state.position * current_price * (1 - fee_rate)
    st.session_state.position = 0
    action_taken = "🔴 自动卖出 (死叉)"
    st.session_state.trade_logs.append(f"{datetime.now().strftime('%H:%M:%S')} - 卖出 - 价格: ${current_price:.2f}")

# 6. 展示账户
total_equity = st.session_state.balance + (st.session_state.position * current_price)

st.write(f"最新 K 线时间 (UTC)：**{current_time}** | 价格：**${current_price:,.2f}**")
st.write(f"策略状态：{action_taken}")

st.subheader("📊 我的虚拟账户")
col1, col2, col3 = st.columns(3)
col1.metric("可用资金 (USDT)", f"${st.session_state.balance:,.2f}")
col2.metric("持仓数量 (BTC)", f"{st.session_state.position:.4f}")
col3.metric("总资产估值", f"${total_equity:,.2f}")

# 7. 展示交易记录
st.divider()
st.subheader("📜 交易历史记录")
if st.session_state.trade_logs:
    for log in reversed(st.session_state.trade_logs):
        st.write(log)
else:
    st.write("暂无交易记录。系统会在发生金叉或死叉时自动交易。")
    
if st.button("🔄 刷新行情并重新判断"):
    st.cache_data.clear()
    st.rerun()