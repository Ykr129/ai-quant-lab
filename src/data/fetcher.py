import ccxt
import pandas as pd
import os

def fetch_ohlcv(symbol="BTC/USDT", timeframe="5m", limit=500):
    """
    获取K线数据
    """
    # 修正：强制使用 OKX 交易所
    exchange = ccxt.okx({
        'enableRateLimit': True, # 自动处理 OKX 的请求频率限制
    })
    
    print(f"正在从 OKX 获取 {symbol} 的 {timeframe} 数据...")
    
    try:
        ohlcv = exchange.fetch_ohlcv(symbol, timeframe=timeframe, limit=limit)
        
        df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
        # 将毫秒时间戳转换为可读日期
        df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
        
        print(f"成功获取 {len(df)} 条数据")
        return df
    except Exception as e:
        print(f"获取数据失败: {e}")
        return None

def save_to_parquet(df, symbol="BTC/USDT", timeframe="5m"):
    """
    保存数据到 parquet 文件
    """
    if df is None:
        return None
        
    # 创建保存路径
    folder = "data/raw"
    os.makedirs(folder, exist_ok=True)
    
    # 文件名处理（把 / 换成 _）
    filename = f"{symbol.replace('/', '_')}_{timeframe}.parquet"
    filepath = os.path.join(folder, filename)
    
    df.to_parquet(filepath, index=False)
    print(f"数据已保存到: {filepath}")
    return filepath

if __name__ == "__main__":
    # 我们要求的 5 个币种
    symbols = ["BTC/USDT", "ETH/USDT", "SOL/USDT", "BNB/USDT", "XRP/USDT"]
    
    for symbol in symbols:
        df = fetch_ohlcv(symbol=symbol, timeframe="5m", limit=500)
        if df is not None:
            save_to_parquet(df, symbol=symbol, timeframe="5m")