"""
模型训练脚本
"""
import pandas as pd
import numpy as np
import torch
from pathlib import Path
import logging
import logging.config
import click
from sqlalchemy import create_engine
from typing import Tuple, Optional

from config import (
    DB_CONFIG, MODEL_CONFIG, TRAINING_CONFIG,
    LOGGING_CONFIG, DATA_DIR, MODEL_DIR
)
from models.recommender import FoodRecommender, ModelTrainer
from features.user_processor import UserFeatureProcessor
from features.food_processor import FoodFeatureProcessor
from data.dataloader import create_dataloaders

# 配置日志
logging.config.dictConfig(LOGGING_CONFIG)
logger = logging.getLogger(__name__)

def load_data() -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    从数据库加载数据
    
    Returns:
        用户数据、食物数据和用户-食物交互数据
    """
    engine = create_engine(DB_CONFIG['url'])
    
    logger.info("从数据库加载数据...")
    users_df = pd.read_sql('SELECT * FROM users', engine)
    foods_df = pd.read_sql('SELECT * FROM foods', engine)
    interactions_df = pd.read_sql('SELECT * FROM user_food_interactions', engine)
    
    return users_df, foods_df, interactions_df

def prepare_training_data(
    users_df: pd.DataFrame,
    foods_df: pd.DataFrame,
    interactions_df: pd.DataFrame,
    user_processor: UserFeatureProcessor,
    food_processor: FoodFeatureProcessor
) -> Tuple[torch.utils.data.DataLoader, torch.utils.data.DataLoader]:
    """
    准备训练数据
    
    Args:
        users_df: 用户数据
        foods_df: 食物数据
        interactions_df: 交互数据
        user_processor: 用户特征处理器
        food_processor: 食物特征处理器
        
    Returns:
        训练数据加载器和验证数据加载器
    """
    logger.info("处理用户特征...")
    user_features = user_processor.fit_transform(users_df)
    
    logger.info("处理食物特征...")
    food_processor.fit(foods_df)
    
    # 准备训练样本
    logger.info("准备训练样本...")
    samples = []
    for _, row in interactions_df.iterrows():
        user_id = row['user_id']
        food_id = row['food_id']
        rating = row['rating']
        
        # 获取用户特征
        user_idx = users_df[users_df['id'] == user_id].index[0]
        user_feat = user_features[user_idx]
        
        # 获取食物索引
        food_name = foods_df[foods_df['id'] == food_id]['name'].iloc[0]
        food_idx = food_processor.get_food_index(food_name)
        
        samples.append({
            'user_features': user_feat,
            'food_index': food_idx,
            'rating': rating
        })
    
    # 转换为numpy数组
    user_feats = np.array([s['user_features'] for s in samples])
    food_indices = np.array([[s['food_index']] for s in samples])
    ratings = np.array([s['rating'] for s in samples])
    
    # 创建数据加载器
    train_loader, val_loader = create_dataloaders(
        user_features=user_feats,
        food_indices=food_indices,
        labels=ratings
    )
    
    return train_loader, val_loader

@click.command()
@click.option('--epochs', default=TRAINING_CONFIG['num_epochs'], help='训练轮数')
@click.option('--batch-size', default=TRAINING_CONFIG['batch_size'], help='批次大小')
@click.option('--learning-rate', default=TRAINING_CONFIG['learning_rate'], help='学习率')
def train(epochs: int, batch_size: int, learning_rate: float):
    """训练推荐模型"""
    try:
        # 加载数据
        users_df, foods_df, interactions_df = load_data()
        
        # 创建特征处理器
        user_processor = UserFeatureProcessor()
        food_processor = FoodFeatureProcessor()
        
        # 准备训练数据
        train_loader, val_loader = prepare_training_data(
            users_df, foods_df, interactions_df,
            user_processor, food_processor
        )
        
        # 创建模型
        model = FoodRecommender(
            num_foods=MODEL_CONFIG['menu_generator']['num_foods'],
            num_user_features=user_processor.get_feature_dim(),
            embedding_dim=MODEL_CONFIG['menu_generator']['embedding_dim'],
            hidden_dims=MODEL_CONFIG['menu_generator']['hidden_dims'],
            num_attention_heads=MODEL_CONFIG['menu_generator']['num_attention_heads'],
            dropout=MODEL_CONFIG['menu_generator']['dropout']
        )
        
        # 创建训练器
        trainer = ModelTrainer(
            model=model,
            optimizer=torch.optim.Adam(
                model.parameters(),
                lr=learning_rate
            )
        )
        
        # 训练模型
        logger.info("开始训练...")
        history = trainer.train(
            train_loader=train_loader,
            val_loader=val_loader,
            epochs=epochs
        )
        
        # 保存特征处理器
        logger.info("保存特征处理器...")
        import joblib
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        joblib.dump(user_processor, DATA_DIR / 'user_processor.joblib')
        joblib.dump(food_processor, DATA_DIR / 'food_processor.joblib')
        
        logger.info("训练完成！")
        
    except Exception as e:
        logger.exception("训练过程中发生错误")
        raise

if __name__ == '__main__':
    train()