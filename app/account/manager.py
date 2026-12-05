from decimal import Decimal

from sqlalchemy import desc

from app.database.connection import SessionLocal
from app.database.models import AccountSnapshot


INITIAL_BALANCE = Decimal("10000.00000000")
DEFAULT_LEVERAGE = Decimal("1.0")


def initialize_account():
    """首次创建模拟账户，不重复重置已有账户。"""

    db = SessionLocal()

    try:
        latest = (
            db.query(AccountSnapshot)
            .filter(AccountSnapshot.currency == "USDT")
            .order_by(desc(AccountSnapshot.id))
            .first()
        )

        if latest:
            print("模拟账户已经存在，不重复初始化。")
            return latest

        account = AccountSnapshot(
            currency="USDT",
            initial_balance=INITIAL_BALANCE,
            available_balance=INITIAL_BALANCE,
            equity=INITIAL_BALANCE,
            realized_pnl=Decimal("0"),
            unrealized_pnl=Decimal("0"),
            peak_equity=INITIAL_BALANCE,
            max_drawdown_pct=Decimal("0"),
            margin_used=Decimal("0"),
        )

        db.add(account)
        db.commit()
        db.refresh(account)

        print("模拟账户初始化成功。")
        print("初始资金：10,000 USDT")

        return account

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def get_account():
    """读取最新的模拟账户快照。"""

    db = SessionLocal()

    try:
        return (
            db.query(AccountSnapshot)
            .filter(AccountSnapshot.currency == "USDT")
            .order_by(desc(AccountSnapshot.id))
            .first()
        )
    finally:
        db.close()


def show_account():
    """显示模拟账户资金信息。"""

    account = get_account()

    if account is None:
        print("模拟账户尚未初始化。")
        return

    print("========== AI Quant Lab ==========")
    print(f"账户币种：{account.currency}")
    print(f"初始资金：{account.initial_balance}")
    print(f"可用余额：{account.available_balance}")
    print(f"账户权益：{account.equity}")
    print(f"已实现盈亏：{account.realized_pnl}")
    print(f"未实现盈亏：{account.unrealized_pnl}")
    print(f"历史峰值权益：{account.peak_equity}")
    print(f"最大回撤：{account.max_drawdown_pct}%")
    print(f"保证金占用：{account.margin_used}")
    print("默认模拟杠杆：1 倍")
    print("==================================")