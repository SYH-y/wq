"""
服务层模块
"""
from typing import Dict, List, Optional, Any
from datetime import datetime
import logging
from .database.service import DatabaseService
from .features.generator import FeatureGenerator
from .models.factory import (
    ModelFactory,
    ModelConfig,
    ModelType,
    create_ensemble_model
)
from .recommendation.engine import RecommendationEngine
from .evaluation.evaluator import RecommendationEvaluator
from .config import TRAINING_CONFIG, MODEL_DIR

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DietRecommendationService:
    """饮食推荐服务类"""
    
    def __init__(self):
        """初始化服务"""
        self.db_service = DatabaseService()
        self.feature_generator = FeatureGenerator()
        
        # 创建推荐引擎
        model_configs = [
            {
                'model_type': 'hybrid',
                'input_dim': 256,
                'hidden_dims': [128, 64, 32],
                'dropout': 0.2,
                'num_heads': 4,
                'num_layers': 2
            },
            {
                'model_type': 'transformer',
                'input_dim': 256,
                'hidden_dims': [128, 64],
                'dropout': 0.3,
                'num_heads': 8,
                'num_layers': 3
            }
        ]
        
        ensemble_model = create_ensemble_model(
            input_dim=256,
            model_configs=model_configs
        )
        
        model_config = ModelConfig(
            model_type=ModelType.HYBRID,
            input_dim=256,
            hidden_dims=[128, 64, 32]
        )
        
        self.recommendation_engine = RecommendationEngine(
            self.db_service,
            self.feature_generator,
            model_config
        )
        
        # 创建评估器
        self.evaluator = RecommendationEvaluator(self.db_service)
        
    def initialize_database(self) -> None:
        """初始化数据库"""
        try:
            self.db_service.init_db()
            logger.info("数据库初始化成功")
        except Exception as e:
            logger.error(f"数据库初始化失败: {str(e)}")
            raise
            
    def register_user(self, user_data: Dict[str, Any]) -> Dict:
        """
        注册新用户
        
        Args:
            user_data: 用户数据
            
        Returns:
            用户信息
        """
        try:
            # 创建用户
            user = self.db_service.create_user(user_data)
            
            return {
                'user_id': user.id,
                'username': user.username,
                'message': "用户注册成功"
            }
        except Exception as e:
            logger.error(f"用户注册失败: {str(e)}")
            raise
            
    def update_user_profile(self,
                           user_id: int,
                           profile_data: Dict[str, Any]) -> Dict:
        """
        更新用户档案
        
        Args:
            user_id: 用户ID
            profile_data: 档案数据
            
        Returns:
            更新结果
        """
        try:
            # 更新用户信息
            user = self.db_service.update_user(user_id, profile_data)
            
            if user:
                return {
                    'status': 'success',
                    'message': "用户档案更新成功",
                    'user_id': user.id
                }
            else:
                return {
                    'status': 'error',
                    'message': "用户不存在"
                }
        except Exception as e:
            logger.error(f"更新用户档案失败: {str(e)}")
            raise
            
    def get_meal_recommendation(self,
                              user_id: int,
                              meal_type: str,
                              num_items: int = 5,
                              constraints: Optional[Dict] = None) -> Dict:
        """
        获取餐次推荐
        
        Args:
            user_id: 用户ID
            meal_type: 餐次类型
            num_items: 推荐数量
            constraints: 约束条件
            
        Returns:
            推荐结果
        """
        try:
            # 获取推荐
            recommendations = self.recommendation_engine.recommend_meal(
                user_id=user_id,
                meal_type=meal_type,
                num_items=num_items,
                constraints=constraints
            )
            
            return {
                'status': 'success',
                'meal_type': meal_type,
                'recommendations': recommendations
            }
        except Exception as e:
            logger.error(f"获取餐次推荐失败: {str(e)}")
            raise
            
    def get_daily_plan(self,
                      user_id: int,
                      date: Optional[datetime] = None) -> Dict:
        """
        获取每日计划
        
        Args:
            user_id: 用户ID
            date: 计划日期
            
        Returns:
            每日计划
        """
        try:
            if date is None:
                date = datetime.now()
                
            # 获取每日计划
            plan = self.recommendation_engine.recommend_daily_plan(
                user_id=user_id,
                date=date
            )
            
            return {
                'status': 'success',
                'date': date.strftime('%Y-%m-%d'),
                'plan': plan
            }
        except Exception as e:
            logger.error(f"获取每日计划失败: {str(e)}")
            raise
            
    def record_user_feedback(self,
                           user_id: int,
                           food_id: int,
                           rating: float,
                           feedback: Optional[str] = None) -> Dict:
        """
        记录用户反馈
        
        Args:
            user_id: 用户ID
            food_id: 食物ID
            rating: 评分
            feedback: 反馈内容
            
        Returns:
            处理结果
        """
        try:
            # 更新用户偏好
            self.recommendation_engine.update_recommendations(
                user_id=user_id,
                food_id=food_id,
                rating=rating
            )
            
            return {
                'status': 'success',
                'message': "反馈记录成功",
                'user_id': user_id,
                'food_id': food_id
            }
        except Exception as e:
            logger.error(f"记录用户反馈失败: {str(e)}")
            raise
            
    def get_nutrition_analysis(self,
                             user_id: int,
                             start_date: datetime,
                             end_date: datetime) -> Dict:
        """
        获取营养分析
        
        Args:
            user_id: 用户ID
            start_date: 开始日期
            end_date: 结束日期
            
        Returns:
            营养分析结果
        """
        try:
            # 获取营养统计
            stats = self.db_service.get_user_nutrition_stats(
                user_id=user_id,
                start_date=start_date,
                end_date=end_date
            )
            
            return {
                'status': 'success',
                'user_id': user_id,
                'period': {
                    'start': start_date.strftime('%Y-%m-%d'),
                    'end': end_date.strftime('%Y-%m-%d')
                },
                'statistics': stats
            }
        except Exception as e:
            logger.error(f"获取营养分析失败: {str(e)}")
            raise
            
    def evaluate_system(self,
                       evaluation_period: Optional[int] = 30) -> Dict:
        """
        评估系统性能
        
        Args:
            evaluation_period: 评估周期（天）
            
        Returns:
            评估结果
        """
        try:
            # 获取评估数据
            end_date = datetime.now()
            start_date = end_date - timedelta(days=evaluation_period)
            
            # 获取预测结果和真实值
            predictions = []  # TODO: 实现预测结果收集
            ground_truth = []  # TODO: 实现真实值收集
            
            # 评估推荐准确性
            recommendation_metrics = self.evaluator.evaluate_recommendations(
                predictions=predictions,
                ground_truth=ground_truth
            )
            
            # 评估排序质量
            ranking_metrics = self.evaluator.evaluate_ranking(
                ranked_items=[p[0] for p in predictions],
                relevant_items=[g[0] for g in ground_truth]
            )
            
            # 评估多样性
            diversity_metrics = self.evaluator.evaluate_diversity(
                recommendations=[]  # TODO: 收集推荐结果
            )
            
            # 评估用户满意度
            satisfaction_metrics = self.evaluator.evaluate_user_satisfaction(
                user_id=1,  # TODO: 收集所有用户的满意度
                start_date=start_date,
                end_date=end_date
            )
            
            # 生成评估报告
            report = self.evaluator.generate_evaluation_report(
                recommendation_metrics=recommendation_metrics,
                ranking_metrics=ranking_metrics,
                diversity_metrics=diversity_metrics,
                satisfaction_metrics=satisfaction_metrics
            )
            
            # 可视化结果
            self.evaluator.visualize_results({
                'rmse': [recommendation_metrics.get('rmse', 0)],
                'ndcg@10': [ranking_metrics.get('ndcg@10', 0)],
                'diversity': [diversity_metrics.get('category_diversity', 0)],
                'satisfaction': [satisfaction_metrics.get('average_rating', 0)]
            })
            
            return {
                'status': 'success',
                'period': {
                    'start': start_date.strftime('%Y-%m-%d'),
                    'end': end_date.strftime('%Y-%m-%d')
                },
                'metrics': {
                    'recommendation': recommendation_metrics,
                    'ranking': ranking_metrics,
                    'diversity': diversity_metrics,
                    'satisfaction': satisfaction_metrics
                },
                'report': report
            }
        except Exception as e:
            logger.error(f"系统评估失败: {str(e)}")
            raise
            
    def generate_insights(self,
                         user_id: int,
                         period: int = 30) -> Dict:
        """
        生成用户洞察
        
        Args:
            user_id: 用户ID
            period: 分析周期（天）
            
        Returns:
            用户洞察结果
        """
        try:
            end_date = datetime.now()
            start_date = end_date - timedelta(days=period)
            
            # 获取用户数据
            user = self.db_service.get_user(user_id)
            if not user:
                raise ValueError(f"用户不存在: {user_id}")
                
            # 获取营养统计
            nutrition_stats = self.db_service.get_user_nutrition_stats(
                user_id=user_id,
                start_date=start_date,
                end_date=end_date
            )
            
            # 分析达标情况
            target_calories = user.tdee if hasattr(user, 'tdee') else 2000
            avg_calories = nutrition_stats['avg_daily_calories']
            calorie_adherence = abs(avg_calories - target_calories) / target_calories
            
            # 分析营养均衡性
            nutrition_balance = self._analyze_nutrition_balance(nutrition_stats)
            
            # 生成建议
            recommendations = self._generate_improvement_suggestions(
                user=user,
                nutrition_stats=nutrition_stats,
                calorie_adherence=calorie_adherence,
                nutrition_balance=nutrition_balance
            )
            
            return {
                'status': 'success',
                'user_id': user_id,
                'period': {
                    'start': start_date.strftime('%Y-%m-%d'),
                    'end': end_date.strftime('%Y-%m-%d')
                },
                'insights': {
                    'calorie_adherence': calorie_adherence,
                    'nutrition_balance': nutrition_balance,
                    'most_consumed_foods': nutrition_stats['most_consumed_foods'],
                    'category_distribution': nutrition_stats['category_distribution']
                },
                'recommendations': recommendations
            }
        except Exception as e:
            logger.error(f"生成用户洞察失败: {str(e)}")
            raise
            
    def _analyze_nutrition_balance(self,
                                 nutrition_stats: Dict) -> float:
        """分析营养均衡性"""
        if not nutrition_stats:
            return 0.0
            
        total_calories = nutrition_stats.get('avg_daily_calories', 0)
        if total_calories <= 0:
            return 0.0
            
        # 计算宏量营养素比例
        protein_ratio = (
            nutrition_stats.get('avg_daily_protein', 0) * 4 / total_calories
        )
        fat_ratio = (
            nutrition_stats.get('avg_daily_fat', 0) * 9 / total_calories
        )
        carb_ratio = (
            nutrition_stats.get('avg_daily_carbs', 0) * 4 / total_calories
        )
        
        # 计算与理想比例的偏差
        ideal_ratios = {
            'protein': 0.2,  # 20%
            'fat': 0.3,      # 30%
            'carbs': 0.5     # 50%
        }
        
        deviations = [
            abs(protein_ratio - ideal_ratios['protein']),
            abs(fat_ratio - ideal_ratios['fat']),
            abs(carb_ratio - ideal_ratios['carbs'])
        ]
        
        # 归一化到[0,1]区间
        balance_score = 1 - (sum(deviations) / 2)
        return max(0, min(1, balance_score))
        
    def _generate_improvement_suggestions(self,
                                       user: Any,
                                       nutrition_stats: Dict,
                                       calorie_adherence: float,
                                       nutrition_balance: float) -> List[str]:
        """生成改进建议"""
        suggestions = []
        
        # 分析卡路里摄入
        if calorie_adherence > 0.2:
            if nutrition_stats['avg_daily_calories'] > user.tdee:
                suggestions.append(
                    "建议适当减少每日能量摄入，可以考虑选择更多低能量密度的食物"
                )
            else:
                suggestions.append(
                    "建议适当增加每日能量摄入，确保满足基础代谢需求"
                )
                
        # 分析营养均衡性
        if nutrition_balance < 0.6:
            suggestions.append(
                "营养结构需要改善，建议：\n"
                "1. 增加蛋白质来源的多样性\n"
                "2. 控制脂肪摄入，优先选择不饱和脂肪酸\n"
                "3. 选择全谷物作为碳水化合物来源"
            )
            
        # 分析食物多样性
        category_dist = nutrition_stats['category_distribution']
        if len(category_dist) < 4:
            suggestions.append(
                "建议增加食物多样性，尝试不同种类的食物"
            )
            
        # 分析特定营养素
        if nutrition_stats.get('avg_daily_fiber', 0) < 25:
            suggestions.append(
                "膳食纤维摄入不足，建议增加蔬菜、水果和全谷物的摄入"
            )
            
        if nutrition_stats.get('avg_daily_sodium', 0) > 2000:
            suggestions.append(
                "钠摄入量偏高，建议：\n"
                "1. 减少加工食品的摄入\n"
                "2. 烹饪时适量使用盐\n"
                "3. 选择新鲜食材"
            )
            
        return suggestions