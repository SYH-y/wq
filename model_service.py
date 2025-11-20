"""
深度学习模型服务
用于加载训练好的模型并进行菜单生成推理
"""
import torch
import numpy as np
from pathlib import Path
import sys
import logging

# 添加父目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent))

try:
    from models.recommender import FoodRecommender
except ImportError:
    FoodRecommender = None

# 用户和食物处理器是可选的
try:
    from features.user_processor import UserFeatureProcessor
except ImportError:
    UserFeatureProcessor = None

try:
    from features.food_processor import FoodProcessor
except ImportError:
    FoodProcessor = None

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ModelService:
    """模型推理服务"""
    
    def __init__(self, model_path=None):
        """
        初始化模型服务
        
        Args:
            model_path: 模型文件路径，默认使用best_model.pth
        """
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        self.model = None
        self.user_processor = UserFeatureProcessor() if UserFeatureProcessor else None
        self.food_processor = FoodProcessor() if FoodProcessor else None
        self.model_loaded = False
        
        # 设置模型路径
        if model_path is None:
            # 尝试从项目根目录加载
            base_path = Path(__file__).parent.parent.parent
            model_path = base_path / 'best_model.pth'
            if not model_path.exists():
                model_path = base_path / 'final_model.pth'
        
        self.model_path = model_path
        logger.info(f"模型路径: {self.model_path}")
        
    def load_model(self, num_foods=3669, num_user_features=50):
        """
        加载训练好的模型
        
        Args:
            num_foods: 食物数量
            num_user_features: 用户特征维度
        """
        try:
            if not FoodRecommender:
                logger.warning("FoodRecommender类未找到，无法加载模型")
                return False
            
            # 初始化模型
            self.model = FoodRecommender(
                num_foods=num_foods,
                num_user_features=num_user_features,
                embedding_dim=128,
                hidden_dims=[256, 128],
                num_attention_heads=4,
                dropout=0.1
            )
            
            # 加载模型权重
            if Path(self.model_path).exists():
                checkpoint = torch.load(self.model_path, map_location=self.device)
                
                # 处理不同的checkpoint格式
                if isinstance(checkpoint, dict):
                    if 'model_state_dict' in checkpoint:
                        self.model.load_state_dict(checkpoint['model_state_dict'])
                    elif 'state_dict' in checkpoint:
                        self.model.load_state_dict(checkpoint['state_dict'])
                    else:
                        self.model.load_state_dict(checkpoint)
                else:
                    self.model.load_state_dict(checkpoint)
                
                self.model.to(self.device)
                self.model.eval()
                self.model_loaded = True
                logger.info(f"成功加载模型: {self.model_path}")
                return True
            else:
                logger.warning(f"模型文件不存在: {self.model_path}")
                return False
                
        except Exception as e:
            logger.error(f"加载模型失败: {str(e)}")
            return False
    
    def extract_user_features(self, user_profile):
        """
        从用户配置中提取特征
        
        Args:
            user_profile: 用户配置字典
            
        Returns:
            numpy array: 用户特征向量
        """
        # 基本特征
        features = []
        
        # 年龄 (归一化到0-1)
        age = user_profile.get('age', 30)
        features.append(age / 100.0)
        
        # 性别 (0: 女, 1: 男)
        gender = 1 if user_profile.get('gender', 'male') == 'male' else 0
        features.append(gender)
        
        # 身高 (归一化)
        height = user_profile.get('height', 170)
        features.append(height / 220.0)
        
        # 体重 (归一化)
        weight = user_profile.get('weight', 65)
        features.append(weight / 150.0)
        
        # BMI
        bmi = weight / ((height / 100) ** 2)
        features.append(bmi / 35.0)
        
        # 活动强度 (0-4)
        activity_map = {'sedentary': 0, 'light': 1, 'moderate': 2, 'active': 3, 'very_active': 4}
        activity = activity_map.get(user_profile.get('activity_level', 'moderate'), 2)
        features.append(activity / 4.0)
        
        # 健康目标 (one-hot)
        goals = ['maintain', 'lose_weight', 'gain_weight', 'muscle_building', 'heart', 'brain']
        user_goal = user_profile.get('goal', 'maintain')
        for goal in goals:
            features.append(1.0 if user_goal == goal else 0.0)
        
        # 预算等级 (0-4)
        budget_map = {'budget': 0, 'low': 1, 'medium': 2, 'high': 3, 'premium': 4}
        budget = budget_map.get(user_profile.get('budget', 'medium'), 2)
        features.append(budget / 4.0)
        
        # 口味偏好 (one-hot)
        tastes = ['light', 'normal', 'spicy', 'sweet', 'sour']
        user_taste = user_profile.get('taste', 'normal')
        for taste in tastes:
            features.append(1.0 if user_taste == taste else 0.0)
        
        # 烹饪技能 (0-3)
        skill_map = {'beginner': 0, 'intermediate': 1, 'advanced': 2, 'expert': 3}
        skill = skill_map.get(user_profile.get('cooking_skill', 'intermediate'), 1)
        features.append(skill / 3.0)
        
        # 特殊需求 (one-hot)
        special_needs = ['none', 'vegetarian', 'vegan', 'gluten_free', 'low_sodium', 'diabetic']
        user_special = user_profile.get('special', 'none')
        for need in special_needs:
            features.append(1.0 if user_special == need else 0.0)
        
        # 菜系偏好 (one-hot)
        cuisines = ['mixed', 'chinese', 'western', 'japanese', 'korean']
        user_cuisine = user_profile.get('cuisine', 'mixed')
        for cuisine in cuisines:
            features.append(1.0 if user_cuisine == cuisine else 0.0)
        
        # 用餐时间偏好 (one-hot)
        timings = ['regular', 'intermittent', 'snack', 'late_dinner']
        user_timing = user_profile.get('meal_timing', 'regular')
        for timing in timings:
            features.append(1.0 if user_timing == timing else 0.0)
        
        # 填充或截断到固定长度
        target_len = 50
        if len(features) < target_len:
            features.extend([0.0] * (target_len - len(features)))
        else:
            features = features[:target_len]
        
        return np.array(features, dtype=np.float32)
    
    def recommend_foods(self, user_profile, candidate_food_ids, selected_food_ids=None, top_k=10):
        """
        使用模型推荐食物
        
        Args:
            user_profile: 用户配置字典
            candidate_food_ids: 候选食物ID列表
            selected_food_ids: 已选择的食物ID列表
            top_k: 返回top k个推荐
            
        Returns:
            list: 推荐的食物ID列表
        """
        if not self.model_loaded:
            logger.warning("模型未加载，使用随机推荐")
            return np.random.choice(candidate_food_ids, size=min(top_k, len(candidate_food_ids)), replace=False).tolist()
        
        try:
            with torch.no_grad():
                # 提取用户特征
                user_features = self.extract_user_features(user_profile)
                user_tensor = torch.FloatTensor(user_features).unsqueeze(0).to(self.device)
                
                # 准备候选食物
                candidate_tensor = torch.LongTensor(candidate_food_ids).unsqueeze(0).to(self.device)
                
                # 准备已选择的食物
                selected_tensor = None
                if selected_food_ids and len(selected_food_ids) > 0:
                    selected_tensor = torch.LongTensor(selected_food_ids).unsqueeze(0).to(self.device)
                
                # 模型推理
                scores, _ = self.model(user_tensor, candidate_tensor, selected_tensor)
                scores = scores.squeeze(0).cpu().numpy()
                
                # 获取top k
                top_indices = np.argsort(scores)[-top_k:][::-1]
                recommended_ids = [candidate_food_ids[i] for i in top_indices]
                
                return recommended_ids
                
        except Exception as e:
            logger.error(f"模型推理失败: {str(e)}")
            # 降级为随机推荐
            return np.random.choice(candidate_food_ids, size=min(top_k, len(candidate_food_ids)), replace=False).tolist()


# 全局模型服务实例
_model_service = None

def get_model_service():
    """获取全局模型服务实例"""
    global _model_service
    if _model_service is None:
        _model_service = ModelService()
        # 尝试加载模型
        _model_service.load_model()
    return _model_service

