import os
from dotenv import load_dotenv

# 加载 .env 环境变量（若存在）
load_dotenv()

# 可设置环境变量以切换数据库/密钥等
os.environ.setdefault('SECRET_KEY', os.getenv('SECRET_KEY', 'a-very-secret-key'))
os.environ.setdefault('DATABASE_URL', os.getenv('DATABASE_URL', 'mysql+pymysql://root:123456@localhost/diet_recommendation?charset=utf8mb4'))

from run import app as application  # WSGI 入口


