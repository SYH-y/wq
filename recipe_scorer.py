from typing import Dict, List, Optional, Union
import numpy as np
from enum import Enum
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MealType(Enum):
    """餐点类型"""
    BREAKFAST = "早餐"
    LUNCH = "午餐"
    DINNER = "晚餐"
    SNACK = "零食"

class RecipeScorer:
    """食谱评分系统"""
    
    def __init__(self):
        """初始化食谱评分系统"""
        # 营养素权重
        self.nutrient_weights = {
            '热量均衡': 0.15,
            '蛋白质': 0.15,
            '脂肪': 0.10,
            '碳水化合物': 0.10,
            '膳食纤维': 0.10,
            '维生素矿物质': 0.15,
            '食物多样性': 0.15,
            '相配性': 0.10
        }
        
        # 每餐营养分配比例
        self.meal_nutrition_ratio = {
            MealType.BREAKFAST: 0.3,  # 早餐占30%
            MealType.LUNCH: 0.4,      # 午餐占40%
            MealType.DINNER: 0.3      # 晚餐占30%
        }
        
        # 标准营养参考值（基于2200kcal膳食）
        self.daily_reference = {
            '能量(千卡)': 2200,
            '蛋白质(克)': 65,
            '脂肪(克)': 73,
            '碳水化合物(克)': 303,
            '膳食纤维(克)': 25,
            '维生素A(μg)': 800,
            '维生素C(mg)': 100,
            '维生素E(mg)': 14,
            '钙(mg)': 800,
            '铁(mg)': 12,
            '锌(mg)': 11,
            '钾(mg)': 2000,
            '钠(mg)': 2000
        }
        
    def score_recipe(self, recipe: Dict[str, any], 
                    meal_type: MealType,
                    user_preferences: Optional[Dict[str, any]] = None) -> Dict[str, any]:
        """
        评分单个食谱
        
        Args:
            recipe: 食谱信息
            meal_type: 餐点类型
            user_preferences: 用户偏好
            
        Returns:
            评分结果
        """
        scores = {}
        
        # 1. 评估热量均衡性
        energy_score = self._score_energy_balance(recipe, meal_type)
        scores['热量均衡'] = energy_score
        
        # 2. 评估营养素比例
        nutrient_scores = self._score_nutrient_ratios(recipe)
        scores.update(nutrient_scores)
        
        # 3. 评估维生素矿物质
        vitamin_mineral_score = self._score_vitamins_minerals(recipe)
        scores['维生素矿物质'] = vitamin_mineral_score
        
        # 4. 评估食物多样性
        diversity_score = self._score_food_diversity(recipe)
        scores['食物多样性'] = diversity_score
        
        # 5. 评估食物相配性
        compatibility_score = self._score_food_compatibility(recipe)
        scores['相配性'] = compatibility_score
        
        # 6. 应用用户偏好调整
        if user_preferences:
            scores = self._adjust_for_preferences(scores, user_preferences)
        
        # 计算加权总分
        total_score = sum(scores[k] * self.nutrient_weights[k] 
                         for k in self.nutrient_weights.keys())
        
        return {
            'total_score': round(total_score * 100, 1),  # 转换为100分制
            'detailed_scores': {k: round(v * 100, 1) for k, v in scores.items()},
            'analysis': self._generate_analysis(scores),
            'suggestions': self._generate_suggestions(scores)
        }
    
    def score_daily_menu(self, daily_menu: Dict[MealType, Dict],
                        user_preferences: Optional[Dict[str, any]] = None) -> Dict[str, any]:
        """
        评分一天的菜单
        
        Args:
            daily_menu: 一天的菜单
            user_preferences: 用户偏好
            
        Returns:
            评分结果
        """
        meal_scores = {}
        total_nutrition = {k: 0 for k in self.daily_reference.keys()}
        
        # 评分每一餐
        for meal_type, recipe in daily_menu.items():
            score_result = self.score_recipe(recipe, meal_type, user_preferences)
            meal_scores[meal_type.value] = score_result
            
            # 累加营养成分
            for nutrient, amount in recipe['nutrition'].items():
                if nutrient in total_nutrition:
                    total_nutrition[nutrient] += amount
        
        # 评估一天的营养均衡性
        daily_balance = self._score_daily_balance(total_nutrition)
        
        # 计算总体得分
        avg_score = np.mean([s['total_score'] for s in meal_scores.values()])
        
        return {
            'total_score': round((avg_score * 0.7 + daily_balance * 30), 1),
            'meal_scores': meal_scores,
            'daily_balance': round(daily_balance * 100, 1),
            'nutrition_analysis': self._analyze_daily_nutrition(total_nutrition),
            'suggestions': self._generate_daily_suggestions(meal_scores, total_nutrition)
        }
    
    def _score_energy_balance(self, recipe: Dict[str, any], meal_type: MealType) -> float:
        """评估热量均衡性"""
        total_energy = recipe['nutrition']['能量(千卡)']
        expected_energy = self.daily_reference['能量(千卡)'] * self.meal_nutrition_ratio[meal_type]
        
        # 计算与期望值的偏差程度
        deviation = abs(total_energy - expected_energy) / expected_energy
        return max(0, 1 - deviation)
    
    def _score_nutrient_ratios(self, recipe: Dict[str, any]) -> Dict[str, float]:
        """评估营养素比例"""
        scores = {}
        
        # 计算实际的营养素比例
        total_energy = recipe['nutrition']['能量(千卡)']
        if total_energy > 0:
            protein_ratio = (recipe['nutrition']['蛋白质(克)'] * 4) / total_energy
            fat_ratio = (recipe['nutrition']['脂肪(克)'] * 9) / total_energy
            carb_ratio = (recipe['nutrition']['碳水化合物(克)'] * 4) / total_energy
            
            # 理想比例：蛋白质15%，脂肪30%，碳水55%
            scores['蛋白质'] = 1 - min(abs(protein_ratio - 0.15), 1)
            scores['脂肪'] = 1 - min(abs(fat_ratio - 0.30), 1)
            scores['碳水化合物'] = 1 - min(abs(carb_ratio - 0.55), 1)
        else:
            scores['蛋白质'] = 0
            scores['脂肪'] = 0
            scores['碳水化合物'] = 0
            
        # 评估膳食纤维
        fiber_score = min(recipe['nutrition']['膳食纤维(克)'] / 
                         (self.daily_reference['膳食纤维(克)'] * 0.3), 1)
        scores['膳食纤维'] = fiber_score
        
        return scores
    
    def _score_vitamins_minerals(self, recipe: Dict[str, any]) -> float:
        """评估维生素矿物质充足度"""
        scores = []
        
        # 评估关键微量营养素
        nutrients = {
            '维生素A(μg)': 0.2,
            '维生素C(mg)': 0.2,
            '钙(mg)': 0.2,
            '铁(mg)': 0.2,
            '锌(mg)': 0.2
        }
        
        for nutrient, weight in nutrients.items():
            if nutrient in recipe['nutrition']:
                score = min(recipe['nutrition'][nutrient] / 
                          (self.daily_reference[nutrient] * 0.3), 1)
                scores.append(score * weight)
                
        return sum(scores) / len(nutrients)
    
    def _score_food_diversity(self, recipe: Dict[str, any]) -> float:
        """评估食物多样性"""
        # 统计不同食物类别的数量
        categories = set(food['category'] for food in recipe['foods'])
        
        # 理想情况应该包含主食、蛋白质、蔬菜/水果至少3类
        return min(len(categories) / 3, 1)
    
    def _score_food_compatibility(self, recipe: Dict[str, any]) -> float:
        """评估食物相配性"""
        if 'compatibility_scores' in recipe:
            return np.mean(recipe['compatibility_scores'])
        return 0.8  # 默认相配性较好
    
    def _adjust_for_preferences(self, scores: Dict[str, float],
                              preferences: Dict[str, any]) -> Dict[str, float]:
        """根据用户偏好调整分数"""
        adjusted_scores = scores.copy()
        
        # 根据健康目标调整
        if 'goal' in preferences:
            if preferences['goal'] == '减重':
                # 降低碳水和脂肪的权重，提高蛋白质的权重
                adjusted_scores['碳水化合物'] *= 0.8
                adjusted_scores['脂肪'] *= 0.8
                adjusted_scores['蛋白质'] *= 1.2
            elif preferences['goal'] == '增肌':
                # 提高蛋白质和碳水的权重
                adjusted_scores['蛋白质'] *= 1.3
                adjusted_scores['碳水化合物'] *= 1.2
                
        # 根据饮食限制调整
        if 'restrictions' in preferences:
            for restriction in preferences['restrictions']:
                if restriction == '低盐':
                    adjusted_scores['相配性'] *= 0.9  # 降低相配性权重
                elif restriction == '无糖':
                    adjusted_scores['碳水化合物'] *= 0.7
                    
        return adjusted_scores
    
    def _generate_analysis(self, scores: Dict[str, float]) -> List[str]:
        """生成评分分析"""
        analysis = []
        
        # 分析各个方面的得分
        for aspect, score in scores.items():
            if score < 0.6:
                analysis.append(f"{aspect}评分偏低，需要改进")
            elif score < 0.8:
                analysis.append(f"{aspect}评分一般，有提升空间")
            else:
                analysis.append(f"{aspect}评分良好")
                
        return analysis
    
    def _generate_suggestions(self, scores: Dict[str, float]) -> List[str]:
        """生成改进建议"""
        suggestions = []
        
        # 基于得分生成具体建议
        if scores['热量均衡'] < 0.7:
            suggestions.append("建议调整食物份量，使热量更接近推荐值")
            
        if scores['蛋白质'] < 0.7:
            suggestions.append("可以适当增加优质蛋白质的摄入")
            
        if scores['膳食纤维'] < 0.7:
            suggestions.append("建议增加蔬菜、水果或全谷物的摄入")
            
        if scores['维生素矿物质'] < 0.7:
            suggestions.append("可以增加富含维生素和矿物质的食物")
            
        if scores['食物多样性'] < 0.7:
            suggestions.append("建议增加食物种类，使用更多样化的食材")
            
        if scores['相配性'] < 0.7:
            suggestions.append("注意食物搭配，避免不当组合")
            
        return suggestions
    
    def _score_daily_balance(self, total_nutrition: Dict[str, float]) -> float:
        """评估一天的营养均衡性"""
        scores = []
        
        # 评估各营养素达标情况
        for nutrient, reference in self.daily_reference.items():
            if nutrient in total_nutrition:
                ratio = total_nutrition[nutrient] / reference
                # 使用对数函数使得评分对超标和不足都敏感
                score = 1 - abs(np.log2(ratio)) if ratio > 0 else 0
                scores.append(score)
                
        return np.mean(scores)
    
    def _analyze_daily_nutrition(self, total_nutrition: Dict[str, float]) -> Dict[str, str]:
        """分析一天的营养摄入"""
        analysis = {}
        
        for nutrient, amount in total_nutrition.items():
            if nutrient in self.daily_reference:
                ratio = amount / self.daily_reference[nutrient]
                if ratio < 0.8:
                    analysis[nutrient] = "摄入不足"
                elif ratio > 1.2:
                    analysis[nutrient] = "摄入过多"
                else:
                    analysis[nutrient] = "摄入适中"
                    
        return analysis
    
    def _generate_daily_suggestions(self, meal_scores: Dict[str, Dict],
                                  total_nutrition: Dict[str, float]) -> List[str]:
        """生成每日饮食建议"""
        suggestions = []
        
        # 分析各餐得分
        meal_analysis = {}
        for meal_type, score_data in meal_scores.items():
            if score_data['total_score'] < 70:
                meal_analysis[meal_type] = "需要改进"
            elif score_data['total_score'] < 85:
                meal_analysis[meal_type] = "尚可"
            else:
                meal_analysis[meal_type] = "良好"
        
        # 基于餐点分析生成建议
        for meal_type, status in meal_analysis.items():
            if status == "需要改进":
                suggestions.append(f"{meal_type}的营养搭配需要调整，建议参考推荐的食谱")
                
        # 基于总营养摄入生成建议
        nutrition_status = self._analyze_daily_nutrition(total_nutrition)
        for nutrient, status in nutrition_status.items():
            if status == "摄入不足":
                suggestions.append(f"建议增加{nutrient}的摄入")
            elif status == "摄入过多":
                suggestions.append(f"建议适当减少{nutrient}的摄入")
                
        return suggestions