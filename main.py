from recommender import DietRecommender

def main():
    # 初始化推荐系统
    food_data_path = 'foundation_foods_chinese.csv'
    recommender = DietRecommender(food_data_path)
    
    # 模拟用户偏好（实际应用中可以通过用户输入或接口获取）
    user_preferences = {
        'goal': '减重',  # 可选: '减重', '增肌'
        'digestion': '敏感',  # 可选: '正常', '敏感'
        'budget': '中等',  # 可选: '经济', '中等', '高端'
        'dietary_restrictions': ['无'],  # 可选: ['无乳糖', '素食', '无麸质', '无']
        'activity_level': '中等'  # 可选: '低', '中等', '高'
    }
    
    # 生成菜单
    menu = recommender.generate_daily_menu(user_preferences)
    
    # 计算营养摄入
    total_nutrition = recommender.calculate_daily_nutrition(menu)
    
    # 生成健康建议
    suggestions = recommender.generate_health_suggestions(user_preferences, total_nutrition)
    
    # 格式化输出
    output = recommender.format_menu_output(menu, total_nutrition, suggestions)
    
    print(output)

if __name__ == "__main__":
    main()