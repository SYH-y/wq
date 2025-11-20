#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import io
from dotenv import load_dotenv

# 修复Windows控制台编码问题
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 加载环境变量
load_dotenv()

def main():
    """启动应用"""
    print("启动智能饮食推荐系统...")

    # 检查环境变量
    required_vars = ['SECRET_KEY']
    for var in required_vars:
        if not os.getenv(var):
            print(f"错误: {var} 环境变量未设置")
            sys.exit(1)

    print("环境变量检查通过")

    # 检查数据库连接
    try:
        from src.config import DB_CONFIG
        db_info = DB_CONFIG['url'].split('@')[1] if '@' in DB_CONFIG['url'] else 'SQLite'
        print(f"数据库: {db_info}")
    except Exception as e:
        print(f"数据库配置警告: {e}")

    # 设置环境
    os.environ['FLASK_ENV'] = 'development'
    os.environ['FLASK_DEBUG'] = 'False'

    # 导入并启动应用
    try:
        from src.web.run import app
        print("应用加载成功")
        print("访问地址: http://127.0.0.1:5000")
        print("安全模式已启用")
        print("=" * 50)

        app.run(
            debug=False,
            host='127.0.0.1',
            port=5000,
            use_reloader=False
        )

    except Exception as e:
        print(f"启动失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == '__main__':
    main()
