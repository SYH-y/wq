"""
推荐系统评估模块
"""
import numpy as np
import pandas as pd
from typing import List, Dict, Tuple
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
import logging
from sklearn.metrics import ndcg_score, precision_score, recall_score
from scipy.spatial.distance import pdist, squareform

from config import (
    DB_CONFIG, RECOMMENDER_CONFIG, NUTRITION_REFERENCE,
    MODEL_CONFIG, DATA_DIR, MODEL_DIR
)
from features.food_processor import FoodFeatureProcessor
from features.user_processor import UserFeatureProcessor

logger = logging.getLogger(__name__)

class RecommendationEvaluator:
    """推荐系统评估器"""
    
    def __init__(self):
        """初始化评估器"""
        # 创建数据库连接
        self.engine = create_engine(DB_CONFIG['url'])
        
        # 加载特征处理器
        self.user_processor = UserFeatureProcessor()
        self.food_processor = FoodFeatureProcessor()
        
    def calculate_rating_metrics(self,
                              true_ratings: np.ndarray,
                              pred_ratings: np.ndarray,
                              k: int = None) -> Dict[str, float]:
        """
        计算评分相关的评估指标
        
        Args:
            true_ratings: 真实评分
            pred_ratings: 预测评分
            k: 取Top-K项进行评估
            
        Returns:
            评估指标字典
        """
        if k is not None:
            # 获取预测评分最高的k个项的索引
            top_k_idx = np.argpartition(pred_ratings, -k)[-k:]
            true_ratings = true_ratings[top_k_idx]
            pred_ratings = pred_ratings[top_k_idx]
            
        metrics = {}
        
        # 计算NDCG (归一化折损累积增益)
        try:
            ndcg = ndcg_score([true_ratings], [pred_ratings])
            metrics['ndcg'] = float(ndcg)
        except Exception as e:
            logger.warning(f"计算NDCG时发生错误: {str(e)}")
            metrics['ndcg'] = None
            
        # 计算Precision@k和Recall@k
        # 将评分转换为二值标签（例如，评分≥4认为是相关的）
        threshold = 4.0
        true_binary = (true_ratings >= threshold).astype(int)
        pred_binary = (pred_ratings >= threshold).astype(int)
        
        try:
            precision = precision_score(true_binary, pred_binary)
            recall = recall_score(true_binary, pred_binary)
            
            metrics['precision'] = float(precision)
            metrics['recall'] = float(recall)
            
            # 计算F1分数
            if precision + recall > 0:
                f1 = 2 * (precision * recall) / (precision + recall)
                metrics['f1'] = float(f1)
            else:
                metrics['f1'] = 0.0
                
        except Exception as e:
            logger.warning(f"计算精确率/召回率时发生错误: {str(e)}")
            metrics['precision'] = None
            metrics['recall'] = None
            metrics['f1'] = None
            
        return metrics
        
    def calculate_diversity_metrics(self,
                                 recommended_foods: List[Dict],
                                 num_foods: int = None) -> Dict[str, float]:
        """
        计算推荐结果的多样性指标
        
        Args:
            recommended_foods: 推荐的食物列表
            num_foods: 评估的食物数量
            
        Returns:
            多样性指标字典
        """
        if num_foods is not None:
            recommended_foods = recommended_foods[:num_foods]
            
        metrics = {}
        
        try:
            # 提取食物特征
            food_features = []
            for food in recommended_foods:
                idx = self.food_processor.get_food_index(food['name'])
                features = self.food_processor.transform(
                    pd.DataFrame([self.foods_df.iloc[idx]])
                )
                food_features.append(features)
                
            food_features = np.vstack(food_features)
            
            # 计算食物间的余弦相似度矩阵
            similarities = 1 - squareform(pdist(food_features, metric='cosine'))
            
            # 计算平均相似度（越低越好）
            avg_similarity = np.mean(similarities[np.triu_indices_from(similarities, k=1)])
            metrics['avg_similarity'] = float(avg_similarity)
            
            # 计算类别多样性
            categories = [food['category'] for food in recommended_foods]
            unique_categories = len(set(categories))
            category_diversity = unique_categories / len(categories)
            metrics['category_diversity'] = float(category_diversity)
            
        except Exception as e:
            logger.warning(f"计算多样性指标时发生错误: {str(e)}")
            metrics['avg_similarity'] = None
            metrics['category_diversity'] = None
            
        return metrics
        
    def calculate_nutrition_metrics(self,
                                recommended_foods: List[Dict],
                                user_data: pd.Series) -> Dict[str, float]:
        """
        计算营养均衡指标
        
        Args:
            recommended_foods: 推荐的食物列表
            user_data: 用户数据
            
        Returns:
            营养均衡指标字典
        """
        metrics = {}
        
        try:
            # 计算推荐食物的总营养
            total_nutrition = {
                'energy': 0,
                'protein': 0,
                'fat': 0,
                'carbs': 0,
                'fiber': 0
            }
            
            for food in recommended_foods:
                for nutrient in total_nutrition:
                    if nutrient in food:
                        total_nutrition[nutrient] += food[nutrient]
                        
            # 计算每个营养素的达标率
            gender = user_data['gender']
            nutrition_scores = []
            
            for nutrient, amount in total_nutrition.items():
                if nutrient in NUTRITION_REFERENCE:
                    ref = NUTRITION_REFERENCE[nutrient]
                    if 'both' in ref:
                        min_val = ref['both']['min']
                        max_val = ref['both']['max']
                    else:
                        min_val = ref[gender]['min']
                        max_val = ref[gender]['max']
                        
                    # 计算得分（越接近推荐值得分越高）
                    if amount < min_val:
                        score = amount / min_val
                    elif amount > max_val:
                        score = max_val / amount
                    else:
                        score = 1.0
                        
                    metrics[f'{nutrient}_score'] = float(score)
                    nutrition_scores.append(score)
                    
            # 计算总体营养均衡得分
            metrics['overall_nutrition'] = float(np.mean(nutrition_scores))
            
        except Exception as e:
            logger.warning(f"计算营养均衡指标时发生错误: {str(e)}")
            metrics['overall_nutrition'] = None
            
        return metrics
        
    def evaluate_recommendations(self,
                              user_id: int,
                              recommended_foods: List[Dict],
                              true_ratings: Dict[str, float] = None,
                              k: int = None) -> Dict[str, Dict[str, float]]:
        """
        综合评估推荐结果
        
        Args:
            user_id: 用户ID
            recommended_foods: 推荐的食物列表
            true_ratings: 用户对食物的真实评分
            k: 评估Top-K项
            
        Returns:
            评估指标字典
        """
        try:
            # 获取用户数据
            with Session(self.engine) as session:
                user_data = pd.read_sql(
                    f'SELECT * FROM users WHERE id = {user_id}',
                    session.connection()
                ).iloc[0]
            
            metrics = {}
            
            # 评估评分准确性
            if true_ratings is not None:
                pred_ratings = np.array([food['score'] for food in recommended_foods])
                true_ratings_array = np.array([
                    true_ratings.get(food['name'], 0)
                    for food in recommended_foods
                ])
                
                rating_metrics = self.calculate_rating_metrics(
                    true_ratings_array,
                    pred_ratings,
                    k
                )
                metrics['rating'] = rating_metrics
                
            # 评估多样性
            diversity_metrics = self.calculate_diversity_metrics(
                recommended_foods,
                k
            )
            metrics['diversity'] = diversity_metrics
            
            # 评估营养均衡性
            nutrition_metrics = self.calculate_nutrition_metrics(
                recommended_foods,
                user_data
            )
            metrics['nutrition'] = nutrition_metrics
            
            return metrics
            
        except Exception as e:
            logger.exception(f"评估推荐结果时发生错误: {str(e)}")
            raise
            
    def evaluate_meal_plan(self,
                         user_id: int,
                         meal_plan: Dict[str, Dict]) -> Dict[str, Dict]:
        """
        评估每日膳食计划
        
        Args:
            user_id: 用户ID
            meal_plan: 每日膳食计划
            
        Returns:
            评估指标字典
        """
        try:
            metrics = {}
            
            # 评估每一餐
            for meal_type, meal_data in meal_plan.items():
                meal_metrics = self.evaluate_recommendations(
                    user_id,
                    meal_data['items']
                )
                metrics[meal_type] = meal_metrics
                
            # 计算每日总体指标
            all_foods = []
            for meal_data in meal_plan.values():
                all_foods.extend(meal_data['items'])
                
            daily_metrics = self.evaluate_recommendations(
                user_id,
                all_foods
            )
            metrics['daily_total'] = daily_metrics
            
            return metrics
            
        except Exception as e:
            logger.exception(f"评估膳食计划时发生错误: {str(e)}")
            raise