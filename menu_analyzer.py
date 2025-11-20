import pandas as pd
from typing import Dict, List, Optional
from src.food_combination_rules import FoodCombinationRules
from src.recipe_scorer import RecipeScorer, MealType

class MenuAnalyzer:
    def __init__(self, data_processor):
        """
        初始化菜单分析器
        
        Args:
            data_processor: FoodDataProcessor实例
        """
        self.data_processor = data_processor
        self.combination_rules = FoodCombinationRules()
        self.recipe_scorer = RecipeScorer()
        
    def analyze_nutrient_distribution(self, menu: Dict[str, List[Dict]]) -> Dict[str, float]:
        """
        分析菜单的营养素分布
        
        Args:
            menu: 菜单数据，格式为 {meal_type: [{food_name: str, portion: float}, ...]}
            
        Returns:
            各营养素的分布情况
        """
        total_nutrition = {
            '能量(千卡)': 0, '蛋白质(克)': 0, '脂肪(克)': 0, 
            '碳水化合物(克)': 0, '膳食纤维(克)': 0
        }
        
        # 计算总营养摄入
        for meal_type, foods in menu.items():
            for food in foods:
                food_data = self.data_processor.df[
                    self.data_processor.df['食物名称(中文)'] == food['food_name']
                ].iloc[0]
                
                for nutrient in total_nutrition.keys():
                    total_nutrition[nutrient] += food_data[nutrient] * (food['portion'] / 100)
                    
        # 计算营养素分布比例
        total_energy = (total_nutrition['蛋白质(克)'] * 4 + 
                       total_nutrition['脂肪(克)'] * 9 + 
                       total_nutrition['碳水化合物(克)'] * 4)
                       
        distribution = {
            '蛋白质比例': (total_nutrition['蛋白质(克)'] * 4 / total_energy * 100),
            '脂肪比例': (total_nutrition['脂肪(克)'] * 9 / total_energy * 100),
            '碳水比例': (total_nutrition['碳水化合物(克)'] * 4 / total_energy * 100),
        }
        
        return distribution
        
    def check_nutrition_balance(self, menu: Dict[str, List[Dict]]) -> Dict[str, any]:
        """
        检查菜单的营养平衡性
        
        Args:
            menu: 菜单数据
            
        Returns:
            营养平衡评估结果
        """
        distribution = self.analyze_nutrient_distribution(menu)
        
        # 定义理想比例范围
        ideal_ranges = {
            '蛋白质比例': (10, 20),  # 10-20%
            '脂肪比例': (20, 30),    # 20-30%
            '碳水比例': (50, 65)     # 50-65%
        }
        
        balance_scores = {}
        suggestions = []
        
        for nutrient, (min_val, max_val) in ideal_ranges.items():
            actual_val = distribution[nutrient]
            
            # 计算该营养素的平衡得分
            if min_val <= actual_val <= max_val:
                score = 100
            else:
                if actual_val < min_val:
                    diff = min_val - actual_val
                    score = 100 - (diff / min_val * 100)
                else:
                    diff = actual_val - max_val
                    score = 100 - (diff / max_val * 100)
                    
                # 添加建议
                if actual_val < min_val:
                    suggestions.append(f"{nutrient}偏低，建议增加摄入")
                else:
                    suggestions.append(f"{nutrient}偏高，建议适当减少")
                    
            balance_scores[nutrient] = score
            
        return {
            'distribution': distribution,
            'balance_scores': balance_scores,
            'suggestions': suggestions,
            'overall_score': sum(balance_scores.values()) / len(balance_scores)
        }
        
    def analyze_food_combinations(self, menu: Dict[str, List[Dict]]) -> Dict[str, any]:
        """
        分析菜单中的食物搭配
        
        Args:
            menu: 菜单数据
            
        Returns:
            食物搭配分析结果
        """
        combination_analysis = {
            'compatibility_scores': [],
            'problematic_combinations': [],
            'suggestions': []
        }
        
        for meal_type, foods in menu.items():
            meal_foods = [food['food_name'] for food in foods]
            
            # 检查每对食物的相配性
            for i in range(len(meal_foods)):
                for j in range(i + 1, len(meal_foods)):
                    compatibility = self.combination_rules.check_compatibility(
                        meal_foods[i], meal_foods[j])
                    
                    combination_analysis['compatibility_scores'].append({
                        'meal': meal_type,
                        'food1': meal_foods[i],
                        'food2': meal_foods[j],
                        'compatibility': compatibility.name
                    })
                    
                    if compatibility.value < 2:  # 不太相配或相冲
                        combination_analysis['problematic_combinations'].append({
                            'meal': meal_type,
                            'food1': meal_foods[i],
                            'food2': meal_foods[j],
                            'issue': f"这两种食物{compatibility.name}"
                        })
                        
                        # 添加建议
                        suggestion = f"建议在{meal_type}中避免同时食用{meal_foods[i]}和{meal_foods[j]}"
                        combination_analysis['suggestions'].append(suggestion)
                        
        return combination_analysis
        
    def analyze_meal_timing(self, menu: Dict[str, List[Dict]]) -> Dict[str, any]:
        """
        分析餐点时间分配和能量分配
        
        Args:
            menu: 菜单数据
            
        Returns:
            餐点分析结果
        """
        meal_analysis = {
            'energy_distribution': {},
            'suggestions': []
        }
        
        # 计算每餐的能量
        total_energy = 0
        meal_energies = {}
        
        for meal_type, foods in menu.items():
            meal_energy = 0
            for food in foods:
                food_data = self.data_processor.df[
                    self.data_processor.df['食物名称(中文)'] == food['food_name']
                ].iloc[0]
                meal_energy += food_data['能量(千卡)'] * (food['portion'] / 100)
                
            meal_energies[meal_type] = meal_energy
            total_energy += meal_energy
            
        # 计算每餐能量占比
        for meal_type, energy in meal_energies.items():
            percentage = (energy / total_energy) * 100
            meal_analysis['energy_distribution'][meal_type] = percentage
            
            # 检查能量分配是否合理
            if meal_type == '早餐':
                if percentage < 25:
                    meal_analysis['suggestions'].append(
                        "早餐能量比例偏低，建议增加到25-30%"
                    )
                elif percentage > 30:
                    meal_analysis['suggestions'].append(
                        "早餐能量比例偏高，建议控制在25-30%"
                    )
            elif meal_type == '午餐':
                if percentage < 35:
                    meal_analysis['suggestions'].append(
                        "午餐能量比例偏低，建议增加到35-40%"
                    )
                elif percentage > 40:
                    meal_analysis['suggestions'].append(
                        "午餐能量比例偏高，建议控制在35-40%"
                    )
            elif meal_type == '晚餐':
                if percentage < 30:
                    meal_analysis['suggestions'].append(
                        "晚餐能量比例偏低，建议增加到30-35%"
                    )
                elif percentage > 35:
                    meal_analysis['suggestions'].append(
                        "晚餐能量比例偏高，建议控制在30-35%"
                    )
                    
        return meal_analysis
        
    def analyze_menu(self, menu: Dict[str, List[Dict]], 
                    user_preferences: Optional[Dict[str, any]] = None) -> Dict[str, any]:
        """
        综合分析菜单
        
        Args:
            menu: 菜单数据
            user_preferences: 用户偏好（可选）
            
        Returns:
            综合分析结果
        """
        analysis = {
            'nutrition_balance': self.check_nutrition_balance(menu),
            'food_combinations': self.analyze_food_combinations(menu),
            'meal_timing': self.analyze_meal_timing(menu)
        }
        
        # 总体评分
        scores = {
            'nutrition_balance': analysis['nutrition_balance']['overall_score'],
            'food_combinations': (100 - len(analysis['food_combinations']['problematic_combinations']) * 20),
            'meal_timing': 100  # 基础分
        }
        
        # 根据餐点时间分配建议调整评分
        scores['meal_timing'] -= len(analysis['meal_timing']['suggestions']) * 10
        
        # 计算加权总分
        weights = {'nutrition_balance': 0.4, 'food_combinations': 0.3, 'meal_timing': 0.3}
        total_score = sum(score * weights[key] for key, score in scores.items())
        
        analysis['scores'] = scores
        analysis['total_score'] = total_score
        
        # 生成总体建议
        overall_suggestions = []
        if total_score < 60:
            overall_suggestions.append("菜单需要重大调整，建议参考具体分析结果进行改进")
        elif total_score < 80:
            overall_suggestions.append("菜单有待优化，可以根据建议进行适当调整")
        else:
            overall_suggestions.append("菜单整体较为合理，可以保持或进行小幅优化")
            
        # 添加针对性建议
        if scores['nutrition_balance'] < 70:
            overall_suggestions.extend(analysis['nutrition_balance']['suggestions'])
        if scores['food_combinations'] < 70:
            overall_suggestions.extend(analysis['food_combinations']['suggestions'])
        if scores['meal_timing'] < 70:
            overall_suggestions.extend(analysis['meal_timing']['suggestions'])
            
        analysis['overall_suggestions'] = overall_suggestions
        
        return analysis