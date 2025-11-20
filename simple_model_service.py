"""
简化的模型服务 - 避免复杂的模型加载问题
"""
import logging
import random
from typing import List, Dict, Any, Optional
import numpy as np

logger = logging.getLogger(__name__)

class SimpleModelService:
    """简化的模型服务"""

    def __init__(self, model_path: str = None):
        self.model_path = model_path
        self.model_loaded = False

        logger.info(f"使用简化模型服务，模型路径: {model_path}")

        # 模拟一些食物数据
        self.food_data = {
            '早餐': ['小米粥', '豆浆', '包子', '油条', '鸡蛋', '牛奶', '燕麦', '面包'],
            '午餐': ['米饭', '面条', '饺子', '炒菜', '汤', '肉类', '蔬菜', '豆腐'],
            '晚餐': ['粥', '面条', '饺子', '小炒', '汤', '蔬菜', '水果', '豆浆']
        }

    def recommend_foods(self, user_id: int, num_foods: int = 5,
                       meal_type: str = '午餐', health_goal: str = '保持健康') -> List[str]:
        """
        简化的食物推荐

        Args:
            user_id: 用户ID
            num_foods: 推荐食物数量
            meal_type: 餐次类型
            health_goal: 健康目标

        Returns:
            推荐食物列表
        """
        try:
            # 根据餐次类型选择食物
            base_foods = self.food_data.get(meal_type, self.food_data['午餐'])

            # 简单的随机推荐（在实际应用中会基于用户偏好和营养需求）
            if len(base_foods) >= num_foods:
                recommended = random.sample(base_foods, num_foods)
            else:
                recommended = base_foods + random.sample(
                    ['苹果', '香蕉', '酸奶', '坚果', '水果'],
                    num_foods - len(base_foods)
                )

            logger.info(f"为用户 {user_id} 推荐 {num_foods} 种 {meal_type} 食物")
            return recommended

        except Exception as e:
            logger.error(f"推荐食物失败: {e}")
            return self.food_data['午餐'][:num_foods]

    def analyze_nutrition(self, foods: List[str]) -> Dict[str, Any]:
        """
        简化的营养分析

        Args:
            foods: 食物列表

        Returns:
            营养分析结果
        """
        # 模拟营养数据
        base_calories = len(foods) * random.randint(150, 300)
        base_protein = len(foods) * random.randint(5, 20)
        base_fat = len(foods) * random.randint(3, 15)
        base_carbs = len(foods) * random.randint(20, 50)

        return {
            'calories': base_calories,
            'protein': base_protein,
            'fat': base_fat,
            'carbs': base_carbs,
            'fiber': len(foods) * random.randint(2, 8),
            'score': min(100, max(60, random.randint(70, 95))),
            'recommendations': [
                '营养均衡，继续保持',
                '建议多吃蔬菜',
                '适量补充蛋白质'
            ][:random.randint(1, 3)]
        }

    def get_user_preferences(self, user_id: int) -> Dict[str, Any]:
        """获取用户偏好（模拟）"""
        return {
            'favorite_foods': random.sample(self.food_data['午餐'], 3),
            'allergic_foods': [],
            'health_goal': random.choice(['减重', '增肌', '保持健康', '改善体质']),
            'dietary_restrictions': [],
            'taste_preference': random.choice(['清淡', '中等', '重口味'])
        }

# 全局模型服务实例
model_service = None

def get_model_service():
    """获取模型服务实例"""
    global model_service
    if model_service is None:
        model_service = SimpleModelService()
    return model_service

def initialize_model_service():
    """初始化模型服务"""
    try:
        from pathlib import Path
        model_path = Path(__file__).parent.parent.parent / 'best_model.pth'
        model_service = SimpleModelService(str(model_path))
        logger.info("简化模型服务初始化成功")
        return model_service
    except Exception as e:
        logger.error(f"模型服务初始化失败: {e}")
        return SimpleModelService()