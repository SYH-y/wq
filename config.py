"""
系统配置
"""
from pathlib import Path

# 基础路径配置
BASE_DIR = Path(__file__).parent.parent.absolute()
DATA_DIR = BASE_DIR / 'data'
MODEL_DIR = BASE_DIR / 'models'
LOG_DIR = BASE_DIR / 'logs'
CACHE_DIR = BASE_DIR / 'cache'

# 创建必要的目录
for dir_path in [DATA_DIR, MODEL_DIR, LOG_DIR, CACHE_DIR]:
    dir_path.mkdir(exist_ok=True)

# 数据库配置 - 使用环境变量
import os
from urllib.parse import quote

DB_USER = os.getenv('DB_USER', 'root')
DB_PASSWORD = os.getenv('DB_PASSWORD', '')
DB_HOST = os.getenv('DB_HOST', 'localhost')
DB_NAME = os.getenv('DB_NAME', 'diet_recommendation')
DB_CHARSET = os.getenv('DB_CHARSET', 'utf8mb4')

# 安全检查
if not DB_PASSWORD:
    raise ValueError("数据库密码未设置！请在环境变量中设置 DB_PASSWORD")

DB_CONFIG = {
    'url': f'mysql+pymysql://{quote(DB_USER)}:{quote(DB_PASSWORD)}@{DB_HOST}/{DB_NAME}?charset={DB_CHARSET}'
}

# 缓存配置
CACHE_CONFIG = {
    'type': 'redis',  # 可选：'redis', 'memory', 'file'
    'redis': {
        'host': 'localhost',
        'port': 6379,
        'db': 0,
        'password': None,
        'prefix': 'diet_recommendation:'
    },
    'memory': {
        'max_size': 1000,  # 最大缓存条目数
        'ttl': 3600       # 默认过期时间（秒）
    },
    'file': {
        'path': str(CACHE_DIR),
        'ttl': 86400      # 默认过期时间（秒）
    }
}

# 模型配置
MODEL_CONFIG = {
    'menu_generator': {
        'num_foods': 1000,  # 食物总数（根据实际数据调整）
        'num_user_features': 128,
        'embedding_dim': 256,
        'hidden_dims': [512, 256, 128],
        'num_attention_heads': 8,
        'dropout': 0.1
    },
    'nutrition_assessment': {
        'input_dim': 128,
        'hidden_dims': [256, 128, 64],
        'num_heads': 4,
        'dropout': 0.1,
        'nutrients': [
            'energy', 'protein', 'fat', 'carbs', 'fiber',
            'vitamin_a', 'vitamin_c', 'vitamin_d', 'calcium',
            'iron', 'zinc'
        ],
        'recommendation_types': [
            'increase_protein',
            'reduce_fat',
            'add_fiber',
            'balance_vitamins',
            'control_calories'
        ]
    }
}

# 训练配置
TRAINING_CONFIG = {
    'batch_size': 32,
    'learning_rate': 0.001,
    'num_epochs': 100,
    'early_stopping_patience': 10,
    'validation_split': 0.2
}

# 推荐系统配置
RECOMMENDER_CONFIG = {
    'min_items_per_meal': 3,
    'max_items_per_meal': 5,
    'temperature': 0.8,
    'diversity_weight': 0.3,
    'nutrition_weight': 0.4,
    'preference_weight': 0.3
}

# 反馈系统配置
FEEDBACK_CONFIG = {
    # 评分范围
    'rating': {
        'min': 1,
        'max': 5
    },
    
    # 反馈权重
    'weights': {
        'taste': 0.3,       # 口味评分权重
        'portion': 0.2,     # 份量评分权重
        'nutrition': 0.3,   # 营养评分权重
        'freshness': 0.2    # 新鲜度评分权重
    },
    
    # 偏好调整
    'preference': {
        'positive': 0.2,    # 正面反馈调整系数
        'negative': 0.3,    # 负面反馈调整系数
        'threshold': 0.5    # 偏好更新阈值
    },
    
    # 时间窗口(天)
    'windows': {
        'recent': 7,        # 最近反馈
        'medium': 30,       # 中期反馈
        'long': 90         # 长期反馈
    },
    
    # 缓存配置
    'cache': {
        'ttl': 3600,       # 缓存时间(秒)
        'version': '1.0'   # 缓存版本号
    }
}

# 营养素参考值配置
NUTRITION_REFERENCE = {
    'energy': {
        'unit': 'kcal',
        'male': {'min': 2000, 'max': 2500},
        'female': {'min': 1800, 'max': 2200}
    },
    'protein': {
        'unit': 'g',
        'male': {'min': 56, 'max': 120},
        'female': {'min': 46, 'max': 100}
    },
    'fat': {
        'unit': 'g',
        'male': {'min': 44, 'max': 77},
        'female': {'min': 40, 'max': 70}
    },
    'carbs': {
        'unit': 'g',
        'male': {'min': 225, 'max': 325},
        'female': {'min': 200, 'max': 300}
    },
    'fiber': {
        'unit': 'g',
        'both': {'min': 25, 'max': 35}
    }
}

# 日志配置
LOGGING_CONFIG = {
    'version': 1,
    'formatters': {
        'standard': {
            'format': '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
        }
    },
    'handlers': {
        'file': {
            'class': 'logging.FileHandler',
            'filename': str(LOG_DIR / 'diet_system.log'),
            'formatter': 'standard'
        },
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': 'standard'
        }
    },
    'root': {
        'handlers': ['file', 'console'],
        'level': 'INFO'
    }
}