import ccxt
import pandas as pd
import json
import time
from datetime import datetime

# 账户文件路径
ACCOUNT_FILE = "account.json"

def load_account():
    with open(ACCOUNT_FILE, "r") as f:
        return json.load(f)

def save_account(account):
    with open(ACCOUNT_FILE, "w") as f:
        json.dump(account, f, indent=4)

def run_bot():
    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🤖 交易机器人已启动，正在监控市场...")
    exchange = ccxt.okx()
    
    # 记录上一次处理的K线时间，防止同一根K线重复交易
    last_processed_time = None

    while True:
        try:
            # 1. 获取最近的数据
            ohlcv = exchange.fetch_ohlcv('BTC/USDT', timeframe='5m', limit=100)
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            
            # 2. 计算指标
            df['ema_20'] = df['close'].ewm(span=20, adjust=False).mean()
            df['ema_50'] = df['close'].ewm(span=50, adjust=False).mean()
            
            last_kline = df.iloc[-2] 
            prev_kline = df.iloc[-3]
            current_price = df['close'].iloc[-1]
            current_kline_time = last_kline['timestamp']
            
            # 3. 如果这根K线已经处理过，就跳过，避免重复交易
            if current_kline_time == last_processed_time:
                time.sleep(10) # 休息10秒再查
                continue
                
            # 4. 判断信号
            signal = 0
            if prev_kline['ema_20'] <= prev_kline['ema_50'] and last_kline['ema_20'] > last_kline['ema_50']:
                signal = 1
            elif prev_kline['ema_20'] >= prev_kline['ema_50'] and last_kline['ema_20'] < last_kline['ema_50']:
                signal = -1
                
            # 5. 执行交易
            if signal != 0:
                account = load_account()
                total_equity = account['balance'] + (account['position'] * current_price)
                
                if total_equity > account['peak_equity']:
                    account['peak_equity'] = total_equity
                drawdown = (account['peak_equity'] - total_equity) / account['peak_equity'] * 100
                
                # 风控检查
                if drawdown >= 5.0:
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] 🚨 触发风控，回撤过大，拒绝交易！")
                else:
                    fee = 0.001
                    if signal == 1 and account['balance'] > 0:
                        account['position'] = (account['balance'] * (1 - fee)) / current_price
                        account['balance'] = 0
                        log = f"{datetime.now().strftime('%H:%M:%S')} - 买入 - 价格: ${current_price:.2f}"
                        account['trade_logs'].append(log)
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] 🟢 机器人执行：金叉买入！")
                        save_account(account)
                        
                    elif signal == -1 and account['position'] > 0:
                        account['balance'] = account['position'] * current_price * (1 - fee)
                        account['position'] = 0
                        log = f"{datetime.now().strftime('%H:%M:%S')} - 卖出 - 价格: ${current_price:.2f}"
                        account['trade_logs'].append(log)
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] 🔴 机器人执行：死叉卖出！")
                        save_account(account)
            
            # 更新已处理时间
            last_processed_time = current_kline_time
            print(f"[{datetime.now().strftime('%H:%M:%S')}] 监控中... 当前价格: ${current_price:.2f}，暂无信号。")
            
        except Exception as e:
            print(f"⚠️ 发生错误: {e}")
            
        # 每 30 秒循环一次
        time.sleep(30)

if __name__ == "__main__":
    run_bot()