import pymysql
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# conn = pymysql.connect(host='rm-uf6p7764dt35a3o58o.mysql.rds.aliyuncs.com',
#                        port=3306,
#                        user='starbaba',
#                        passwd='9C532C1E7D27EE70a',
#                        database='tool_activity',
#                        charset='utf8'
#                        )

engine = create_engine(
    "mysql+pymysql://starbaba:9C532C1E7D27EE70a@rm-uf6p7764dt35a3o58o.mysql.rds.aliyuncs.com:3306/tool_activity?charset=utf8",
    max_overflow=5,
    echo=True)

Session = sessionmaker(bind=engine)
session = Session()
Base = declarative_base()

# cursor = conn.cursor()
