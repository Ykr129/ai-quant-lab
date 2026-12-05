from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    Numeric,
    Text,
    UniqueConstraint,
    Index,
)

from app.database.connection import Base


def utc_now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ==========================================
# 1. 行情数据表
# ==========================================

class MarketCandle(Base):
    __tablename__ = "market_candles"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(30), nullable=False)
    timeframe = Column(String(10), nullable=False)

    open_time = Column(DateTime, nullable=False)
    close_time = Column(DateTime, nullable=True)

    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, nullable=False)

    created_at = Column(DateTime, default=utc_now)

    __table_args__ = (
        UniqueConstraint(
            "symbol",
            "timeframe",
            "open_time",
            name="uq_market_candle",
        ),
        Index(
            "idx_candle_symbol_time",
            "symbol",
            "timeframe",
            "open_time",
        ),
    )


# ==========================================
# 2. 模拟交易记录表
# ==========================================

class PaperTrade(Base):
    __tablename__ = "paper_trades"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(30), nullable=False)

    # 仅用于模拟研究
    side = Column(String(10), nullable=False)
    status = Column(String(20), default="open", nullable=False)

    entry_price = Column(Numeric(20, 8), nullable=False)
    exit_price = Column(Numeric(20, 8), nullable=True)
    quantity = Column(Numeric(20, 8), nullable=False)

    stop_loss = Column(Numeric(20, 8), nullable=True)
    take_profit = Column(Numeric(20, 8), nullable=True)
    initial_stop_loss = Column(Numeric(20, 8), nullable=True)

    leverage = Column(Numeric(10, 4), default=1.0, nullable=False)
    margin_used = Column(Numeric(20, 8), default=0, nullable=False)
    risk_amount = Column(Numeric(20, 8), default=0, nullable=False)

    liquidation_price_estimate = Column(
        Numeric(20, 8),
        nullable=True,
    )

    entry_fee = Column(Numeric(20, 8), default=0)
    exit_fee = Column(Numeric(20, 8), default=0)
    slippage_cost = Column(Numeric(20, 8), default=0)
    funding_fee = Column(Numeric(20, 8), default=0)

    realized_pnl = Column(Numeric(20, 8), default=0)

    strategy_name = Column(String(100), nullable=True)
    entry_reason = Column(Text, nullable=True)
    exit_reason = Column(Text, nullable=True)

    opened_at = Column(DateTime, default=utc_now)
    closed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utc_now)

    __table_args__ = (
        Index(
            "idx_trade_symbol_status",
            "symbol",
            "status",
        ),
    )


# ==========================================
# 3. 交易信号记录表
# ==========================================

class TradingSignal(Base):
    __tablename__ = "trading_signals"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(30), nullable=False)
    timeframe = Column(String(10), nullable=False)

    signal_type = Column(String(20), nullable=False)
    confidence = Column(Float, nullable=True)
    price = Column(Float, nullable=False)

    strategy_name = Column(String(100), nullable=True)
    reason = Column(Text, nullable=True)

    created_at = Column(DateTime, default=utc_now)


# ==========================================
# 4. 模拟账户资金记录表
# ==========================================

class AccountSnapshot(Base):
    __tablename__ = "account_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    currency = Column(String(20), default="USDT")

    initial_balance = Column(Numeric(20, 8), nullable=False)
    available_balance = Column(Numeric(20, 8), nullable=False)
    equity = Column(Numeric(20, 8), nullable=False)

    realized_pnl = Column(Numeric(20, 8), default=0)
    unrealized_pnl = Column(Numeric(20, 8), default=0)

    peak_equity = Column(Numeric(20, 8), nullable=True)
    max_drawdown_pct = Column(Numeric(10, 4), default=0)
    margin_used = Column(Numeric(20, 8), default=0)