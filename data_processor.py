import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Union
import logging
from src.food_recommender import RecommenderTrainer, create_user_features, create_food_features
from src.food_combination_rules import FoodCombinationRules
from src.recipe_scorer import RecipeScorer, MealType
from src.health_advisor import HealthAdviceGenerator
from src.menu_generator import MenuGenerator
from src.menu_analyzer import MenuAnalyzer
import torch

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FoodDataProcessor:
    def __init__(self, data_path):
        """初始化数据处理器"""
        self.data_path = data_path
        self.df = None
        self.raw_data = None
        self.processed_data = None
        self.nutrition_columns = [
            '能量(千卡)', '蛋白质(克)', '脂肪(克)', '碳水化合物(克)', 
            '膳食纤维(克)', '维生素A(μg)', '维生素C(mg)', '维生素E(mg)',
            '胡萝卜素(μg)', '硫胺素(mg)', '核黄素(mg)', '烟酸(mg)',
            '胆固醇(mg)', '镁(mg)', '钙(mg)', '铁(mg)', '锌(mg)',
            '铜(mg)', '锰(mg)', '钾(mg)', '磷(mg)', '钠(mg)', '硒(μg)'
        ]
        self.load_data()
        self.clean_data()
        self.categorize_foods()
        
        # 初始化推荐模型
        self.food_features = create_food_features(self.processed_data)
        self.recommender = RecommenderTrainer(
            n_foods=len(self.processed_data),
            n_user_features=10  # 用户特征维度（根据create_user_features的输出维度）
        )
        
        # 初始化食物组合规则
        self.combination_rules = FoodCombinationRules()
        # 用于跟踪已选择的食物
        self.selected_foods = []
        # 初始化食谱评分系统
        self.recipe_scorer = RecipeScorer()
        # 初始化健康建议生成器
        self.health_advisor = HealthAdviceGenerator()
        # 初始化菜单生成器
        self.menu_generator = MenuGenerator(self, self.recipe_scorer)

    def load_data(self):
        """加载原始数据"""
        try:
            logger.info(f"正在从 {self.data_path} 加载数据...")
            self.raw_data = pd.read_csv(self.data_path)
            logger.info(f"成功加载数据，共 {len(self.raw_data)} 条记录")
        except Exception as e:
            logger.error(f"加载数据失败: {str(e)}")
            raise
            
    def clean_data(self):
        """清洗和预处理数据"""
        if self.raw_data is None:
            raise ValueError("请先加载数据")
        
        logger.info("开始数据清洗...")
        self.processed_data = self.raw_data.copy()
        
        # 1. 处理缺失值
        self._handle_missing_values()
        
        # 2. 移除重复记录
        self._remove_duplicates()
        
        # 3. 标准化数值列
        self._normalize_numeric_columns()
        
        # 4. 处理异常值
        self._handle_outliers()
        
        # 5. 添加派生特征
        self._add_derived_features()
        
        # 6. 更新主数据框
        self.df = self.processed_data
        logger.info("数据清洗完成")
        
    def _handle_missing_values(self):
        """处理缺失值"""
        logger.info("处理缺失值...")
        
        # 统计每列的缺失值
        missing_stats = self.processed_data[self.nutrition_columns].isnull().sum()
        logger.info(f"缺失值统计:\n{missing_stats}")
        
        # 对必需字段进行过滤
        self.processed_data = self.processed_data[
            self.processed_data['食物名称(中文)'].notna() & 
            self.processed_data['能量(千卡)'].notna() & 
            self.processed_data['蛋白质(克)'].notna()
        ]
        
        for col in self.nutrition_columns:
            # 对营养成分使用中位数填充
            if self.processed_data[col].isnull().any():
                median_value = self.processed_data[col].median()
                self.processed_data[col].fillna(median_value, inplace=True)
                logger.info(f"列 {col} 的缺失值已用中位数 {median_value:.2f} 填充")
                
    def _remove_duplicates(self):
        """移除重复记录"""
        initial_count = len(self.processed_data)
        self.processed_data.drop_duplicates(subset=['食物名称(中文)'], keep='first', inplace=True)
        removed_count = initial_count - len(self.processed_data)
        logger.info(f"已移除 {removed_count} 条重复记录")
        
    def _normalize_numeric_columns(self):
        """标准化数值列"""
        logger.info("标准化数值列...")
        
        for col in self.nutrition_columns:
            # 确保列为数值类型
            self.processed_data[col] = pd.to_numeric(self.processed_data[col], errors='coerce')
            
            # 将异常值（小于0）设置为0
            self.processed_data.loc[self.processed_data[col] < 0, col] = 0
            
            # Min-Max标准化到[0,1]区间
            if self.processed_data[col].std() != 0:
                min_val = self.processed_data[col].min()
                max_val = self.processed_data[col].max()
                self.processed_data[f'{col}_normalized'] = (self.processed_data[col] - min_val) / (max_val - min_val)
                logger.info(f"列 {col} 已标准化")
                
    def _handle_outliers(self):
        """处理异常值"""
        logger.info("处理异常值...")
        
        for col in self.nutrition_columns:
            # 计算IQR
            Q1 = self.processed_data[col].quantile(0.25)
            Q3 = self.processed_data[col].quantile(0.75)
            IQR = Q3 - Q1
            
            # 定义异常值范围
            lower_bound = Q1 - 1.5 * IQR
            upper_bound = Q3 + 1.5 * IQR
            
            # 将异常值替换为边界值
            outliers_count = sum((self.processed_data[col] < lower_bound) | (self.processed_data[col] > upper_bound))
            self.processed_data[col] = self.processed_data[col].astype(float)  # 转换为float类型
            self.processed_data.loc[self.processed_data[col] < lower_bound, col] = float(lower_bound)
            self.processed_data.loc[self.processed_data[col] > upper_bound, col] = float(upper_bound)
            
            if outliers_count > 0:
                logger.info(f"列 {col} 中发现并处理了 {outliers_count} 个异常值")
                
    def _add_derived_features(self):
        """添加派生特征"""
        logger.info("添加派生特征...")
        
        # 1. 计算宏量营养素比例
        total_macros = self.processed_data['蛋白质(克)'] * 4 + \
                      self.processed_data['脂肪(克)'] * 9 + \
                      self.processed_data['碳水化合物(克)'] * 4
        
        self.processed_data['蛋白质比例'] = (self.processed_data['蛋白质(克)'] * 4 / total_macros).fillna(0)
        self.processed_data['脂肪比例'] = (self.processed_data['脂肪(克)'] * 9 / total_macros).fillna(0)
        self.processed_data['碳水比例'] = (self.processed_data['碳水化合物(克)'] * 4 / total_macros).fillna(0)
        
        # 2. 计算营养密度分数
        self.processed_data['营养密度'] = (
            self.processed_data['维生素A(μg)'].fillna(0) / 800 +
            self.processed_data['维生素C(mg)'].fillna(0) / 100 +
            self.processed_data['钙(mg)'].fillna(0) / 800 +
            self.processed_data['铁(mg)'].fillna(0) / 14
        ) / 4
        
        # 3. 添加健康指数
        self.processed_data['健康指数'] = (
            self.processed_data['营养密度'] * 0.4 +
            self.processed_data['膳食纤维(克)'].fillna(0) / 25 * 0.3 +
            (1 - self.processed_data['钠(mg)'].fillna(0) / 2000) * 0.3
        ).clip(0, 1)
        
        # 4. 标准化每日营养素摄入量
        self._normalize_daily_nutrition()
        
        # 5. 计算营养均衡分数
        self._calculate_nutrition_balance_score()
        
        logger.info("派生特征添加完成")
        
    def _normalize_daily_nutrition(self):
        """标准化每日营养素摄入量（基于中国居民膳食营养素参考摄入量）"""
        logger.info("标准化每日营养素摄入量...")
        
        # 定义每日推荐摄入量（DRI）
        daily_reference_intake = {
            '能量(千卡)': 2200,  # 基于中等强度体力活动水平
            '蛋白质(克)': 65,
            '脂肪(克)': 73,  # 基于总能量的30%
            '碳水化合物(克)': 303,  # 基于总能量的55%
            '膳食纤维(克)': 25,
            '维生素A(μg)': 800,
            '维生素C(mg)': 100,
            '维生素E(mg)': 14,
            '钙(mg)': 800,
            '铁(mg)': 12,
            '锌(mg)': 11,
            '硒(μg)': 50,
            '钾(mg)': 2000,
            '钠(mg)': 2000,  # 推荐限量
        }
        
        # 计算每100克食物中各营养素占DRI的百分比
        for nutrient, dri in daily_reference_intake.items():
            if nutrient in self.processed_data.columns:
                col_name = f'{nutrient}_DRI比例'
                self.processed_data[col_name] = (self.processed_data[nutrient] / dri * 100).clip(0, 100)
                logger.info(f"已计算{nutrient}的DRI比例")
                
    def _calculate_nutrition_balance_score(self):
        """计算营养均衡分数"""
        logger.info("计算营养均衡分数...")
        
        # 1. 宏量营养素平衡分数 (40分)
        macro_balance = 40 * (
            (1 - abs(self.processed_data['蛋白质比例'] - 0.15)) * 0.33 +  # 理想蛋白质比例15%
            (1 - abs(self.processed_data['脂肪比例'] - 0.30)) * 0.33 +    # 理想脂肪比例30%
            (1 - abs(self.processed_data['碳水比例'] - 0.55)) * 0.34      # 理想碳水比例55%
        )
        
        # 2. 微量营养素充足度分数 (30分)
        micro_nutrients = ['维生素A(μg)_DRI比例', '维生素C(mg)_DRI比例', '钙(mg)_DRI比例', 
                         '铁(mg)_DRI比例', '锌(mg)_DRI比例', '硒(μg)_DRI比例']
        micro_score = 30 * self.processed_data[micro_nutrients].mean(axis=1) / 100
        
        # 3. 其他健康因素分数 (30分)
        health_factors = 30 * (
            (self.processed_data['膳食纤维(克)_DRI比例'] / 100) * 0.5 +
            (1 - self.processed_data['钠(mg)_DRI比例'] / 100) * 0.5  # 钠摄入越少越好
        )
        
        # 计算总分
        self.processed_data['营养均衡分数'] = (macro_balance + micro_score + health_factors).round(1)
        logger.info("营养均衡分数计算完成")

    def categorize_foods(self):
        """将食物分类"""
        self.food_categories = {
            '主食': ['Baked Products', 'Cereal Grains and Pasta'],
            '蛋白质': ['Poultry Products', 'Beef Products', 'Finfish and Shellfish Products',
                    'Legumes and Legume Products', 'Dairy and Egg Products'],
            '蔬菜': ['Vegetables and Vegetable Products'],
            '水果': ['Fruits and Fruit Juices'],
            '调味品': ['Spices and Herbs', 'Soups, Sauces, and Gravies']
        }
        
        # 为每个食物添加简化分类
        def get_simple_category(food_category):
            for simple_cat, categories in self.food_categories.items():
                if food_category in categories:
                    return simple_cat
            return '其他'
            
        self.df['简化分类'] = self.df['食物类别'].apply(get_simple_category)

    def get_food_by_category(self, simple_category):
        """获取特定分类的食物"""
        return self.df[self.df['简化分类'] == simple_category]

    def calculate_nutrition_score(self, food_row, user_preferences, meal_type):
        """计算食物的营养得分"""
        score = 0
        
        # 基础营养得分计算
        if user_preferences.get('goal') == '减重':
            # 减重目标：低热量，高蛋白，低脂肪
            score -= food_row['能量(千卡)'] * 0.3
            score += food_row['蛋白质(克)'] * 2
            score -= food_row['脂肪(克)'] * 0.5
        elif user_preferences.get('goal') == '增肌':
            # 增肌目标：高蛋白，适量热量，适量碳水
            score += food_row['蛋白质(克)'] * 3
            score += food_row['能量(千卡)'] * 0.1
            score += food_row['碳水化合物(克)'] * 0.2
        
        # 特殊需求调整
        if user_preferences.get('digestion') == '敏感':
            # 胃部敏感：优先选择易消化的食物
            score += food_row['膳食纤维(克)'] * 0.5  # 适量膳食纤维
            score -= food_row['脂肪(克)'] * 0.3      # 降低高脂食物的分数
        
        # 根据餐点类型调整得分
        if meal_type == '早餐':
            # 早餐偏好容易消化的食物
            score += (food_row['碳水化合物(克)'] * 0.3 if food_row['碳水化合物(克)'] < 30 else 0)
        elif meal_type == '午餐':
            # 午餐需要提供充足能量
            score += food_row['能量(千卡)'] * 0.1
        elif meal_type == '晚餐':
            # 晚餐偏好低脂肪
            score -= food_row['脂肪(克)'] * 0.5
            
        # 考虑食物组合规则
        if hasattr(self, 'combination_rules'):
            # 检查与已选食物的相配性
            if hasattr(self, 'selected_foods') and self.selected_foods:
                compatibility_scores = []
                for selected_food in self.selected_foods:
                    compatibility = self.combination_rules.check_compatibility(
                        food_row['食物名称(中文)'], selected_food)
                    compatibility_scores.append(compatibility.value)
                # 使用最低相配性评分影响总分
                min_compatibility = min(compatibility_scores)
                score += min_compatibility * 2  # 相配性对得分的权重
                
            # 检查健康限制
            if user_preferences.get('health_conditions'):
                restricted_foods = self.combination_rules.get_restrictions(
                    user_preferences['health_conditions'])
                if food_row['食物名称(中文)'] in restricted_foods:
                    score -= 100  # 显著降低不适合的食物的得分
        
        return score

    def get_meal_foods(self, user_preferences, meal_type):
        """获取特定餐点的食物组合"""
        meal_foods = []
        
        # 定义每餐需要的食物类型
        meal_components = {
            '早餐': [('主食', 1), ('蛋白质', 1), ('水果', 1)],
            '午餐': [('主食', 1), ('蛋白质', 1), ('蔬菜', 2)],
            '晚餐': [('主食', 1), ('蛋白质', 1), ('蔬菜', 2)]
        }
        
        # 获取用户特征
        user_features = create_user_features(user_preferences)
        
        # 为每个所需的食物类型选择食物
        for category, count in meal_components[meal_type]:
            category_foods = self.get_food_by_category(category)
            if len(category_foods) == 0:
                continue
                
            # 使用深度学习模型预测得分
            food_indices = torch.LongTensor(category_foods.index.values)
            user_features_batch = user_features.unsqueeze(0).repeat(len(food_indices), 1)
            
            # 获取模型预测分数
            predicted_scores = self.recommender.predict(food_indices, user_features_batch)
            
            # 结合模型预测和规则得分
            scores = []
            for idx, food in category_foods.iterrows():
                # 获取规则基础得分
                rule_score = self.calculate_nutrition_score(food, user_preferences, meal_type)
                # 获取模型预测得分
                model_score = predicted_scores[category_foods.index.get_loc(idx)][0]
                # 组合两种得分（这里使用简单加权平均）
                combined_score = 0.7 * model_score + 0.3 * rule_score
                
                scores.append({
                    'food_name': food['食物名称(中文)'],
                    'score': combined_score,
                    'nutrition': {
                        '热量': food['能量(千卡)'],
                        '蛋白质': food['蛋白质(克)'],
                        '脂肪': food['脂肪(克)'],
                        '碳水': food['碳水化合物(克)'],
                        '膳食纤维': food['膳食纤维(克)']
                    }
                })
            
            # 选择得分最高的食物
            if scores:
                scores.sort(key=lambda x: x['score'], reverse=True)
                meal_foods.extend(scores[:count])
        
        return meal_foods
        
    def get_recipe_score(self, recipe):
        """获取食谱的评分"""
        return self.recipe_scorer.score_recipe(recipe)
        
    def get_health_advice(self, user_data, food_history):
        """获取健康建议"""
        return self.health_advisor.generate_advice(user_data, food_history)
        
    def generate_daily_menu(self, user_preferences, health_goals):
        """生成每日菜单"""
        return self.menu_generator.generate_daily_menu(user_preferences, health_goals)
        
    def generate_weekly_menu(self, user_preferences, health_goals):
        """生成每周菜单"""
        return self.menu_generator.generate_weekly_menu(user_preferences, health_goals)
        
    def optimize_menu(self, menu, user_feedback):
        """根据用户反馈优化菜单"""
        return self.menu_generator.optimize_menu(menu, user_feedback)
        
    def analyze_menu_history(self, menu_history):
        """分析历史菜单数据"""
        # 使用MenuAnalyzer进行分析
        menu_analyzer = MenuAnalyzer(self)
        
        analysis_results = []
        for menu in menu_history:
            # 分析单个菜单
            menu_analysis = menu_analyzer.analyze_menu(menu)
            analysis_results.append(menu_analysis)
            
        # 汇总分析结果
        summary = self._summarize_menu_analyses(analysis_results)
        
        return {
            'detailed_analyses': analysis_results,
            'summary': summary
        }
        
    def _summarize_menu_analyses(self, analyses):
        """汇总菜单分析结果"""
        summary = {
            'average_scores': {
                'nutrition_balance': 0,
                'food_combinations': 0,
                'meal_timing': 0,
                'overall': 0
            },
            'common_issues': [],
            'improvement_suggestions': []
        }
        
        # 计算平均分数
        for analysis in analyses:
            summary['average_scores']['nutrition_balance'] += \
                analysis['scores']['nutrition_balance']
            summary['average_scores']['food_combinations'] += \
                analysis['scores']['food_combinations']
            summary['average_scores']['meal_timing'] += \
                analysis['scores']['meal_timing']
            summary['average_scores']['overall'] += \
                analysis['total_score']
                
        # 计算平均值
        n = len(analyses)
        for key in summary['average_scores']:
            summary['average_scores'][key] /= n
            
        # 识别常见问题
        issue_counter = {}
        for analysis in analyses:
            for suggestion in analysis['overall_suggestions']:
                if suggestion not in issue_counter:
                    issue_counter[suggestion] = 0
                issue_counter[suggestion] += 1
                
        # 提取出现频率较高的问题
        threshold = n * 0.3  # 如果问题出现在30%以上的菜单中，认为是常见问题
        for issue, count in issue_counter.items():
            if count >= threshold:
                summary['common_issues'].append({
                    'issue': issue,
                    'frequency': count / n
                })
                
        # 生成改进建议
        if summary['average_scores']['nutrition_balance'] < 70:
            summary['improvement_suggestions'].append(
                "需要注意营养均衡，建议参考每日推荐摄入量合理搭配"
            )
        if summary['average_scores']['food_combinations'] < 70:
            summary['improvement_suggestions'].append(
                "存在不当的食物搭配，建议注意食物相生相克"
            )
        if summary['average_scores']['meal_timing'] < 70:
            summary['improvement_suggestions'].append(
                "餐点时间和能量分配有待优化"
            )
            
        return summary
        
    def evaluate_recipe(self, foods: List[str], portions: List[float],
                          meal_type: str, user_preferences: Dict[str, any]) -> Dict[str, any]:
        """
        评估食谱的营养价值和合理性
        
        Args:
            foods: 食物名称列表
            portions: 份量列表（克）
            meal_type: 餐点类型
            user_preferences: 用户偏好
            
        Returns:
            评分结果
        """
        # 获取食物详细信息
        food_details = []
        total_nutrition = {col: 0.0 for col in self.nutrition_columns}
        compatibility_scores = []
        
        for i, (food_name, portion) in enumerate(zip(foods, portions)):
            food_data = self.processed_data[self.processed_data['食物名称(中文)'] == food_name]
            if len(food_data) == 0:
                raise ValueError(f"未找到食物: {food_name}")
                
            food_row = food_data.iloc[0]
            
            # 计算实际营养摄入
            for col in self.nutrition_columns:
                total_nutrition[col] += food_row[col] * (portion / 100)
                
            # 检查食物相配性
            if i > 0:
                compatibility = self.combination_rules.check_compatibility(foods[0], food_name)
                compatibility_scores.append(compatibility.value / 3.0)  # 归一化到[0,1]
                
            food_details.append({
                'name': food_name,
                'portion': portion,
                'category': food_row['简化分类'],
                'nutrition': {col: food_row[col] * (portion / 100) for col in self.nutrition_columns}
            })
        
        # 准备评分所需的数据
        recipe_data = {
            'foods': food_details,
            'nutrition': total_nutrition,
            'compatibility_scores': compatibility_scores
        }
        
        # 进行评分
        return self.recipe_scorer.score_recipe(
            recipe_data,
            MealType(meal_type),
            user_preferences
        )
        
    def evaluate_daily_menu(self, daily_menu: Dict[str, List[Dict]],
                          user_preferences: Dict[str, any]) -> Dict[str, any]:
        """
        评估一天的菜单
        
        Args:
            daily_menu: 一天的菜单，格式为 {餐点类型: [{food_name: str, portion: float}, ...]}
            user_preferences: 用户偏好
            
        Returns:
            评分结果
        """
        formatted_menu = {}
        
        for meal_type, foods in daily_menu.items():
            # 评估每一餐
            food_names = [f['food_name'] for f in foods]
            portions = [f['portion'] for f in foods]
            
            meal_evaluation = self.evaluate_recipe(
                food_names, portions, meal_type, user_preferences
            )
            
            formatted_menu[MealType(meal_type)] = {
                'foods': foods,
                'nutrition': meal_evaluation['nutrition'],
                'score': meal_evaluation['total_score']
            }
            
        # 评估整天的菜单
        return self.recipe_scorer.score_daily_menu(formatted_menu, user_preferences)
        
    def recommend_compatible_foods(self, base_food: str, meal_type: str, 
                                 user_preferences: Dict[str, any], n: int = 5) -> List[Dict]:
        """
        推荐与基础食物相配的食物
        
        Args:
            base_food: 基础食物名称
            meal_type: 餐点类型（早餐/午餐/晚餐）
            user_preferences: 用户偏好
            n: 推荐数量
            
        Returns:
            推荐食物列表
        """
        # 获取当前餐点可用的食物类别
        meal_components = {
            '早餐': ['主食', '蛋白质', '水果'],
            '午餐': ['主食', '蛋白质', '蔬菜'],
            '晚餐': ['主食', '蛋白质', '蔬菜']
        }
        
        available_categories = meal_components.get(meal_type, [])
        all_compatible_foods = []
        
        # 获取基础食物所在类别
        base_food_data = self.processed_data[self.processed_data['食物名称(中文)'] == base_food]
        if len(base_food_data) == 0:
            raise ValueError(f"未找到食物: {base_food}")
            
        base_food_category = base_food_data['简化分类'].iloc[0]
        
        # 获取其他类别的食物
        for category in available_categories:
            if category == base_food_category:
                continue
                
            category_foods = self.get_food_by_category(category)
            
            # 获取该类别中与基础食物相配的食物
            for _, food in category_foods.iterrows():
                food_name = food['食物名称(中文)']
                compatibility = self.combination_rules.check_compatibility(base_food, food_name)
                
                if compatibility != self.combination_rules.FoodCompatibility.BAD:
                    # 计算食物得分
                    nutrition_score = self.calculate_nutrition_score(food, user_preferences, meal_type)
                    
                    # 使用深度学习模型获取预测得分
                    food_idx = food.name
                    user_features = create_user_features(user_preferences)
                    user_features_batch = user_features.unsqueeze(0)
                    predicted_score = self.recommender.predict(
                        torch.LongTensor([food_idx]), 
                        user_features_batch
                    )[0][0]
                    
                    # 综合评分
                    final_score = (
                        0.4 * predicted_score +  # 模型预测分数
                        0.3 * nutrition_score +  # 营养得分
                        0.3 * compatibility.value  # 相配性得分
                    )
                    
                    all_compatible_foods.append({
                        'food_name': food_name,
                        'category': category,
                        'compatibility': compatibility.name,
                        'score': final_score,
                        'nutrition': {
                            '热量': food['能量(千卡)'],
                            '蛋白质': food['蛋白质(克)'],
                            '脂肪': food['脂肪(克)'],
                            '碳水': food['碳水化合物(克)'],
                            '膳食纤维': food['膳食纤维(克)']
                        }
                    })
        
        # 按得分排序并返回前n个推荐
        all_compatible_foods.sort(key=lambda x: x['score'], reverse=True)
        return all_compatible_foods[:n]