import ccxt
import pandas as pd
import json
import time
from datetime import datetime

ACCOUNT_FILE = "account.json"
SYMBOLS = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"]

def load_account():
    with open(ACCOUNT_FILE, "r") as f:
        return json.load(f)

def save_account(account):
    with open(ACCOUNT_FILE, "w") as f:
        json.dump(account, f, indent=4)

def run_bot():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🤖 五币监控机器人已启动...")
    exchange = ccxt.okx()
    last_processed_times = {symbol: None for symbol in SYMBOLS}

    while True:
        # 每一轮循环只读取一次账本
        account = load_account()
        
        for symbol in SYMBOLS:
            try:
                # 1. 获取数据
                ohlcv = exchange.fetch_ohlcv(symbol, timeframe='5m', limit=100)
                df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
                
                # 2. 计算指标
                df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
                df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()
                
                last_kline = df.iloc[-2] 
                prev_kline = df.iloc[-3]
                current_price = df['close'].iloc[-1]
                current_kline_time = last_kline['timestamp']
                
                # 3. 防重复机制
                if current_kline_time == last_processed_times[symbol]:
                    continue # 如果这根K线查过了，跳过，查下一个币
                    
                # 4. 判断信号
                signal = 0
                if prev_kline['ema_20'] <= prev_kline['ema_50'] and last_kline['ema_20'] > last_kline['ema_50']:
                    signal = 1
                elif prev_kline['ema_20'] >= prev_kline['ema_50'] and last_kline['ema_20'] < last_kline['ema_50']:
                    signal = -1
                    
                # 5. 执行交易 (根据每个币独立的资金)
                if signal != 0:
                    coin_data = account[symbol]
                    total_equity = coin_data['balance'] + (coin_data['position'] * current_price)
                    
                    if total_equity > coin_data['peak_equity']:
                        coin_data['peak_equity'] = total_equity
                    drawdown = (coin_data['peak_equity'] - total_equity) / coin_data['peak_equity'] * 100
                    
                    if drawdown >= 5.0:
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] 🚨 {symbol} 触发风控，拒绝交易！")
                    else:
                        fee = 0.001
                        if signal == 1 and coin_data['balance'] > 0:
                            coin_data['position'] = (coin_data['balance'] * (1 - fee)) / current_price
                            coin_data['balance'] = 0
                            log = f"{datetime.now().strftime('%H:%M:%S')} - 买入 - 价格: ${current_price:.2f}"
                            coin_data['trade_logs'].append(log)
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🟢 {symbol} 金叉买入！")
                            save_account(account)
                            
                        elif signal == -1 and coin_data['position'] > 0:
                            coin_data['balance'] = coin_data['position'] * current_price * (1 - fee)
                            coin_data['position'] = 0
                            log = f"{datetime.now().strftime('%H:%M:%S')} - 卖出 - 价格: ${current_price:.2f}"
                            coin_data['trade_logs'].append(log)
                            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔴 {symbol} 死叉卖出！")
                            save_account(account)
                
                # 更新已处理时间
                last_processed_times[symbol] = current_kline_time
                print(f"[{datetime.now().strftime('%H:%M:%S')}] 监控中... {symbol} 价格: ${current_price:.2f}")

            except Exception as e:
                print(f"⚠️ {symbol} 获取错误: {e}")
                
        print("-" * 50) # 打印一条分割线，表示5个币都查完了
        time.sleep(30) # 整体休息30秒

if __name__ == "__main__":
    run_bot()