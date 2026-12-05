from decimal import Decimal

from app.database.connection import SessionLocal
from app.database.models import AccountSnapshot


ZERO = Decimal("0")


def update_account(
    realized_pnl=ZERO,
    unrealized_pnl=ZERO,
    margin_used=ZERO,
):
    """更新模拟账户资金、权益、峰值和回撤。"""

    realized_pnl = Decimal(str(realized_pnl))
    unrealized_pnl = Decimal(str(unrealized_pnl))
    margin_used = Decimal(str(margin_used))

    if margin_used < ZERO:
        raise ValueError("保证金占用不能为负数")

    db = SessionLocal()

    try:
        account = (
            db.query(AccountSnapshot)
            .filter(AccountSnapshot.currency == "USDT")
            .order_by(AccountSnapshot.id.desc())
            .first()
        )

        if account is None:
            raise RuntimeError("模拟账户尚未初始化")

        initial = Decimal(str(account.initial_balance))
        available = initial + realized_pnl - margin_used
        equity = initial + realized_pnl + unrealized_pnl

        if available < ZERO:
            raise ValueError("可用余额不足")

        if equity < ZERO:
            raise ValueError("账户权益不能为负数")

        old_peak = Decimal(str(account.peak_equity or initial))
        peak = max(old_peak, equity)

        if peak > ZERO:
            drawdown = (peak - equity) / peak * Decimal("100")
        else:
            drawdown = ZERO

        previous_max = Decimal(str(account.max_drawdown_pct or ZERO))
        max_drawdown = max(previous_max, drawdown)

        account.available_balance = available
        account.equity = equity
        account.realized_pnl = realized_pnl
        account.unrealized_pnl = unrealized_pnl
        account.peak_equity = peak
        account.max_drawdown_pct = max_drawdown
        account.margin_used = margin_used

        db.commit()
        db.refresh(account)

        print("账户资金更新成功")
        print(f"账户权益：{account.equity} USDT")
        print(f"可用余额：{account.available_balance} USDT")
        print(f"保证金占用：{account.margin_used} USDT")
        print(f"最大回撤：{account.max_drawdown_pct}%")

        return account

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def check_available_balance(required_margin):
    """检查模拟账户是否有足够的可用余额。"""

    required_margin = Decimal(str(required_margin))

    if required_margin <= ZERO:
        raise ValueError("所需保证金必须大于零")

    db = SessionLocal()

    try:
        account = (
            db.query(AccountSnapshot)
            .filter(AccountSnapshot.currency == "USDT")
            .order_by(AccountSnapshot.id.desc())
            .first()
        )

        if account is None:
            raise RuntimeError("模拟账户尚未初始化")

        available = Decimal(str(account.available_balance))

        return available >= required_margin

    finally:
        db.close()