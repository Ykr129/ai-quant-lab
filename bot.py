import ccxt
import pandas as pd
import json
import time
from datetime import datetime
import requests
import os

ACCOUNT_FILE = "account.json"
SYMBOLS = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"]

# ================= 核心参数配置 =================
PUSHPLUS_TOKEN = "" # 替换成你的

BASE_TRADE_RATIO = 0.2   # 基础仓位：默认用20%资金
MAX_LEVERAGE = 1.0       # 强制锁定：绝对不加杠杆 (1倍就是现货)
ACCOUNT_MAX_DD = 10.0    # 账户级别风控：总资金回撤超过 10% 暂停开仓
# ================================================

def send_wechat(title, content):
    if PUSHPLUS_TOKEN == "你的Token填在这里" or not PUSHPLUS_TOKEN:
        return
    url = "http://www.pushplus.plus/send"
    data = {"token": PUSHPLUS_TOKEN, "title": title, "content": content, "template": "txt"}
    try:
        requests.post(url, json=data, timeout=5)
    except Exception:
        pass

def load_account():
    if not os.path.exists(ACCOUNT_FILE):
        return {}
    with open(ACCOUNT_FILE, "r") as f:
        return json.load(f)

def save_account(account):
    with open(ACCOUNT_FILE, "w") as f:
        json.dump(account, f, indent=4)

