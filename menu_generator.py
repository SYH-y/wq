from typing import Dict, List, Optional, Union
import numpy as np
from collections import defaultdict
import logging
from src.health_advisor import HealthGoal, PhysicalActivity

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MenuGenerator:
    """个性化菜单生成器"""
    
    def __init__(self, food_processor, recipe_scorer):
        """
        初始化菜单生成器
        
        Args:
            food_processor: 食物数据处理器实例
            recipe_scorer: 食谱评分器实例
        """
        self.food_processor = food_processor
        self.recipe_scorer = recipe_scorer
        
        # 食物组合模板
        self.meal_templates = {
            '早餐': [
                {
                    'name': '传统早餐',
                    'components': {
                        '主食': (1, 100),    # (数量, 标准克数)
                        '蛋白质': (1, 50),
                        '蔬菜': (1, 100),
                        '水果': (1, 150)
                    }
                },
                {
                    'name': '西式早餐',
                    'components': {
                        '主食': (1, 80),
                        '蛋白质': (1, 60),
                        '乳制品': (1, 200),
                        '水果': (1, 150)
                    }
                },
                {
                    'name': '轻食早餐',
                    'components': {
                        '谷物': (1, 60),
                        '乳制品': (1, 200),
                        '水果': (2, 150)
                    }
                }
            ],
            '午餐': [
                {
                    'name': '标准午餐',
                    'components': {
                        '主食': (1, 200),
                        '蛋白质': (1, 100),
                        '蔬菜': (2, 150)
                    }
                },
                {
                    'name': '轻食午餐',
                    'components': {
                        '全谷物': (1, 150),
                        '蛋白质': (1, 100),
                        '蔬菜': (2, 150)
                    }
                },
                {
                    'name': '高蛋白午餐',
                    'components': {
                        '主食': (1, 150),
                        '蛋白质': (2, 100),
                        '蔬菜': (2, 150)
                    }
                }
            ],
            '晚餐': [
                {
                    'name': '标准晚餐',
                    'components': {
                        '主食': (1, 150),
                        '蛋白质': (1, 100),
                        '蔬菜': (2, 150)
                    }
                },
                {
                    'name': '低碳水晚餐',
                    'components': {
                        '蛋白质': (1, 120),
                        '蔬菜': (3, 150)
                    }
                },
                {
                    'name': '清淡晚餐',
                    'components': {
                        '主食': (1, 100),
                        '蛋白质': (1, 80),
                        '蔬菜': (2, 150)
                    }
                }
            ]
        }
        
    def generate_daily_menu(self, user_preferences: Dict[str, any]) -> Dict[str, any]:
        """
        生成一天的菜单
        
        Args:
            user_preferences: 用户偏好信息
            
        Returns:
            一天的菜单及其评分
        """
        daily_menu = {}
        selected_foods = set()  # 记录已选择的食物
        
        # 为每餐生成菜品
        for meal_type in ['早餐', '午餐', '晚餐']:
            menu_items = self._generate_meal(
                meal_type,
                user_preferences,
                selected_foods
            )
            daily_menu[meal_type] = menu_items
            # 更新已选择的食物
            selected_foods.update(item['food_name'] for item in menu_items)
            
        # 评估整天的菜单
        evaluation = self.food_processor.evaluate_daily_menu(daily_menu, user_preferences)
        
        return {
            'menu': daily_menu,
            'evaluation': evaluation
        }
        
    def generate_weekly_menu(self, user_preferences: Dict[str, any]) -> Dict[str, any]:
        """
        生成一周的菜单
        
        Args:
            user_preferences: 用户偏好信息
            
        Returns:
            一周的菜单及其评分
        """
        weekly_menu = {}
        weekly_evaluation = defaultdict(list)
        food_usage_count = defaultdict(int)  # 记录食材使用次数
        
        # 每日推荐能量分配比例
        energy_distribution = {
            '早餐': 0.3,
            '午餐': 0.4,
            '晚餐': 0.3
        }
        
        for day in range(7):
            # 更新用户偏好中的食材限制
            current_preferences = dict(user_preferences)
            current_preferences['excluded_foods'] = [
                food for food, count in food_usage_count.items()
                if count >= 2  # 限制每种食材在一周内最多使用2次
            ]
            
            # 设置每餐能量目标
            daily_energy = user_preferences.get('daily_energy', 2200)  # 默认2200千卡
            meal_energy_targets = {
                meal: daily_energy * ratio
                for meal, ratio in energy_distribution.items()
            }
            current_preferences['meal_energy_targets'] = meal_energy_targets
            
            # 生成当天菜单
            daily_result = self.generate_daily_menu(current_preferences)
            weekly_menu[f'第{day+1}天'] = daily_result['menu']
            
            # 更新食材使用统计
            for meal_type, items in daily_result['menu'].items():
                for item in items:
                    food_usage_count[item['food_name']] += 1
            
            # 记录每天的评分
            for metric, score in daily_result['evaluation']['detailed_scores'].items():
                weekly_evaluation[metric].append(score)
                
        # 计算周平均分
        avg_scores = {
            metric: np.mean(scores) 
            for metric, scores in weekly_evaluation.items()
        }
        
        return {
            'weekly_menu': weekly_menu,
            'average_scores': avg_scores,
            'daily_variations': dict(weekly_evaluation)
        }
        
    def _generate_meal(self, meal_type: str, user_preferences: Dict[str, any],
                      excluded_foods: set) -> List[Dict]:
        """生成单餐菜品"""
        # 选择合适的餐点模板
        template = self._select_meal_template(meal_type, user_preferences)
        menu_items = []
        
        # 获取当前季节
        from datetime import datetime
        current_month = datetime.now().month
        season = (current_month - 1) // 3
        seasonal_bonus = 1.2  # 时令食材得分加成
        
        # 季节性食材列表
        seasonal_foods = {
            0: {  # 春季
                '蔬菜': ['菠菜', '青菜', '韭菜', '豆芽', '萝卜'],
                '水果': ['草莓', '枣', '柑橘']
            },
            1: {  # 夏季
                '蔬菜': ['黄瓜', '茄子', '西红柿', '苦瓜', '丝瓜'],
                '水果': ['西瓜', '桃子', '杏', '李子']
            },
            2: {  # 秋季
                '蔬菜': ['白菜', '萝卜', '茄子', '青椒', '南瓜'],
                '水果': ['柿子', '葡萄', '梨', '苹果']
            },
            3: {  # 冬季
                '蔬菜': ['白菜', '萝卜', '大葱', '菜花', '芹菜'],
                '水果': ['柑橘', '猕猴桃', '苹果']
            }
        }
        
        # 根据模板选择食物
        for category, (count, portion) in template['components'].items():
            category_foods = self.food_processor.get_food_by_category(category)
            
            # 排除已选择的食物和用户指定排除的食物
            all_excluded = excluded_foods.union(
                set(user_preferences.get('excluded_foods', []))
            )
            category_foods = category_foods[
                ~category_foods['食物名称(中文)'].isin(all_excluded)
            ]
            
            if len(category_foods) == 0:
                continue
                
            # 计算每个食物的得分
            scores = []
            meal_energy_target = user_preferences.get('meal_energy_targets', {}).get(meal_type)
            current_energy = sum(item.get('energy', 0) for item in menu_items)
            
            for _, food in category_foods.iterrows():
                food_name = food['食物名称(中文)']
                
                # 计算基础营养得分
                base_score = self.food_processor.calculate_nutrition_score(
                    food, user_preferences, meal_type
                )
                
                # 考虑食物相配性
                if menu_items:
                    compatibility_scores = []
                    for selected_item in menu_items:
                        compatibility = self.food_processor.combination_rules.check_compatibility(
                            food_name,
                            selected_item['food_name']
                        )
                        compatibility_scores.append(compatibility.value)
                    # 使用最低相配性分数
                    base_score *= (min(compatibility_scores) / 3.0)
                
                # 应用季节性加成
                if category in ['蔬菜', '水果'] and \
                   food_name in seasonal_foods[season].get(category, []):
                    base_score *= seasonal_bonus
                    
                # 考虑能量目标
                if meal_energy_target:
                    food_energy = food['能量(千卡)']
                    remaining_energy = meal_energy_target - current_energy
                    # 如果食物能量更接近目标，得分更高
                    energy_score = 1 - abs(food_energy - remaining_energy) / remaining_energy
                    base_score *= (0.7 + 0.3 * max(0, energy_score))
                    
                # 考虑体质匹配度
                if 'constitution' in user_preferences:
                    constitution_score = self.food_processor.combination_rules.evaluate_food_for_constitution(
                        food_name, user_preferences['constitution']
                    )
                    base_score *= (0.7 + 0.3 * constitution_score)
                    
                # 获取食物功效并根据需求调整得分
                properties = self.food_processor.combination_rules.get_food_properties(food_name)
                if properties['properties']:
                    # 根据用户的健康目标调整得分
                    if user_preferences.get('health_goals'):
                        goal_matching_score = self._evaluate_goal_matching(
                            properties['properties'],
                            user_preferences['health_goals']
                        )
                        base_score *= (0.8 + 0.2 * goal_matching_score)
                    
                scores.append((food['食物名称(中文)'], base_score))
                
            # 选择得分最高的食物
            scores.sort(key=lambda x: x[1], reverse=True)
            selected_foods = scores[:count]
            
            # 添加到菜单
            for food_name, _ in selected_foods:
                menu_items.append({
                    'food_name': food_name,
                    'portion': portion,
                    'category': category
                })
                
        return menu_items
        
    def _evaluate_goal_matching(self, food_properties: List[str],
                              health_goals: List[str]) -> float:
        """
        评估食物功效与健康目标的匹配程度
        
        Args:
            food_properties: 食物的功效列表
            health_goals: 用户的健康目标列表
            
        Returns:
            匹配度评分（0-1）
        """
        # 定义健康目标与功效的关联
        goal_property_mapping = {
            '减重': {'清热', '健脾'},
            '增重': {'健脾', '温补'},
            '改善消化': {'健脾', '温补'},
            '补血养气': {'补血', '温补'},
            '降火': {'清热', '凉补'},
            '改善失眠': {'清热', '润燥'},
            '增强免疫': {'温补', '健脾'}
        }
        
        total_score = 0
        matched_goals = 0
        
        for goal in health_goals:
            if goal in goal_property_mapping:
                matched_goals += 1
                # 计算该目标与食物功效的匹配程度
                desired_properties = goal_property_mapping[goal]
                matching_properties = set(food_properties) & desired_properties
                if matching_properties:
                    total_score += len(matching_properties) / len(desired_properties)
                    
        if matched_goals == 0:
            return 0.5  # 如果没有匹配的目标，返回中性评分
            
        return total_score / matched_goals
        
    def _select_meal_template(self, meal_type: str,
                            user_preferences: Dict[str, any]) -> Dict[str, any]:
        """选择适合的餐点模板"""
        templates = self.meal_templates[meal_type]
        template_scores = []
        
        for template in templates:
            score = 0
            
            # 根据健康目标评分
            if user_preferences.get('health_goal') == HealthGoal.WEIGHT_LOSS.value:
                # 低碳水模板得分高
                carb_components = sum(1 for c in template['components'] 
                                    if c in ['主食', '谷物', '全谷物'])
                score -= carb_components * 2
                
            elif user_preferences.get('health_goal') == HealthGoal.MUSCLE_GAIN.value:
                # 高蛋白模板得分高
                protein_count = sum(count for comp, (count, _) in template['components'].items()
                                  if comp == '蛋白质')
                score += protein_count * 3
                
            # 根据用餐时间评分
            if meal_type == '晚餐' and '清淡晚餐' in template['name']:
                score += 2
                
            # 根据饮食偏好评分
            if user_preferences.get('vegetarian'):
                protein_components = sum(1 for c in template['components'] 
                                      if c == '蛋白质')
                score -= protein_components
                
            template_scores.append((template, score))
            
        # 选择得分最高的模板
        template_scores.sort(key=lambda x: x[1], reverse=True)
        return template_scores[0][0]