from app.database.connection import Base, engine
from app.database import models


def initialize_database():
    """创建 AI Quant Lab 所需的数据库表。"""

    Base.metadata.create_all(bind=engine)

    print("================================")
    print("AI Quant Lab 数据库初始化完成")
    print("================================")

    for table_name in Base.metadata.tables:
        print(f"已创建数据表：{table_name}")


if __name__ == "__main__":
    initialize_database()