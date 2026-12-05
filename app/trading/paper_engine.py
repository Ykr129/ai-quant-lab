from decimal import Decimal, InvalidOperation

from sqlalchemy import desc

from app.database.connection import SessionLocal
from app.database.models import AccountSnapshot, PaperTrade, utc_now
from app.account.position_sizer import calculate_position_size


ZERO = Decimal("0")
ONE = Decimal("1")

SIMULATED_LEVERAGE = Decimal("1.0")
FEE_RATE = Decimal("0.001")
SLIPPAGE_RATE = Decimal("0.0005")


def D(value):
    """统一转换为 Decimal。"""
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError("请输入有效数字")


def get_account(db):
    """读取最新模拟账户。"""
    account = (
        db.query(AccountSnapshot)
        .filter(AccountSnapshot.currency == "USDT")
        .order_by(desc(AccountSnapshot.id))
        .first()
    )

    if account is None:
        raise RuntimeError("模拟账户尚未初始化")

    return account


def get_open_trades(db):
    """读取所有未平仓模拟交易。"""
    return (
        db.query(PaperTrade)
        .filter(PaperTrade.status == "open")
        .all()
    )


def calculate_gross_pnl(trade, price):
    """计算不含手续费的模拟盈亏。"""

    entry = D(trade.entry_price)
    quantity = D(trade.quantity)
    price = D(price)

    if trade.side == "long":
        return (price - entry) * quantity

    if trade.side == "short":
        return (entry - price) * quantity

    raise ValueError("未知持仓方向")


def refresh_account(db, prices=None):
    """
    统一更新模拟账户。
    已实现盈亏包含已经发生的手续费。
    未实现盈亏扣除预计平仓手续费。
    """

    prices = prices or {}

    account = get_account(db)
    trades = get_open_trades(db)

    realized = D(account.realized_pnl)
    unrealized = ZERO
    margin_used = ZERO

    for trade in trades:
        margin_used += D(trade.margin_used)

        mark_price = D(
            prices.get(trade.symbol, trade.entry_price)
        )

        gross_pnl = calculate_gross_pnl(trade, mark_price)

        estimated_exit_fee = (
            mark_price * D(trade.quantity) * FEE_RATE
        )

        unrealized += (
            gross_pnl
            - estimated_exit_fee
            - D(trade.funding_fee or ZERO)
        )

    equity = (
        D(account.initial_balance)
        + realized
        + unrealized
    )

    available = equity - margin_used

    if equity < ZERO:
        raise ValueError("账户权益不足")

    if available < ZERO:
        raise ValueError("可用保证金不足")

    old_peak = D(
        account.peak_equity or account.initial_balance
    )

    peak = max(old_peak, equity)

    if peak > ZERO:
        drawdown = (
            (peak - equity) / peak * Decimal("100")
        )
    else:
        drawdown = ZERO

    old_max = D(account.max_drawdown_pct or ZERO)

    account.realized_pnl = realized
    account.unrealized_pnl = unrealized
    account.margin_used = margin_used
    account.equity = equity
    account.available_balance = available
    account.peak_equity = peak
    account.max_drawdown_pct = max(old_max, drawdown)

    return account


