import time
from datetime import datetime, timedelta, timezone

import ccxt
from sqlalchemy.dialects.sqlite import insert

from app.database.connection import Base, engine, SessionLocal
from app.database.models import MarketCandle


# ==================================================
# AI Quant Lab - OKX 行情数据采集中心
# ==================================================

SYMBOLS = [
    "BTC/USDT",
    "ETH/USDT",
    "SOL/USDT",
    "BNB/USDT",
    "XRP/USDT",
]

TIMEFRAMES = {
    "5m": 5,
    "15m": 15,
    "1h": 60,
}

FETCH_LIMIT = 200
POLL_INTERVAL = 30


def create_exchange():
    """创建 OKX 公开行情连接。"""

    return ccxt.okx({
        "enableRateLimit": True,
        "timeout": 15000,
    })


def get_closed_candles(exchange, symbol, timeframe):
    """获取已经收盘的 K 线。"""

    minutes = TIMEFRAMES[timeframe]

    raw_data = exchange.fetch_ohlcv(
        symbol,
        timeframe=timeframe,
        limit=FETCH_LIMIT,
    )

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    candles = []

    for item in raw_data:
        timestamp, open_price, high, low, close, volume = item

        open_time = datetime.fromtimestamp(
            timestamp / 1000,
            tz=timezone.utc,
        ).replace(tzinfo=None)

        close_time = open_time + timedelta(minutes=minutes)

        # 不保存尚未收盘的 K 线
        if close_time > now:
            continue

        candles.append({
            "symbol": symbol,
            "timeframe": timeframe,
            "open_time": open_time,
            "close_time": close_time,
            "open": float(open_price),
            "high": float(high),
            "low": float(low),
            "close": float(close),
            "volume": float(volume),
        })

    return candles


def save_candles(candles):
    """保存行情数据，自动跳过重复记录。"""

    if not candles:
        return 0

    statement = (
        insert(MarketCandle)
        .values(candles)
        .on_conflict_do_nothing(
            index_elements=[
                "symbol",
                "timeframe",
                "open_time",
            ]
        )
    )

    with engine.begin() as connection:
        result = connection.execute(statement)

    return result.rowcount or 0


def collect_once(exchange):
    """执行一轮行情采集。"""

    total_saved = 0

    for symbol in SYMBOLS:
        for timeframe in TIMEFRAMES:

            try:
                candles = get_closed_candles(
                    exchange,
                    symbol,
                    timeframe,
                )

                saved = save_candles(candles)
                total_saved += saved

                print(
                    f"[行情采集] {symbol} | {timeframe} "
                    f"| 获取 {len(candles)} 根 "
                    f"| 新增 {saved} 根"
                )

            except Exception as error:
                print(
                    f"[采集失败] {symbol} | "
                    f"{timeframe} | {error}"
                )

            time.sleep(0.2)

    print(f"本轮采集完成，新增 {total_saved} 根 K 线。")


def run_collector():
    """持续运行行情采集中心。"""

    Base.metadata.create_all(bind=engine)

    exchange = create_exchange()

    print("=" * 50)
    print("AI Quant Lab 行情数据中心启动")
    print("数据来源：OKX 公开行情")
    print("币种：BTC / ETH / SOL / BNB / XRP")
    print("周期：5m / 15m / 1h")
    print("存储：SQLite")
    print("模式：仅采集行情，不执行交易")
    print("=" * 50)

    while True:
        try:
            collect_once(exchange)
        except Exception as error:
            print(f"[系统异常] {error}")

        print(f"{POLL_INTERVAL} 秒后开始下一轮采集...")
        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    run_collector()