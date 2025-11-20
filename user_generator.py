import numpy as np
import pandas as pd
from datetime import datetime, timedelta

class UserDataGenerator:
    def __init__(self, n_users=1000):
        """初始化用户数据生成器"""
        self.n_users = n_users
        self.age_range = (18, 70)
        self.height_range = {
            'male': (160, 190),
            'female': (150, 175)
        }
        self.weight_range = {
            'male': (50, 100),
            'female': (45, 80)
        }
        
    def generate_users(self):
        """生成用户数据"""
        users = []
        
        for i in range(self.n_users):
            # 基础信息
            gender = np.random.choice(['male', 'female'])
            age = np.random.randint(self.age_range[0], self.age_range[1])
            height = np.random.uniform(
                self.height_range[gender][0],
                self.height_range[gender][1]
            )
            weight = np.random.uniform(
                self.weight_range[gender][0],
                self.weight_range[gender][1]
            )
            
            # 计算BMI
            bmi = weight / ((height/100) ** 2)
            
            # 生成健康目标
            if bmi > 24:
                health_goal = np.random.choice(['减重', '保持'], p=[0.8, 0.2])
            elif bmi < 18.5:
                health_goal = np.random.choice(['增重', '保持'], p=[0.8, 0.2])
            else:
                health_goal = np.random.choice(['增肌', '保持', '减重'], p=[0.4, 0.4, 0.2])
            
            # 饮食偏好
            diet_preferences = self._generate_diet_preferences()
            
            # 预算水平
            budget = np.random.choice(['经济', '中等', '高端'], p=[0.3, 0.5, 0.2])
            
            # 身体状况和特殊需求
            health_conditions = self._generate_health_conditions()
            
            # 活动水平
            activity_level = self._generate_activity_level()
            
            # 用餐时间偏好
            meal_times = self._generate_meal_times()
            
            user = {
                'user_id': i + 1,
                'gender': gender,
                'age': age,
                'height': round(height, 1),
                'weight': round(weight, 1),
                'bmi': round(bmi, 1),
                'health_goal': health_goal,
                'diet_preferences': diet_preferences,
                'budget': budget,
                'health_conditions': health_conditions,
                'activity_level': activity_level,
                'meal_times': meal_times,
                'daily_calorie_target': self._calculate_calorie_target(
                    gender, weight, height, age, activity_level, health_goal
                ),
                'protein_target': self._calculate_protein_target(weight, health_goal),
                'creation_date': datetime.now().strftime('%Y-%m-%d'),
                'last_update': datetime.now().strftime('%Y-%m-%d')
            }
            
            users.append(user)
        
        return pd.DataFrame(users)
    
    def _generate_diet_preferences(self):
        """生成饮食偏好"""
        preferences = []
        possible_preferences = [
            '无特殊偏好', '低碳水', '高蛋白', '素食', 
            '低脂', '地中海式', '生酮', '无麸质',
            '低盐', '低糖', '无乳糖'
        ]
        
        # 70%的用户有1-2个饮食偏好，30%没有特殊偏好
        if np.random.random() > 0.3:
            n_preferences = np.random.randint(1, 3)
            preferences = list(np.random.choice(
                possible_preferences[1:],  # 排除'无特殊偏好'
                size=n_preferences,
                replace=False
            ))
        else:
            preferences = ['无特殊偏好']
            
        return preferences
    
    def _generate_health_conditions(self):
        """生成健康状况"""
        conditions = []
        possible_conditions = [
            '无', '胃部敏感', '糖尿病', '高血压', 
            '高血脂', '痛风', '贫血', '乳糖不耐受'
        ]
        
        # 70%的用户没有特殊健康问题
        if np.random.random() > 0.7:
            n_conditions = np.random.randint(1, 3)
            conditions = list(np.random.choice(
                possible_conditions[1:],  # 排除'无'
                size=n_conditions,
                replace=False
            ))
        else:
            conditions = ['无']
            
        return conditions
    
    def _generate_activity_level(self):
        """生成活动水平"""
        activity_levels = {
            '久坐': 0.3,  # 几乎不运动
            '轻度活动': 0.35,  # 每周1-2次运动
            '中度活动': 0.2,  # 每周3-4次运动
            '高度活动': 0.1,  # 每周5-6次运动
            '专业运动': 0.05  # 每天高强度运动
        }
        
        return np.random.choice(
            list(activity_levels.keys()),
            p=list(activity_levels.values())
        )
    
    def _generate_meal_times(self):
        """生成用餐时间偏好"""
        # 基础时间范围
        breakfast_range = (6, 9)  # 6:00-9:00
        lunch_range = (11, 14)    # 11:00-14:00
        dinner_range = (17, 20)   # 17:00-20:00
        
        # 随机生成时间
        breakfast_time = f"{np.random.randint(*breakfast_range):02d}:00"
        lunch_time = f"{np.random.randint(*lunch_range):02d}:00"
        dinner_time = f"{np.random.randint(*dinner_range):02d}:00"
        
        return {
            'breakfast': breakfast_time,
            'lunch': lunch_time,
            'dinner': dinner_time
        }
    
    def _calculate_calorie_target(self, gender, weight, height, age, activity_level, health_goal):
        """计算每日目标卡路里"""
        # 基础代谢率（BMR）- Modified Harris-Benedict Equation
        if gender == 'male':
            bmr = 88.362 + (13.397 * weight) + (4.799 * height) - (5.677 * age)
        else:
            bmr = 447.593 + (9.247 * weight) + (3.098 * height) - (4.330 * age)
        
        # 活动系数
        activity_multiplier = {
            '久坐': 1.2,
            '轻度活动': 1.375,
            '中度活动': 1.55,
            '高度活动': 1.725,
            '专业运动': 1.9
        }
        
        # 总热量消耗
        tdee = bmr * activity_multiplier[activity_level]
        
        # 根据健康目标调整热量
        if health_goal == '减重':
            target_calories = tdee * 0.8  # 20%的热量缺口
        elif health_goal == '增肌' or health_goal == '增重':
            target_calories = tdee * 1.1  # 10%的热量盈余
        else:  # 保持
            target_calories = tdee
            
        return round(target_calories)
    
    def _calculate_protein_target(self, weight, health_goal):
        """计算蛋白质目标摄入量"""
        if health_goal == '增肌':
            # 增肌期间增加蛋白质摄入
            protein_per_kg = 2.0
        elif health_goal == '减重':
            # 减重期间保持较高蛋白质摄入以保持肌肉
            protein_per_kg = 1.8
        else:
            # 维持期
            protein_per_kg = 1.2
            
        return round(weight * protein_per_kg)