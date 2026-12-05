import ccxt
import pandas as pd
import json
import time
from datetime import datetime
import requests
import os
from dotenv import load_dotenv

load_dotenv()

ACCOUNT_FILE = "account.json"
SYMBOLS = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"]

# ================= 核心参数配置 =================
# 已为你自动填入专属 Token
PUSHPLUS_TOKEN = __import__("os").getenv("PUSHPLUS_TOKEN", "")

BASE_TRADE_RATIO = 0.2      # 基础仓位
MAX_LEVERAGE = 1.0          # 不加杠杆
ACCOUNT_MAX_DD = 10.0       # 风控线
ADX_THRESHOLD = 20          # ADX震荡阈值（低于20不交易）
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
    high_low = df['high'] - df['low']
    high_close = (df['high'] - df['close'].shift()).abs()
    low_close = (df['low'] - df['close'].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    return tr.rolling(window=period).mean()

def calculate_adx(df, period=14):
    df['up'] = df['high'] - df['high'].shift(1)
    df['down'] = df['low'].shift(1) - df['low']
    df['+dm'] = ((df['up'] > df['down']) & (df['up'] > 0)).astype(float) * df['up']
    df['-dm'] = ((df['down'] > df['up']) & (df['down'] > 0)).astype(float) * df['down']
    
    tr = pd.concat([df['high'] - df['low'], (df['high'] - df['close'].shift()).abs(), (df['low'] - df['close'].shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(window=period).mean()
    
    df['+di'] = 100 * (df['+dm'].rolling(window=period).mean() / atr)
    df['-di'] = 100 * (df['-dm'].rolling(window=period).mean() / atr)
    
    dx = 100 * (abs(df['+di'] - df['-di']) / (df['+di'] + df['-di']))
    adx = dx.rolling(window=period).mean()
    return adx

def run_bot():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🧠 ADX全能防御系统已启动...")
    send_wechat("系统升级", "ADX震荡过滤系统已上线！")
    
    exchange = ccxt.okx()
    last_processed_times = {symbol: None for symbol in SYMBOLS}

    while True:
        account = load_account()
        if not account:
            time.sleep(10)
            continue
            
        for symbol in SYMBOLS:
            try:
                # 获取1小时数据
                ohlcv_1h = exchange.fetch_ohlcv(symbol, timeframe='1h', limit=60)
                df_1h = pd.DataFrame(ohlcv_1h, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                df_1h['ema_20'] = df_1h['close'].ewm(span=20, adjust=False).mean()
                df_1h['ema_50'] = df_1h['close'].ewm(span=50, adjust=False).mean()
                trend_1h_up = df_1h['ema_20'].iloc[-1] > df_1h['ema_50'].iloc[-1]

                # 获取5分钟数据
                ohlcv_5m = exchange.fetch_ohlcv(symbol, timeframe='5m', limit=100)
                df_5m = pd.DataFrame(ohlcv_5m, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                df_5m['ema_20'] = df_5m['close'].ewm(span=20, adjust=False).mean()
                df_5m['ema_50'] = df_5m['close'].ewm(span=50, adjust=False).mean()
                df_5m['atr'] = calculate_atr(df_5m, 14)
                df_5m['adx'] = calculate_adx(df_5m, 14)
                
                last_kline = df_5m.iloc[-2] 
                prev_kline = df_5m.iloc[-3]
                current_price = df_5m['close'].iloc[-1]
                current_atr = last_kline['atr']
                current_adx = last_kline['adx']
                
                if pd.isna(current_atr) or pd.isna(current_adx):
                    continue

                coin_data = account[symbol]
                fee = 0.001
                
                # 1. 持仓状态：动态保护止盈止损（带真实盈亏记录）
                if coin_data['position'] > 0:
                    if current_price > coin_data['highest_price']:
                        coin_data['highest_price'] = current_price
                    
                    dynamic_stop_loss = coin_data['entry_price'] - (current_atr * 2.0) 
                    dynamic_trailing_stop = coin_data['highest_price'] - (current_atr * 1.5)
                    
                    sell_reason = None
                    if current_price <= dynamic_stop_loss:
                        sell_reason = f"🚨 ATR动态止损"
                    elif current_price <= dynamic_trailing_stop and coin_data['highest_price'] > coin_data['entry_price'] * 1.005:
                        sell_reason = f"💰 ATR动态止盈"
                    
                    if sell_reason:
                        entry_price = coin_data['entry_price']
                        pos_size = coin_data['position']
                        gross_profit = (current_price - entry_price) * pos_size
                        fee_cost = current_price * pos_size * fee
                        net_profit = gross_profit - fee_cost
                        
                        coin_data['balance'] += pos_size * current_price * (1 - fee)
                        coin_data['position'] = 0.0
                        coin_data['entry_price'] = 0.0
                        coin_data['highest_price'] = 0.0
                        
                        log = f"{datetime.now().strftime('%H:%M:%S')} - {sell_reason} - 净盈亏: {net_profit:+.2f} USDT"
                        coin_data['trade_logs'].append(log)
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] {symbol} {sell_reason}，盈亏: {net_profit:+.2f} USDT")
                        send_wechat(f"🔴 卖出提醒: {symbol}", f"{sell_reason}\n净盈亏: {net_profit:+.2f} USDT")
                        save_account(account)
                        continue

                # 2. 空仓状态：多周期共振 + ADX过滤
                if last_kline['timestamp'] != last_processed_times[symbol]:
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
                        entry_price = coin_data['entry_price']
                        pos_size = coin_data['position']
                        gross_profit = (current_price - entry_price) * pos_size
                        fee_cost = current_price * pos_size * fee
                        net_profit = gross_profit - fee_cost
                        
                        coin_data['balance'] += pos_size * current_price * (1 - fee)
                        coin_data['position'] = 0.0
                        coin_data['entry_price'] = 0.0
                        coin_data['highest_price'] = 0.0
                        
                        log = f"{datetime.now().strftime('%H:%M:%S')} - 死叉卖出 - 净盈亏: {net_profit:+.2f} USDT"
                        coin_data['trade_logs'].append(log)
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔴 {symbol} 死叉卖出！盈亏: {net_profit:+.2f} USDT")
                        send_wechat(f"🔴 死叉卖出: {symbol}", f"净盈亏: {net_profit:+.2f} USDT")
                        save_account(account)
                    
                    elif signal == 1 and coin_data['position'] == 0:
                        # 过滤条件 1：大趋势
                        if not trend_1h_up:
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🛑 {symbol} 5m金叉，但1h向下，放弃！")
                        # 过滤条件 2：ADX 震荡
                        elif current_adx < ADX_THRESHOLD:
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] 💤 {symbol} 金叉，但ADX={current_adx:.1f}，震荡市，放弃！")
                        # 过滤条件 3：账户回撤
                        elif acc_drawdown >= ACCOUNT_MAX_DD:
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🚨 {symbol} 回撤过大，禁止开仓！")
                        else:
                            # 执行买入
                            atr_pct = current_atr / current_price
                            if atr_pct > 0.02:
                                actual_trade_ratio = BASE_TRADE_RATIO * 0.5
                            elif atr_pct < 0.01:
                                actual_trade_ratio = BASE_TRADE_RATIO * 1.2
                            else:
                                actual_trade_ratio = BASE_TRADE_RATIO
                                
                            trade_amount = coin_data['balance'] * actual_trade_ratio
                            coin_data['position'] = (trade_amount * (1 - fee)) / current_price
                            coin_data['balance'] -= trade_amount
                            coin_data['entry_price'] = current_price
                            coin_data['highest_price'] = current_price
                            
                            log = f"{datetime.now().strftime('%H:%M:%S')} - 1h共振+ADX强趋势买入 - 价格: ${current_price:.2f}"
                            coin_data['trade_logs'].append(log)
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🟢 {symbol} 1h共振+ADX强趋势，买入！")
                            send_wechat(f"🟢 买入信号: {symbol}", f"价格: ${current_price:.2f}\nADX: {current_adx:.1f}")
                            save_account(account)
                
                last_processed_times[symbol] = last_kline['timestamp']
                status_1h = "向上" if trend_1h_up else "向下"
                print(f"[{datetime.now().strftime('%H:%M:%S')}] 监控中... {symbol} 价格: ${current_price:.2f} | 1h: {status_1h} | ADX: {current_adx:.1f}")

            except Exception as e:
                print(f"⚠️ {symbol} 获取错误: {e}")
                
        print("-" * 50)
        time.sleep(30)

if __name__ == "__main__":
    run_bot()