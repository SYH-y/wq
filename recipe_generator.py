import pandas as pd
import numpy as np
from itertools import combinations

class RecipeGenerator:
    def __init__(self, food_data_path):
        """初始化食谱生成器"""
        self.food_df = pd.read_csv(food_data_path)
        self.recipe_templates = self._create_recipe_templates()
        
    def _create_recipe_templates(self):
        """创建食谱模板"""
        templates = {
            '早餐': [
                {
                    'name': '传统早餐',
                    'components': {
                        '主食': 1,  # 如：馒头、面包
                        '蛋白质': 1,  # 如：鸡蛋、豆浆
                        '水果': 1  # 如：苹果、香蕉
                    }
                },
                {
                    'name': '西式早餐',
                    'components': {
                        '主食': 1,  # 如：面包、燕麦
                        '蛋白质': 1,  # 如：牛奶、鸡蛋
                        '水果': 1  # 如：水果
                    }
                },
                {
                    'name': '轻食早餐',
                    'components': {
                        '谷物': 1,  # 如：燕麦、谷物
                        '乳制品': 1,  # 如：酸奶
                        '水果': 2  # 如：各种水果
                    }
                }
            ],
            '午餐': [
                {
                    'name': '标准午餐',
                    'components': {
                        '主食': 1,  # 如：米饭
                        '蛋白质': 1,  # 如：肉类
                        '蔬菜': 2  # 如：各种蔬菜
                    }
                },
                {
                    'name': '轻食午餐',
                    'components': {
                        '全谷物': 1,  # 如：糙米、藜麦
                        '蛋白质': 1,  # 如：鸡胸肉
                        '蔬菜': 2  # 如：沙拉蔬菜
                    }
                },
                {
                    'name': '素食午餐',
                    'components': {
                        '主食': 1,  # 如：米饭
                        '植物蛋白': 1,  # 如：豆制品
                        '蔬菜': 2  # 如：各种蔬菜
                    }
                }
            ],
            '晚餐': [
                {
                    'name': '标准晚餐',
                    'components': {
                        '主食': 1,  # 如：米饭
                        '蛋白质': 1,  # 如：肉类
                        '蔬菜': 2  # 如：各种蔬菜
                    }
                },
                {
                    'name': '低碳水晚餐',
                    'components': {
                        '蛋白质': 1,  # 如：肉类
                        '蔬菜': 3  # 如：各种蔬菜
                    }
                },
                {
                    'name': '养生晚餐',
                    'components': {
                        '杂粮': 1,  # 如：小米、燕麦
                        '蛋白质': 1,  # 如：鱼类
                        '蔬菜': 2  # 如：各种蔬菜
                    }
                }
            ]
        }
        return templates
    
    def generate_recipes(self, n_recipes=1000):
        """生成食谱数据"""
        recipes = []
        
        for _ in range(n_recipes):
            # 随机选择一个用餐时间
            meal_time = np.random.choice(['早餐', '午餐', '晚餐'])
            # 随机选择一个模板
            template = np.random.choice(self.recipe_templates[meal_time])
            
            recipe = self._create_recipe_from_template(template, meal_time)
            recipes.append(recipe)
        
        return pd.DataFrame(recipes)
    
    def _create_recipe_from_template(self, template, meal_time):
        """根据模板创建具体食谱"""
        recipe_foods = []
        total_nutrition = {
            '热量': 0,
            '蛋白质': 0,
            '脂肪': 0,
            '碳水': 0,
            '膳食纤维': 0
        }
        
        # 为每个组件选择食物
        for component, count in template['components'].items():
            foods = self._get_foods_by_category(component)
            if len(foods) > 0:
                # 随机选择指定数量的食物
                selected_foods = foods.sample(n=min(count, len(foods)))
                
                for _, food in selected_foods.iterrows():
                    recipe_foods.append(food['食物名称(中文)'])
                    # 累加营养成分
                    total_nutrition['热量'] += food.get('能量(千卡)', 0)
                    total_nutrition['蛋白质'] += food.get('蛋白质(克)', 0)
                    total_nutrition['脂肪'] += food.get('脂肪(克)', 0)
                    total_nutrition['碳水'] += food.get('碳水化合物(克)', 0)
                    total_nutrition['膳食纤维'] += food.get('膳食纤维(克)', 0)
        
        # 生成烹饪方法和注意事项
        cooking_method = self._generate_cooking_method(recipe_foods)
        notes = self._generate_recipe_notes(recipe_foods, meal_time)
        
        return {
            'recipe_id': len(self.generated_recipes) + 1,
            'name': f"{template['name']}_{len(self.generated_recipes) + 1}",
            'meal_time': meal_time,
            'template_name': template['name'],
            'foods': recipe_foods,
            'cooking_method': cooking_method,
            'notes': notes,
            'calories': round(total_nutrition['热量']),
            'protein': round(total_nutrition['蛋白质'], 1),
            'fat': round(total_nutrition['脂肪'], 1),
            'carbs': round(total_nutrition['碳水'], 1),
            'fiber': round(total_nutrition['膳食纤维'], 1)
        }
    
    def _get_foods_by_category(self, category):
        """根据类别获取食物"""
        # 这里需要根据实际数据结构调整过滤条件
        category_mapping = {
            '主食': ['Baked Products', 'Cereal Grains and Pasta'],
            '蛋白质': ['Poultry Products', 'Beef Products', 'Finfish and Shellfish Products'],
            '蔬菜': ['Vegetables and Vegetable Products'],
            '水果': ['Fruits and Fruit Juices'],
            '乳制品': ['Dairy and Egg Products'],
            '植物蛋白': ['Legumes and Legume Products']
        }
        
        if category in category_mapping:
            return self.food_df[self.food_df['食物类别'].isin(category_mapping[category])]
        return pd.DataFrame()
    
    def _generate_cooking_method(self, foods):
        """生成烹饪方法建议"""
        methods = {
            'Vegetables and Vegetable Products': ['炒', '煮', '凉拌'],
            'Poultry Products': ['煎', '烤', '炖'],
            'Beef Products': ['煎', '烤', '炖'],
            'Finfish and Shellfish Products': ['蒸', '煎', '烤'],
            'Legumes and Legume Products': ['煮', '炖']
        }
        
        cooking_instructions = []
        for food in foods:
            # 根据食物类别选择合适的烹饪方法
            food_category = self.food_df[self.food_df['食物名称(中文)'] == food]['食物类别'].iloc[0]
            if food_category in methods:
                method = np.random.choice(methods[food_category])
                cooking_instructions.append(f"{food}:{method}")
        
        return '；'.join(cooking_instructions)
    
    def _generate_recipe_notes(self, foods, meal_time):
        """生成食谱注意事项"""
        notes = []
        
        # 根据用餐时间添加注意事项
        if meal_time == '早餐':
            notes.append("建议在7:00-9:00之间食用")
            notes.append("可搭配温水或温豆浆")
        elif meal_time == '午餐':
            notes.append("建议在12:00-13:00之间食用")
            notes.append("注意细嚼慢咽，午餐后可以适当休息")
        else:  # 晚餐
            notes.append("建议在18:00-19:00之间食用")
            notes.append("晚餐清淡为宜，避免过饱")
        
        # 根据食物组合添加注意事项
        if any('牛奶' in food for food in foods) and any('水果' in food for food in foods):
            notes.append("建议牛奶和水果间隔半小时食用")
        
        if any('肉类' in food for food in foods):
            notes.append("建议搭配蔬菜，帮助消化")
        
        return '；'.join(notes)
    
    def get_recipe_combinations(self, n_days=7):
        """生成多天的食谱组合"""
        all_recipes = self.generate_recipes()
        daily_combinations = []
        
        for _ in range(n_days):
            breakfast = all_recipes[all_recipes['meal_time'] == '早餐'].sample(1).iloc[0]
            lunch = all_recipes[all_recipes['meal_time'] == '午餐'].sample(1).iloc[0]
            dinner = all_recipes[all_recipes['meal_time'] == '晚餐'].sample(1).iloc[0]
            
            daily_combinations.append({
                'date': (pd.Timestamp.now() + pd.Timedelta(days=_)).strftime('%Y-%m-%d'),
                'breakfast': breakfast['recipe_id'],
                'lunch': lunch['recipe_id'],
                'dinner': dinner['recipe_id'],
                'total_calories': breakfast['calories'] + lunch['calories'] + dinner['calories'],
                'total_protein': breakfast['protein'] + lunch['protein'] + dinner['protein']
            })
        
        return pd.DataFrame(daily_combinations)