def open_position(
    symbol,
    side,
    entry_price,
    stop_loss,
    take_profit,
    risk_pct="0.005",
    strategy_name="AI Quant Lab",
    reason="模拟策略信号",
):
    """创建一笔模拟多头或空头交易。"""

    if side not in ("long", "short"):
        raise ValueError("方向只能是 long 或 short")

    entry = D(entry_price)
    stop = D(stop_loss)
    target = D(take_profit)
    risk_rate = D(risk_pct)

    if entry <= ZERO or stop <= ZERO or target <= ZERO:
        raise ValueError("价格必须大于零")

    if side == "long":
        if not stop < entry < target:
            raise ValueError("做多价格关系错误")

    else:
        if not target < entry < stop:
            raise ValueError("做空价格关系错误")

    db = SessionLocal()

    try:
        existing = (
            db.query(PaperTrade)
            .filter(
                PaperTrade.symbol == symbol,
                PaperTrade.status == "open",
            )
            .first()
        )

        if existing:
            raise ValueError("该币种已有未平仓模拟交易")

        account = refresh_account(db)

        # 先按参考入场价计算理论仓位
        result = calculate_position_size(
            entry_price=entry,
            stop_loss=stop,
            equity=account.equity,
            available_balance=account.available_balance,
            risk_pct=risk_rate,
        )

        quantity = D(result["quantity"])

        # 模拟成交滑点
        if side == "long":
            actual_entry = entry * (ONE + SLIPPAGE_RATE)
        else:
            actual_entry = entry * (ONE - SLIPPAGE_RATE)

        # 根据实际成交价格重新核算风险
        actual_risk = abs(actual_entry - stop) * quantity

        notional = actual_entry * quantity
        margin = notional / SIMULATED_LEVERAGE
        entry_fee = notional * FEE_RATE

        if margin + entry_fee > D(account.available_balance):
            raise ValueError("模拟账户资金不足")

        trade = PaperTrade(
            symbol=symbol,
            side=side,
            status="open",
            entry_price=actual_entry,
            quantity=quantity,
            stop_loss=stop,
            take_profit=target,
            initial_stop_loss=stop,
            leverage=SIMULATED_LEVERAGE,
            margin_used=margin,
            risk_amount=actual_risk,
            entry_fee=entry_fee,
            exit_fee=ZERO,
            slippage_cost=(
                abs(actual_entry - entry) * quantity
            ),
            funding_fee=ZERO,
            realized_pnl=ZERO,
            strategy_name=strategy_name,
            entry_reason=reason,
        )

        db.add(trade)

        # 开仓手续费只在这里扣一次
        account.realized_pnl = (
            D(account.realized_pnl) - entry_fee
        )

        db.flush()
        refresh_account(db)

        db.commit()

        return {
            "success": True,
            "trade_id": trade.id,
            "symbol": symbol,
            "side": side,
            "entry_price": str(actual_entry),
            "quantity": str(quantity),
            "risk_amount": str(actual_risk),
            "margin_used": str(margin),
            "entry_fee": str(entry_fee),
            "simulated_leverage": "1x",
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def _close_trade(db, trade, reference_price, reason):
    """内部平仓函数，不单独提交事务。"""

    reference = D(reference_price)

    if reference <= ZERO:
        raise ValueError("平仓价格必须大于零")

    quantity = D(trade.quantity)

    # 模拟平仓滑点
    if trade.side == "long":
        exit_price = reference * (ONE - SLIPPAGE_RATE)
    else:
        exit_price = reference * (ONE + SLIPPAGE_RATE)

    gross_pnl = calculate_gross_pnl(trade, exit_price)

    exit_fee = exit_price * quantity * FEE_RATE
    funding_fee = D(trade.funding_fee or ZERO)

    # 入场手续费已经在开仓时扣除
    account = get_account(db)

    account.realized_pnl = (
        D(account.realized_pnl)
        + gross_pnl
        - exit_fee
        - funding_fee
    )

    trade.exit_price = exit_price
    trade.exit_fee = exit_fee
    trade.slippage_cost = (
        D(trade.slippage_cost or ZERO)
        + abs(exit_price - reference) * quantity
    )

    trade.realized_pnl = (
        gross_pnl
        - D(trade.entry_fee or ZERO)
        - exit_fee
        - funding_fee
    )

    trade.status = "closed"
    trade.exit_reason = reason
    trade.closed_at = utc_now()

    return {
        "trade_id": trade.id,
        "symbol": trade.symbol,
        "side": trade.side,
        "exit_price": str(exit_price),
        "gross_pnl": str(gross_pnl),
        "net_pnl": str(trade.realized_pnl),
        "reason": reason,
    }


def close_position(
    trade_id,
    exit_price,
    reason="手动模拟平仓",
):
    """平掉指定模拟持仓。"""

    db = SessionLocal()

    try:
        trade = (
            db.query(PaperTrade)
            .filter(PaperTrade.id == trade_id)
            .first()
        )

        if trade is None or trade.status != "open":
            raise ValueError("找不到有效的未平仓交易")

        result = _close_trade(
            db,
            trade,
            exit_price,
            reason,
        )

        refresh_account(db)

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def update_prices(prices):
    """更新模拟行情并检查止盈止损。"""

    db = SessionLocal()

    try:
        closed_trades = []
        trades = get_open_trades(db)

        for trade in trades:
            if trade.symbol not in prices:
                continue

            price = D(prices[trade.symbol])

            if price <= ZERO:
                raise ValueError("行情价格必须大于零")

            stop = D(trade.stop_loss)
            target = D(trade.take_profit)

            reason = None

            if trade.side == "long":
                if price <= stop:
                    reason = "触发模拟止损"
                elif price >= target:
                    reason = "触发模拟止盈"

            elif trade.side == "short":
                if price >= stop:
                    reason = "触发模拟止损"
                elif price <= target:
                    reason = "触发模拟止盈"

            if reason:
                result = _close_trade(
                    db,
                    trade,
                    price,
                    reason,
                )
                closed_trades.append(result)

        account = refresh_account(db, prices)

        db.commit()

        return {
            "closed_trades": closed_trades,
            "equity": str(account.equity),
            "available_balance": str(account.available_balance),
            "margin_used": str(account.margin_used),
            "unrealized_pnl": str(account.unrealized_pnl),
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def get_open_positions():
    """查询当前所有未平仓模拟交易。"""

    db = SessionLocal()

    try:
        trades = get_open_trades(db)

        return [
            {
                "trade_id": trade.id,
                "symbol": trade.symbol,
                "side": trade.side,
                "entry_price": str(trade.entry_price),
                "quantity": str(trade.quantity),
                "stop_loss": str(trade.stop_loss),
                "take_profit": str(trade.take_profit),
                "margin_used": str(trade.margin_used),
            }
            for trade in trades
        ]

    finally:
        db.close()