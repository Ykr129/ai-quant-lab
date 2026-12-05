from sqlalchemy import func

from app.database.connection import SessionLocal
from app.database.models import MarketCandle


def check_market_data():
    session = SessionLocal()

    try:
        print("=" * 75)
        print("AI Quant Lab - 行情数据质量检查")
        print("=" * 75)

        total = (
            session.query(func.count(MarketCandle.id))
            .scalar()
        )

        print(f"\n数据库 K 线总数：{total}\n")

        results = (
            session.query(
                MarketCandle.symbol,
                MarketCandle.timeframe,
                func.count(MarketCandle.id),
                func.min(MarketCandle.open_time),
                func.max(MarketCandle.open_time),
            )
            .group_by(
                MarketCandle.symbol,
                MarketCandle.timeframe,
            )
            .order_by(
                MarketCandle.symbol,
                MarketCandle.timeframe,
            )
            .all()
        )

        print(
            f"{'交易对':<12}"
            f"{'周期':<8}"
            f"{'数量':<10}"
            f"{'最早数据':<22}"
            f"{'最新数据'}"
        )

        print("-" * 85)

        for symbol, timeframe, count, first, last in results:
            print(
                f"{symbol:<12}"
                f"{timeframe:<8}"
                f"{count:<10}"
                f"{str(first):<22}"
                f"{last}"
            )

        print("\n" + "=" * 75)
        print("数据质量检查结果")
        print("=" * 75)

        expected_symbols = [
            "BTC/USDT",
            "ETH/USDT",
            "SOL/USDT",
            "BNB/USDT",
            "XRP/USDT",
        ]

        expected_timeframes = ["5m", "15m", "1h"]

        expected_groups = {
            (symbol, timeframe)
            for symbol in expected_symbols
            for timeframe in expected_timeframes
        }

        actual_groups = {
            (row[0], row[1])
            for row in results
        }

        missing_groups = expected_groups - actual_groups

        print(f"预期数据组合：{len(expected_groups)}")
        print(f"实际数据组合：{len(actual_groups)}")

        if missing_groups:
            print("\n发现缺失的数据组合：")

            for symbol, timeframe in sorted(missing_groups):
                print(f"{symbol} | {timeframe}")
        else:
            print("\n15 个币种与周期组合全部存在。")

        print("\n数据检查完成。")

    except Exception as error:
        print(f"数据检查失败：{error}")

    finally:
        session.close()


if __name__ == "__main__":
    check_market_data()