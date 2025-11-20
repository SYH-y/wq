from typing import Dict, List, Optional, Union
import pandas as pd
import numpy as np
def get_food_nutrition_analysis(self, food_name: str) -> Dict[str, Union[float, Dict[str, float]]]:
    """
    获取食物的详细营养分析
    
    Args:
        food_name: 食物名称
        
    Returns:
        详细的营养分析结果
    """
    if self.processed_data is None:
        raise ValueError("数据尚未处理")
        
    food_data = self.processed_data[self.processed_data['食物名称(中文)'] == food_name]
    if len(food_data) == 0:
        raise ValueError(f"未找到食物: {food_name}")
        
    food_row = food_data.iloc[0]
    
    # 基础营养成分
    nutrition_dict = {col: food_row[col] for col in self.nutrition_columns}
    
    # 营养评分
    scores = {
        '营养均衡分数': food_row['营养均衡分数'],
        '营养密度': food_row['营养密度'],
        '健康指数': food_row['健康指数']
    }
    
    # 营养素占DRI比例
    dri_cols = [col for col in food_data.columns if col.endswith('_DRI比例')]
    dri_values = {col.replace('_DRI比例', ''): food_row[col] for col in dri_cols}
    
    # 生成营养建议
    advice = []
    
    # 1. 热量建议
    energy_per_100g = food_row['能量(千卡)']
    if energy_per_100g > 300:
        advice.append("热量较高，建议适量食用")
    elif energy_per_100g < 50:
        advice.append("低热量食物，适合控制体重的人群")
        
    # 2. 蛋白质建议
    protein_ratio = food_row['蛋白质比例']
    if protein_ratio > 0.3:
        advice.append("优质蛋白质来源，适合增肌人群")
    elif protein_ratio < 0.1:
        advice.append("蛋白质含量较低，建议搭配其他蛋白质来源")
        
    # 3. 微量营养素建议
    if food_row['维生素C(mg)_DRI比例'] > 50:
        advice.append("维生素C含量丰富")
    if food_row['钙(mg)_DRI比例'] > 30:
        advice.append("钙含量较高，有助于骨骼健康")
    if food_row['铁(mg)_DRI比例'] > 30:
        advice.append("铁含量丰富，适合贫血人群")
        
    # 4. 膳食纤维建议
    if food_row['膳食纤维(克)'] > 3:
        advice.append("膳食纤维含量丰富，有助于肠道健康")
        
    return {
        '基础营养成分': nutrition_dict,
        '营养评分': scores,
        'DRI达成率': dri_values,
        '营养素比例': {
            '蛋白质': food_row['蛋白质比例'],
            '脂肪': food_row['脂肪比例'],
            '碳水': food_row['碳水比例']
        },
        '营养建议': advice
    }

def analyze_meal_nutrition(self, food_names: List[str], portion_sizes: Optional[List[float]] = None) -> Dict[str, Union[float, Dict[str, float]]]:
    """
    分析一餐的营养成分
    
    Args:
        food_names: 食物名称列表
        portion_sizes: 食用份量列表（克），如果不提供则默认每样100克
        
    Returns:
        餐食的营养分析结果
    """
    if portion_sizes is None:
        portion_sizes = [100.0] * len(food_names)
    
    if len(food_names) != len(portion_sizes):
        raise ValueError("食物数量与份量数量不匹配")
        
    total_nutrition = {col: 0.0 for col in self.nutrition_columns}
    total_score = 0.0
    
    for food_name, portion in zip(food_names, portion_sizes):
        food_data = self.processed_data[self.processed_data['食物名称(中文)'] == food_name]
        if len(food_data) == 0:
            raise ValueError(f"未找到食物: {food_name}")
            
        # 计算实际营养摄入
        for col in self.nutrition_columns:
            total_nutrition[col] += food_data[col].iloc[0] * (portion / 100)
        
        # 累加营养均衡分数（考虑份量比例）
        total_score += food_data['营养均衡分数'].iloc[0] * (portion / sum(portion_sizes))
    
    # 计算营养素占比
    total_energy = (total_nutrition['蛋白质(克)'] * 4 + 
                   total_nutrition['脂肪(克)'] * 9 + 
                   total_nutrition['碳水化合物(克)'] * 4)
    
    return {
        '总营养成分': total_nutrition,
        '营养素比例': {
            '蛋白质': (total_nutrition['蛋白质(克)'] * 4 / total_energy) if total_energy > 0 else 0,
            '脂肪': (total_nutrition['脂肪(克)'] * 9 / total_energy) if total_energy > 0 else 0,
            '碳水': (total_nutrition['碳水化合物(克)'] * 4 / total_energy) if total_energy > 0 else 0
        },
        '营养均衡评分': round(total_score, 1),
        '总热量': round(total_energy, 1),
        '推荐建议': self._generate_nutrition_advice(total_nutrition)
    }

def _generate_nutrition_advice(self, nutrition: Dict[str, float]) -> List[str]:
    """
    生成营养建议
    
    Args:
        nutrition: 营养成分字典
        
    Returns:
        营养建议列表
    """
    advice = []
    
    # 热量建议
    if nutrition['能量(千卡)'] < 500:
        advice.append("热量偏低，建议适当增加食物摄入量")
    elif nutrition['能量(千卡)'] > 800:
        advice.append("热量偏高，建议控制份量或选择低热量食物")
        
    # 蛋白质建议
    protein_energy_ratio = (nutrition['蛋白质(克)'] * 4) / nutrition['能量(千卡)'] if nutrition['能量(千卡)'] > 0 else 0
    if protein_energy_ratio < 0.1:
        advice.append("蛋白质比例偏低，建议添加优质蛋白质来源")
    elif protein_energy_ratio > 0.35:
        advice.append("蛋白质比例偏高，建议适当减少")
        
    # 膳食纤维建议
    if nutrition['膳食纤维(克)'] < 7:
        advice.append("膳食纤维偏少，建议增加蔬菜、水果或全谷物的摄入")
        
    # 微量营养素建议
    if nutrition['维生素C(mg)'] < 20:
        advice.append("维生素C偏低，建议搭配新鲜蔬果")
    if nutrition['钙(mg)'] < 200:
        advice.append("钙含量偏低，建议搭配奶制品或钙含量丰富的食物")
    if nutrition['铁(mg)'] < 3:
        advice.append("铁含量偏低，建议适当搭配富含铁的食物")
        
    # 钠含量建议
    if nutrition['钠(mg)'] > 600:
        advice.append("钠含量偏高，建议少放盐或选择清淡的烹饪方式")
        
    return advice