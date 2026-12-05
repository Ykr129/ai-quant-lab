
from decimal import Decimal, InvalidOperation


ZERO = Decimal("0")
ONE = Decimal("1")

# 第一版模拟风险比例：账户权益的 0.5%
DEFAULT_RISK_PCT = Decimal("0.005")

# 第一版只允许 1 倍模拟杠杆
MAX_SIMULATED_LEVERAGE = Decimal("1.0")


def calculate_position_size(
    entry_price,
    stop_loss,
    equity,
    available_balance,
    risk_pct=DEFAULT_RISK_PCT,
):
    """计算模拟交易仓位，不执行任何交易。"""

    try:
        entry = Decimal(str(entry_price))
        stop = Decimal(str(stop_loss))
        account_equity = Decimal(str(equity))
        available = Decimal(str(available_balance))
        risk_rate = Decimal(str(risk_pct))
    except (InvalidOperation, ValueError):
        raise ValueError("输入参数必须是有效数字")

    if entry <= ZERO or stop <= ZERO:
        raise ValueError("入场价格和止损价格必须大于零")

    if entry == stop:
        raise ValueError("入场价格不能等于止损价格")

    if account_equity <= ZERO:
        raise ValueError("账户权益必须大于零")

    if available <= ZERO:
        raise ValueError("可用余额必须大于零")

    if risk_rate <= ZERO or risk_rate > Decimal("0.01"):
        raise ValueError("风险比例必须大于零且不超过1%")

    # 计算单个单位的价格风险
    price_risk = abs(entry - stop)

    # 计算允许承担的模拟风险金额
    risk_amount = account_equity * risk_rate

    # 根据止损距离计算理论仓位
    quantity = risk_amount / price_risk

    # 计算理论仓位价值
    theoretical_notional = quantity * entry

    # 第一版限制为1倍模拟杠杆
    max_notional = min(
        available * MAX_SIMULATED_LEVERAGE,
        account_equity * MAX_SIMULATED_LEVERAGE,
    )

    # 限制实际模拟仓位价值
    notional = min(theoretical_notional, max_notional)

    # 重新计算最终数量
    quantity = notional / entry

    # 第一版1倍模拟杠杆下，保证金等于仓位价值
    margin_required = notional

    # 计算最终止损风险金额
    actual_risk = quantity * price_risk

    return {
        "entry_price": entry,
        "stop_loss": stop,
        "quantity": quantity,
        "notional": notional,
        "risk_amount": actual_risk,
        "risk_limit": risk_amount,
        "margin_required": margin_required,
        "simulated_leverage": ONE,
        "risk_pct": risk_rate * Decimal("100"),
    }