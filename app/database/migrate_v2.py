import sqlite3
from pathlib import Path

DATABASE_PATH = Path("data/ai_quant_lab.db")

MIGRATIONS = {
    "paper_trades": {
        "leverage": "NUMERIC(10, 4) NOT NULL DEFAULT 1.0",
        "margin_used": "NUMERIC(20, 8) NOT NULL DEFAULT 0",
        "initial_stop_loss": "NUMERIC(20, 8)",
        "risk_amount": "NUMERIC(20, 8) NOT NULL DEFAULT 0",
        "liquidation_price_estimate": "NUMERIC(20, 8)",
        "slippage_cost": "NUMERIC(20, 8) NOT NULL DEFAULT 0",
        "funding_fee": "NUMERIC(20, 8) NOT NULL DEFAULT 0",
    },
    "account_snapshots": {
        "peak_equity": "NUMERIC(20, 8)",
        "max_drawdown_pct": "NUMERIC(10, 4) NOT NULL DEFAULT 0",
        "margin_used": "NUMERIC(20, 8) NOT NULL DEFAULT 0",
    },
}


def migrate():
    if not DATABASE_PATH.exists():
        raise FileNotFoundError(f"数据库不存在：{DATABASE_PATH}")

    connection = sqlite3.connect(DATABASE_PATH)

    try:
        connection.execute("BEGIN")

        for table, columns in MIGRATIONS.items():
            existing = {
                row[1]
                for row in connection.execute(
                    f"PRAGMA table_info({table})"
                ).fetchall()
            }

            if not existing:
                raise RuntimeError(f"找不到数据表：{table}")

            for column, definition in columns.items():
                if column in existing:
                    print(f"已存在，跳过：{table}.{column}")
                    continue

                connection.execute(
                    f"ALTER TABLE {table} "
                    f"ADD COLUMN {column} {definition}"
                )
                print(f"新增字段：{table}.{column}")

        connection.commit()
        print("\n数据库升级成功。")

    except Exception:
        connection.rollback()
        print("\n升级失败，已回滚本次数据库修改。")
        raise

    finally:
        connection.close()


if __name__ == "__main__":
    migrate()