from data_processor import FoodDataProcessor
import json

class DietRecommender:
    def __init__(self, food_data_path):
        """初始化推荐系统"""
        self.food_processor = FoodDataProcessor(food_data_path)
        
    def generate_daily_menu(self, user_preferences):
        """生成每日菜单"""
        menu = {
            '早餐': [],
            '午餐': [],
            '晚餐': []
        }
        
        # 为每餐生成推荐
        for meal_type in menu.keys():
            menu[meal_type] = self.food_processor.get_meal_foods(
                user_preferences=user_preferences,
                meal_type=meal_type
            )
        
        return menu

    def calculate_daily_nutrition(self, menu):
        """计算每日营养摄入"""
        total_nutrition = {
            '总热量': 0,
            '总蛋白质': 0,
            '总脂肪': 0,
            '总碳水': 0,
            '总膳食纤维': 0
        }
        
        for meal_type, foods in menu.items():
            for food in foods:
                nutrition = food['nutrition']
                total_nutrition['总热量'] += nutrition['热量']
                total_nutrition['总蛋白质'] += nutrition['蛋白质']
                total_nutrition['总脂肪'] += nutrition['脂肪']
                total_nutrition['总碳水'] += nutrition['碳水']
                total_nutrition['总膳食纤维'] += nutrition['膳食纤维']
        
        return total_nutrition

    def generate_health_suggestions(self, user_preferences, total_nutrition):
        """生成健康建议"""
        suggestions = []
        
        # 基于用户目标生成建议
        if user_preferences.get('goal') == '减重':
            if total_nutrition['总热量'] > 1800:
                suggestions.append("建议适当减少总热量摄入，控制在1800千卡以内")
            if total_nutrition['总蛋白质'] < 60:
                suggestions.append("建议增加瘦肉、鸡胸肉、鱼类等优质蛋白的摄入，有助于保持肌肉量")
            suggestions.extend([
                "建议选择全谷物，增加饱腹感",
                "建议多食用低热量高纤维的蔬菜",
                "建议控制碳水化合物的摄入，尤其是精制糖"
            ])
                
        elif user_preferences.get('goal') == '增肌':
            if total_nutrition['总蛋白质'] < 100:
                suggestions.append("建议增加优质蛋白的摄入，如鸡胸肉、鸡蛋、牛奶等，帮助肌肉生长")
            if total_nutrition['总热量'] < 2500:
                suggestions.append("建议适当增加热量摄入，保证增肌所需能量")
            suggestions.extend([
                "建议在运动后30分钟内补充蛋白质",
                "建议摄入适量碳水化合物，为运动提供能量",
                "建议保证充足的优质脂肪摄入"
            ])
        
        # 基于特殊需求生成建议
        if user_preferences.get('digestion') == '敏感':
            suggestions.extend([
                "建议细嚼慢咽，每餐不要吃得太饱",
                "建议少食多餐，避免刺激性食物",
                "建议食物充分煮熟，避免生冷",
                "建议避免油腻、辛辣食物",
                "建议餐后适当活动，帮助消化"
            ])
        
        # 一般性建议
        suggestions.append(f"每日建议饮水量：{int(total_nutrition['总热量'] / 100 * 30)}ml")
        suggestions.extend([
            "建议保持规律作息，避免熬夜",
            "建议每周进行3-4次中等强度运动，每次30-60分钟"
        ])
        
        return suggestions

    def format_menu_output(self, menu, total_nutrition, suggestions):
        """格式化输出结果"""
        output = "【一日推荐食谱】\n"
        
        # 添加每餐食物和建议
        meal_tips = {
            '早餐': "提示：建议在早上7:00-8:00食用，注意细嚼慢咽",
            '午餐': "提示：建议在12:00-13:00食用，可以搭配少量水果",
            '晚餐': "提示：建议在18:00-19:00食用，避免过晚进食"
        }
        
        for meal_type, foods in menu.items():
            output += f"\n{meal_type}："
            if not foods:
                output += "暂无推荐"
                continue
                
            food_items = []
            for food in foods:
                name = food['food_name']
                calories = food['nutrition']['热量']
                protein = food['nutrition']['蛋白质']
                food_items.append(f"{name}（{int(calories)}千卡，蛋白质{int(protein)}克）")
            
            output += " + ".join(food_items)
            output += f"\n{meal_tips[meal_type]}"
        
        # 添加营养总结
        output += "\n\n【营养摄入总结】"
        output += f"\n总热量: {int(total_nutrition['总热量'])}千卡"
        output += f"\n蛋白质: {int(total_nutrition['总蛋白质'])}克"
        output += f"\n碳水化合物: {int(total_nutrition['总碳水'])}克"
        output += f"\n膳食纤维: {int(total_nutrition['总膳食纤维'])}克"
        
        # 添加健康建议
        output += "\n\n【健康建议】"
        for i, suggestion in enumerate(suggestions, 1):
            output += f"\n{i}. {suggestion}"
        
        return output