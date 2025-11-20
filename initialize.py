"""
系统初始化脚本
"""
import logging
import logging.config
from pathlib import Path
import pandas as pd
from src.config import LOGGING_CONFIG, DATA_DIR, MODEL_DIR
from src.db.database import DatabaseManager
from src.db.init_db import init_db

# 配置日志
logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)

def setup_directories():
    """创建必要的目录"""
    logger.info("创建系统目录...")
    directories = [
        DATA_DIR,
        MODEL_DIR,
        DATA_DIR / 'raw',
        DATA_DIR / 'processed',
        MODEL_DIR / 'checkpoints'
    ]
    
    for dir_path in directories:
        dir_path.mkdir(parents=True, exist_ok=True)
        logger.info(f"创建目录: {dir_path}")

def import_food_data():
    """导入食物数据"""
    logger.info("导入食物数据...")
    
    # 读取CSV文件
    try:
        df = pd.read_csv(DATA_DIR / 'foundation_foods_chinese.csv')
        logger.info(f"成功读取食物数据: {len(df)} 条记录")
        
        # 连接数据库
        db = DatabaseManager()
        
        # 将数据转换为数据库格式并导入
        for _, row in df.iterrows():
            food_data = {
                'name': row['食物名称(中文)'],
                'category': row.get('食物类别', '其他'),
                'energy': row['能量(千卡)'],
                'protein': row['蛋白质(克)'],
                'fat': row['脂肪(克)'],
                'carbs': row['碳水化合物(克)'],
                'fiber': row.get('膳食纤维(克)', 0),
                'vitamins': {
                    'A': row.get('维生素A(μg)', 0),
                    'C': row.get('维生素C(mg)', 0),
                    'E': row.get('维生素E(mg)', 0),
                    'B1': row.get('硫胺素(mg)', 0),
                    'B2': row.get('核黄素(mg)', 0),
                    'B3': row.get('烟酸(mg)', 0)
                },
                'minerals': {
                    'Ca': row.get('钙(mg)', 0),
                    'Fe': row.get('铁(mg)', 0),
                    'Zn': row.get('锌(mg)', 0),
                    'K': row.get('钾(mg)', 0),
                    'Na': row.get('钠(mg)', 0),
                    'Se': row.get('硒(μg)', 0)
                },
                'health_score': row.get('健康指数', 0)
            }
            
            db.add_food(food_data)
            
        logger.info("食物数据导入完成")
        
    except Exception as e:
        logger.error(f"导入食物数据失败: {str(e)}")
        raise

def initialize_system():
    """初始化整个系统"""
    try:
        logger.info("开始系统初始化...")
        
        # 1. 创建目录
        setup_directories()
        
        # 2. 初始化数据库
        init_db()
        
        # 3. 导入基础数据
        import_food_data()
        
        logger.info("系统初始化完成")
        
    except Exception as e:
        logger.error(f"系统初始化失败: {str(e)}")
        raise

if __name__ == '__main__':
    initialize_system()