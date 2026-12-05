from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# 数据库存储目录
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# SQLite数据库路径
DATABASE_PATH = DATA_DIR / "ai_quant_lab.db"

DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"

# 创建数据库引擎
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    echo=False,
)

# 创建数据库会话
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# 数据模型基础类
Base = declarative_base()


def get_db():
    """获取数据库会话。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """初始化数据库表结构。"""
    Base.metadata.create_all(bind=engine)