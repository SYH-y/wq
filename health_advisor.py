from typing import Dict, List, Optional, Union
from enum import Enum
import numpy as np
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class HealthGoal(Enum):
    """健康目标"""
    WEIGHT_LOSS = "减重"
    MUSCLE_GAIN = "增肌"
    HEALTH_MAINTENANCE = "健康维持"
    DISEASE_PREVENTION = "疾病预防"
    SPORTS_NUTRITION = "运动营养"

class PhysicalActivity(Enum):
    """体力活动水平"""
    SEDENTARY = "久坐"
    LIGHT = "轻度活动"
    MODERATE = "中度活动"
    ACTIVE = "重度活动"
    ATHLETE = "运动员"

class HealthAdviceGenerator:
    """健康建议生成器"""
    
    def __init__(self):
        """初始化健康建议生成器"""
        # 基础代谢率(BMR)系数
        self.bmr_coefficients = {
            'male': {
                '18-29': (15.057, 692.2),   # (体重系数, 基础常数)
                '30-49': (11.472, 873.1),
                '50-69': (11.411, 873.1),
                '70+': (11.711, 587.7)
            },
            'female': {
                '18-29': (14.818, 486.6),
                '30-49': (8.126, 845.6),
                '50-69': (9.082, 658.5),
                '70+': (9.082, 658.5)
            }
        }
        
        # 体力活动系数
        self.activity_factors = {
            PhysicalActivity.SEDENTARY: 1.2,
            PhysicalActivity.LIGHT: 1.375,
            PhysicalActivity.MODERATE: 1.55,
            PhysicalActivity.ACTIVE: 1.725,
            PhysicalActivity.ATHLETE: 1.9
        }
        
        # 目标相关的营养素调整
        self.goal_adjustments = {
            HealthGoal.WEIGHT_LOSS: {
                'energy': 0.8,  # 降低20%热量
                'protein': 1.2,  # 提高蛋白质
                'fat': 0.8,     # 降低脂肪
                'carb': 0.7     # 显著降低碳水
            },
            HealthGoal.MUSCLE_GAIN: {
                'energy': 1.2,  # 提高20%热量
                'protein': 1.5, # 显著提高蛋白质
                'fat': 1.0,     # 保持正常
                'carb': 1.2     # 提高碳水
            },
            HealthGoal.HEALTH_MAINTENANCE: {
                'energy': 1.0,  # 保持正常
                'protein': 1.0,
                'fat': 1.0,
                'carb': 1.0
            },
            HealthGoal.DISEASE_PREVENTION: {
                'energy': 0.9,  # 略微降低热量
                'protein': 1.1, # 略微提高蛋白质
                'fat': 0.9,     # 略微降低脂肪
                'carb': 0.9     # 略微降低碳水
            },
            HealthGoal.SPORTS_NUTRITION: {
                'energy': 1.3,  # 显著提高热量
                'protein': 1.4, # 显著提高蛋白质
                'fat': 1.0,     # 保持正常
                'carb': 1.4     # 显著提高碳水
            }
        }
        
    def generate_personal_advice(self, user_info: Dict[str, any], 
                                   food_history: Optional[List[Dict]] = None) -> Dict[str, any]:
        """
        生成个性化健康建议
        
        Args:
            user_info: 用户信息，包含：
                - gender: 性别
                - age: 年龄
                - weight: 体重(kg)
                - height: 身高(cm)
                - activity_level: 活动水平
                - health_goal: 健康目标
                - health_conditions: 健康状况
                - preferences: 饮食偏好
                - constraints: 饮食限制
            food_history: 用户的饮食历史记录（可选）
                
        Returns:
            个性化健康建议
        """
        # 1. 计算基础营养需求
        nutrition_needs = self._calculate_nutrition_needs(user_info)
        
        # 2. 根据目标调整营养需求
        adjusted_needs = self._adjust_for_goal(nutrition_needs, user_info['health_goal'])
        
        # 3. 评估当前营养状况
        nutrition_assessment = None
        if food_history:
            nutrition_assessment = self._assess_nutrition_balance(
                food_history,
                adjusted_needs
            )
        
        # 4. 考虑健康状况
        health_advice = self._generate_health_specific_advice(
            user_info['health_conditions'],
            nutrition_assessment
        )
        
        # 5. 生成饮食建议
        dietary_advice = self._generate_dietary_advice(
            adjusted_needs,
            user_info['preferences'],
            user_info['constraints'],
            nutrition_assessment
        )
        
        # 6. 生成运动建议
        exercise_advice = self._generate_exercise_advice(
            user_info['health_goal'],
            user_info['activity_level']
        )
        
        # 7. 生成营养补充建议
        supplement_advice = self._generate_supplement_advice(
            nutrition_assessment,
            user_info['health_conditions'],
            user_info['preferences']
        )
        
        # 8. 生成生活方式建议
        lifestyle_advice = self._generate_lifestyle_advice(
            user_info['health_goal'],
            user_info['activity_level'],
            user_info['health_conditions']
        )
        
        # 组合所有建议
        advice = {
            'nutrition_needs': adjusted_needs,
            'nutrition_assessment': nutrition_assessment,
            'dietary_advice': dietary_advice,
            'exercise_advice': exercise_advice,
            'health_advice': health_advice,
            'supplement_advice': supplement_advice,
            'lifestyle_advice': lifestyle_advice
        }
        
        return advice
    
    def _calculate_nutrition_needs(self, user_info: Dict[str, any]) -> Dict[str, float]:
        """计算基础营养需求"""
        # 确定年龄组
        age = user_info['age']
        if age < 30:
            age_group = '18-29'
        elif age < 50:
            age_group = '30-49'
        elif age < 70:
            age_group = '50-69'
        else:
            age_group = '70+'
            
        # 计算基础代谢率(BMR)
        gender = user_info['gender']
        weight = user_info['weight']
        coeffs = self.bmr_coefficients[gender][age_group]
        bmr = coeffs[0] * weight + coeffs[1]
        
        # 计算总能量需求
        activity_factor = self.activity_factors[PhysicalActivity(user_info['activity_level'])]
        total_energy = bmr * activity_factor
        
        # 计算各营养素需求
        return {
            'energy': round(total_energy),
            'protein': round(total_energy * 0.15 / 4),  # 15%能量来自蛋白质
            'fat': round(total_energy * 0.3 / 9),      # 30%能量来自脂肪
            'carb': round(total_energy * 0.55 / 4),    # 55%能量来自碳水
            'fiber': 25,                               # 固定值25g
            'water': round(weight * 35),               # 每kg体重35ml水
        }
    
    def _adjust_for_goal(self, nutrition_needs: Dict[str, float],
                        health_goal: str) -> Dict[str, float]:
        """根据健康目标调整营养需求"""
        goal = HealthGoal(health_goal)
        adjustments = self.goal_adjustments[goal]
        
        return {
            'energy': round(nutrition_needs['energy'] * adjustments['energy']),
            'protein': round(nutrition_needs['protein'] * adjustments['protein']),
            'fat': round(nutrition_needs['fat'] * adjustments['fat']),
            'carb': round(nutrition_needs['carb'] * adjustments['carb']),
            'fiber': nutrition_needs['fiber'],  # 保持不变
            'water': nutrition_needs['water']   # 保持不变
        }
    
    def _generate_health_specific_advice(self, conditions: List[str]) -> List[str]:
        """生成针对特定健康状况的建议"""
        advice = []
        
        # 针对不同健康状况的建议
        health_advice_map = {
            '高血压': [
                "限制钠的摄入，每日不超过2000mg",
                "增加钾的摄入，多食用富钾蔬果",
                "避免加工食品，选择新鲜食材",
                "建议采用蒸、煮等清淡烹饪方式"
            ],
            '糖尿病': [
                "控制碳水化合物的摄入，选择低血糖指数食物",
                "规律进餐，避免食物间隔时间过长",
                "增加膳食纤维的摄入",
                "限制单糖和精制碳水化合物的摄入"
            ],
            '高血脂': [
                "减少饱和脂肪酸的摄入",
                "增加不饱和脂肪酸的摄入",
                "选择低脂或脱脂乳制品",
                "增加膳食纤维的摄入"
            ],
            '痛风': [
                "限制高嘌呤食物的摄入",
                "避免饮酒",
                "多饮水，帮助尿酸排出",
                "控制总热量摄入"
            ]
        }
        
        for condition in conditions:
            if condition in health_advice_map:
                advice.extend(health_advice_map[condition])
        
        return advice
    
    def _generate_dietary_advice(self, nutrition_needs: Dict[str, float],
                               preferences: Dict[str, any],
                               constraints: List[str]) -> Dict[str, any]:
        """生成饮食建议"""
        # 生成每日饮食计划
        meal_distribution = {
            '早餐': 0.3,  # 30%
            '午餐': 0.4,  # 40%
            '晚餐': 0.3   # 30%
        }
        
        meal_plans = {}
        general_tips = []
        
        # 为每餐生成营养分配
        for meal, ratio in meal_distribution.items():
            meal_plans[meal] = {
                '热量': round(nutrition_needs['energy'] * ratio),
                '蛋白质': round(nutrition_needs['protein'] * ratio),
                '脂肪': round(nutrition_needs['fat'] * ratio),
                '碳水': round(nutrition_needs['carb'] * ratio)
            }
            
        # 根据偏好添加建议
        if preferences.get('vegetarian'):
            general_tips.append("建议增加豆类、坚果等植物蛋白来源")
        if preferences.get('spicy') == 'no':
            general_tips.append("建议选择清淡的烹饪方式，避免刺激性调味料")
            
        # 考虑饮食限制
        for constraint in constraints:
            if constraint == '乳糖不耐':
                general_tips.append("可以选择无乳糖乳制品或植物奶替代")
            elif constraint == '麸质敏感':
                general_tips.append("选择无麸质谷物，如大米、玉米等")
                
        return {
            'meal_plans': meal_plans,
            'general_tips': general_tips
        }
    
    def _generate_exercise_advice(self, health_goal: str,
                                activity_level: str) -> List[str]:
        """生成运动建议"""
        goal = HealthGoal(health_goal)
        activity = PhysicalActivity(activity_level)
        
        advice = []
        
        # 基础运动建议
        if activity in [PhysicalActivity.SEDENTARY, PhysicalActivity.LIGHT]:
            advice.append("建议每周进行至少150分钟中等强度有氧运动")
            advice.append("可以从每天步行30分钟开始")
            
        # 根据目标调整建议
        if goal == HealthGoal.WEIGHT_LOSS:
            advice.extend([
                "建议结合有氧运动和力量训练",
                "每周进行3-4次30-45分钟的有氧运动",
                "每周进行2-3次力量训练",
                "控制运动强度在最大心率的60-70%"
            ])
        elif goal == HealthGoal.MUSCLE_GAIN:
            advice.extend([
                "重点进行力量训练，每周3-4次",
                "每次训练时间45-60分钟",
                "注意主要肌群的训练",
                "适当进行有氧运动，每周2-3次"
            ])
        elif goal == HealthGoal.HEALTH_MAINTENANCE:
            advice.extend([
                "保持规律运动习惯",
                "结合有氧运动和力量训练",
                "每周进行3-5次中等强度运动",
                "每次运动时间30-60分钟"
            ])
            
        return advice
        
    def _assess_nutrition_balance(self, food_history: List[Dict],
                                nutrition_needs: Dict[str, float]) -> Dict[str, any]:
        """
        评估营养平衡状况
        
        Args:
            food_history: 饮食历史记录
            nutrition_needs: 营养需求
            
        Returns:
            营养评估结果
        """
        from collections import defaultdict
        
        # 计算平均每日摄入
        days = len(food_history)
        if days == 0:
            return None
            
        total_intake = {
            'energy': 0,
            'protein': 0,
            'fat': 0,
            'carb': 0,
            'fiber': 0,
            'vitamins': defaultdict(float),
            'minerals': defaultdict(float)
        }
        
        # 汇总摄入量
        for day in food_history:
            for meal in day.values():
                for food_item in meal:
                    nutrients = food_item['nutrients']
                    total_intake['energy'] += nutrients['energy']
                    total_intake['protein'] += nutrients['protein']
                    total_intake['fat'] += nutrients['fat']
                    total_intake['carb'] += nutrients['carb']
                    total_intake['fiber'] += nutrients.get('fiber', 0)
                    
                    # 统计维生素和矿物质
                    for vit, amount in nutrients.get('vitamins', {}).items():
                        total_intake['vitamins'][vit] += amount
                    for min_, amount in nutrients.get('minerals', {}).items():
                        total_intake['minerals'][min_] += amount
                        
        # 计算日均摄入
        avg_intake = {
            'energy': total_intake['energy'] / days,
            'protein': total_intake['protein'] / days,
            'fat': total_intake['fat'] / days,
            'carb': total_intake['carb'] / days,
            'fiber': total_intake['fiber'] / days,
            'vitamins': {k: v/days for k, v in total_intake['vitamins'].items()},
            'minerals': {k: v/days for k, v in total_intake['minerals'].items()}
        }
        
        # 评估营养素达标情况
        nutrition_status = {
            'deficiencies': [],  # 不足的营养素
            'excesses': [],      # 过量的营养素
            'balanced': [],      # 平衡的营养素
            'scores': {}         # 各营养素的得分
        }
        
        # 评估主要营养素
        for nutrient in ['energy', 'protein', 'fat', 'carb', 'fiber']:
            if nutrient in nutrition_needs:
                ratio = avg_intake[nutrient] / nutrition_needs[nutrient]
                score = self._calculate_nutrient_score(ratio)
                nutrition_status['scores'][nutrient] = score
                
                if ratio < 0.8:
                    nutrition_status['deficiencies'].append(nutrient)
                elif ratio > 1.2:
                    nutrition_status['excesses'].append(nutrient)
                else:
                    nutrition_status['balanced'].append(nutrient)
                    
        return nutrition_status
        
    def _calculate_nutrient_score(self, ratio: float) -> float:
        """计算营养素评分"""
        if ratio < 0.5:
            return 0.0
        elif ratio < 0.8:
            return 0.5 + (ratio - 0.5) * 1.0
        elif ratio <= 1.2:
            return 1.0
        elif ratio < 1.5:
            return 1.0 - (ratio - 1.2) * 1.0
        else:
            return 0.0
            
    def _generate_supplement_advice(self, nutrition_assessment: Optional[Dict],
                                  health_conditions: List[str],
                                  preferences: Dict[str, any]) -> List[str]:
        """
        生成营养补充建议
        
        Args:
            nutrition_assessment: 营养评估结果
            health_conditions: 健康状况
            preferences: 饮食偏好
            
        Returns:
            补充建议列表
        """
        advice = []
        
        # 基于营养评估的建议
        if nutrition_assessment:
            for nutrient in nutrition_assessment['deficiencies']:
                if nutrient == 'protein':
                    advice.append("建议适当补充优质蛋白，如瘦肉、鱼类、鸡蛋或豆制品")
                elif nutrient == 'fiber':
                    advice.append("建议增加膳食纤维的摄入，多食用全谷物、蔬菜和水果")
                    
        # 基于饮食偏好的建议
        if preferences.get('vegetarian'):
            advice.extend([
                "建议补充维生素B12",
                "关注铁的摄入，可以考虑补充植物来源的铁剂",
                "建议适当补充藻类来源的DHA"
            ])
            
        # 基于健康状况的建议
        for condition in health_conditions:
            if condition == '骨质疏松':
                advice.extend([
                    "建议补充钙片和维生素D",
                    "可以考虑添加维生素K2"
                ])
            elif condition == '贫血':
                advice.extend([
                    "建议补充铁剂",
                    "同时补充维生素C以促进铁的吸收"
                ])
                
        return advice
        
    def _generate_lifestyle_advice(self, health_goal: str,
                                 activity_level: str,
                                 health_conditions: List[str]) -> List[str]:
        """生成生活方式建议"""
        advice = []
        
        # 基础生活方式建议
        advice.extend([
            "保持规律的作息时间，每晚保证7-8小时的睡眠",
            "建议每天喝够8杯水（约2000ml）",
            "保持积极乐观的心态，适当进行压力管理"
        ])
        
        # 根据活动水平调整建议
        activity = PhysicalActivity(activity_level)
        if activity == PhysicalActivity.SEDENTARY:
            advice.extend([
                "建议每工作1小时起来活动5分钟",
                "可以考虑站立办公",
                "午休后进行短距离步行"
            ])
            
        # 根据健康目标调整建议
        goal = HealthGoal(health_goal)
        if goal == HealthGoal.WEIGHT_LOSS:
            advice.extend([
                "建议使用小号餐具，细嚼慢咽",
                "保持规律进餐，避免饿过头",
                "控制夜间进食，晚餐后不要马上睡觉"
            ])
            
        # 根据健康状况调整建议
        for condition in health_conditions:
            if condition == '高血压':
                advice.extend([
                    "保持心情舒畅，避免情绪激动",
                    "规律监测血压",
                    "限制饮酒和吸烟"
                ])
            elif condition == '糖尿病':
                advice.extend([
                    "定期监测血糖",
                    "保持规律的生活节奏",
                    "适量运动，避免久坐"
                ])
                
        return advice