def calculate_atr(df, period=14):
    """计算真实波动率(ATR)"""
    high_low = df['high'] - df['low']
    high_close = (df['high'] - df['close'].shift()).abs()
    low_close = (df['low'] - df['close'].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return tr.rolling(window=period).mean()

def run_bot():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🧠 资金保护与自适应系统已启动...")
    send_wechat("系统上线", "自适应风控系统已启动，本金保护已开启。")
    
    exchange = ccxt.okx()
    last_processed_times = {symbol: None for symbol in SYMBOLS}

    while True:
        account = load_account()
        if not account:
            print("❌ 找不到 account.json，请检查文件是否存在。")
            time.sleep(10)
            continue
            
        for symbol in SYMBOLS:
            try:
                # 获取行情
                ohlcv = exchange.fetch_ohlcv(symbol, timeframe='5m', limit=100)
                df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                
                # 计算指标
                df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
                df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()
                df['atr'] = calculate_atr(df, 14)
                
                last_kline = df.iloc[-2] 
                prev_kline = df.iloc[-3]
                current_price = df['close'].iloc[-1]
                current_atr = last_kline['atr']
                
                if pd.isna(current_atr): # 如果数据不够算ATR，跳过
                    continue

                coin_data = account[symbol]
                fee = 0.001
                
                # ================= 1. 持仓状态：动态保护止盈止损 =================
                if coin_data['position'] > 0:
                    if current_price > coin_data['highest_price']:
                        coin_data['highest_price'] = current_price
                    
                    # 动态止损线：买入价 - (2 * ATR)
                    dynamic_stop_loss = coin_data['entry_price'] - (current_atr * 2.0) 
                    # 动态止盈线：最高价 - (1.5 * ATR)
                    dynamic_trailing_stop = coin_data['highest_price'] - (current_atr * 1.5)
                    
                    sell_reason = None
                    
                    if current_price <= dynamic_stop_loss:
                        sell_reason = f"🚨 ATR动态止损 (跌破成本-2ATR)"
                    elif current_price <= dynamic_trailing_stop and coin_data['highest_price'] > coin_data['entry_price'] * 1.005:
                        sell_reason = f"💰 ATR动态止盈 (最高点回撤-1.5ATR)"
                    
                    if sell_reason:
                        coin_data['balance'] += coin_data['position'] * current_price * (1 - fee)
                        coin_data['position'] = 0.0
                        coin_data['entry_price'] = 0.0
                        coin_data['highest_price'] = 0.0
                        
                        log = f"{datetime.now().strftime('%H:%M:%S')} - 卖出({sell_reason}) - 价格: ${current_price:.2f}"
                        coin_data['trade_logs'].append(log)
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] {symbol} {sell_reason}，已卖出！")
                        send_wechat(f"🔴 卖出提醒: {symbol}", f"{sell_reason}\n成交价: ${current_price:.2f}")
                        save_account(account)
                        continue

                # ================= 2. 空仓状态：账户风控与自适应买入 =================
                if last_kline['timestamp'] != last_processed_times[symbol]:
                    # 计算账户当前总资产和回撤
                    current_total_equity = coin_data['balance'] + (coin_data['position'] * current_price)
                    if current_total_equity > coin_data['peak_equity']:
                        coin_data['peak_equity'] = current_total_equity
                    
                    acc_drawdown = ((coin_data['peak_equity'] - current_total_equity) / coin_data['peak_equity'] * 100) if coin_data['peak_equity'] > 0 else 0
                    
                    signal = 0
                    if prev_kline['ema_20'] <= prev_kline['ema_50'] and last_kline['ema_20'] > last_kline['ema_50']:
                        signal = 1
                    elif prev_kline['ema_20'] >= prev_kline['ema_50'] and last_kline['ema_20'] < last_kline['ema_50']:
                        signal = -1
                        
                    if signal == -1 and coin_data['position'] > 0:
                        # 死叉兜底卖出
                        coin_data['balance'] += coin_data['position'] * current_price * (1 - fee)
                        coin_data['position'] = 0.0
                        coin_data['entry_price'] = 0.0
                        coin_data['highest_price'] = 0.0
                        log = f"{datetime.now().strftime('%H:%M:%S')} - 死叉卖出 - 价格: ${current_price:.2f}"
                        coin_data['trade_logs'].append(log)
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔴 {symbol} 死叉卖出！")
                        send_wechat(f"🔴 死叉卖出: {symbol}", f"价格: ${current_price:.2f}")
                        save_account(account)
                    
                    elif signal == 1 and coin_data['position'] == 0:
                        # 账户风控检查
                        if acc_drawdown >= ACCOUNT_MAX_DD:
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🚨 {symbol} 账户回撤达{acc_drawdown:.1f}%，禁止开仓！")
                            send_wechat("风控警告", f"{symbol} 账户回撤过大，已拦截买入。")
                        else:
                            # 动态仓位判断（根据 ATR 波动率）
                            atr_pct = current_atr / current_price
                            
                            if atr_pct > 0.02:
                                actual_trade_ratio = BASE_TRADE_RATIO * 0.5  # 高风险，10%仓位
                                risk_msg = "行情剧烈波动，降半仓买入"
                            elif atr_pct < 0.01:
                                actual_trade_ratio = BASE_TRADE_RATIO * 1.2  # 低风险，24%仓位
                                risk_msg = "行情平稳，微调加仓买入"
                            else:
                                actual_trade_ratio = BASE_TRADE_RATIO  # 正常，20%仓位
                                risk_msg = "正常波动，基础仓位买入"
                                
                            trade_amount = coin_data['balance'] * actual_trade_ratio
                            
                            # 执行买入
                            coin_data['position'] = (trade_amount * (1 - fee)) / current_price
                            coin_data['balance'] -= trade_amount
                            coin_data['entry_price'] = current_price
                            coin_data['highest_price'] = current_price
                            
                            log = f"{datetime.now().strftime('%H:%M:%S')} - 买入({risk_msg}) - 价格: ${current_price:.2f}"
                            coin_data['trade_logs'].append(log)
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🟢 {symbol} 金叉买入！{risk_msg}")
                            send_wechat(f"🟢 买入信号: {symbol}", f"{risk_msg}\n价格: ${current_price:.2f}")
                            save_account(account)
                
                last_processed_times[symbol] = last_kline['timestamp']
                print(f"[{datetime.now().strftime('%H:%M:%S')}] 监控中... {symbol} 价格: ${current_price:.2f} | ATR: {current_atr:.4f}")

            except Exception as e:
                print(f"⚠️ {symbol} 获取错误: {e}")
                
        print("-" * 50)
        time.sleep(30)

if __name__ == "__main__":
    run_bot()