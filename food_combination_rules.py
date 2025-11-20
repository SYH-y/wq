from typing import Dict, List, Optional, Union, Set
import pandas as pd
import numpy as np
from enum import Enum
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FoodCompatibility(Enum):
    """食物相配等级"""
    EXCELLENT = 3  # 相生
    GOOD = 2      # 可以搭配
    NEUTRAL = 1   # 一般搭配
    BAD = 0       # 相克
    
class FoodCombinationRules:
    """食物组合规则管理器"""
    
    def __init__(self):
        """初始化食物组合规则"""
        # 食物相克规则
        self.incompatible_pairs = {
            '牛奶': {
                '咸鱼': '影响蛋白质吸收',
                '生鱼': '可能引起腹痛',
                '甲鱼': '降低营养价值',
                '南瓜': '影响钙质吸收',
                '萝卜': '影响钙质吸收',
                '鲤鱼': '可能引起腹痛'
            },
            '蜂蜜': {
                '葱': '破坏营养成分',
                '蒜': '降低功效',
                '韭菜': '可能引起胃部不适',
                '芥末': '刺激胃部',
                '生姜': '性质相冲',
                '胡椒': '刺激胃部'
            },
            '豆浆': {
                '咸菜': '影响蛋白质吸收',
                '咸鱼': '影响蛋白质吸收',
                '鸡蛋': '影响蛋白质吸收'
            },
        }
        
        # 添加食物功效属性
        self.food_properties = {
            '温补': {
                'foods': ['羊肉', '韭菜', '生姜', '桂圆', '红枣'],
                'description': '温补食物有助于提高阳气，适合体寒者'
            },
            '凉补': {
                'foods': ['莲子', '百合', '荸荠', '芦笋', '菊花'],
                'description': '凉补食物有助于清热降火，适合体热者'
            },
            '润燥': {
                'foods': ['梨', '银耳', '蜂蜜', '百合', '芝麻'],
                'description': '润燥食物有助于保持肺部湿润，适合干燥天气'
            },
            '健脾': {
                'foods': ['山药', '扁豆', '薏米', '红豆', '南瓜'],
                'description': '健脾食物有助于促进消化吸收'
            },
            '补血': {
                'foods': ['红枣', '桂圆', '菠菜', '猪肝', '黑木耳'],
                'description': '补血食物有助于改善贫血症状'
            },
            '清热': {
                'foods': ['绿豆', '荸荠', '菊花', '苦瓜', '芦根'],
                'description': '清热食物有助于降火消炎'
            }
        }
        
        # 添加体质饮食建议
        self.constitution_diet = {
            '阳虚体质': {
                '推荐': ['温补', '健脾'],
                '避免': ['凉补', '清热'],
                '说明': '注重温补，避免生冷食物'
            },
            '阴虚体质': {
                '推荐': ['凉补', '润燥'],
                '避免': ['温补', '辛辣'],
                '说明': '注重滋阴润燥，避免辛辣刺激'
            },
            '气虚体质': {
                '推荐': ['健脾', '补气'],
                '避免': ['生冷', '油腻'],
                '说明': '注重补气健脾，避免过于耗气'
            },
            '血虚体质': {
                '推荐': ['补血', '健脾'],
                '避免': ['寒凉', '油腻'],
                '说明': '注重补血养血，避免耗血'
            },
            '痰湿体质': {
                '推荐': ['健脾', '清热'],
                '避免': ['油腻', '甜腻'],
                '说明': '注重化痰祛湿，避免过于滋腻'
            }
        }
        
        # 食物相生规则
        self.compatible_pairs = {
            '豆腐': {'韭菜', '虾', '海鲜', '肉类'},
            '红枣': {'花生', '莲子', '枸杞'},
            '牛肉': {'萝卜', '土豆', '芹菜'},
            '羊肉': {'生姜', '葱', '蒜'},
            '猪肉': {'白萝卜', '芥菜', '竹笋'},
        }
        
        # 营养互补规则
        self.nutritional_complement = {
            # 维生素与矿物质互补
            '维生素C': {
                '铁质': '促进铁的吸收',
                '硒': '增强抗氧化效果',
                '锌': '增强免疫功能'
            },
            '维生素D': {
                '钙质': '促进钙的吸收',
                '磷': '协助钙质吸收',
                '镁': '改善骨骼健康'
            },
            '维生素E': {
                '硒': '增强抗氧化效果',
                '维生素C': '协同抗氧化'
            },
            
            # 蛋白质互补
            '谷物蛋白': {
                '豆类蛋白': '互补必需氨基酸',
                '奶制品': '提高蛋白质利用率'
            },
            '豆类蛋白': {
                '谷物蛋白': '互补必需氨基酸',
                '坚果': '提供完整蛋白质'
            },
            
            # 膳食纤维与其他营养素
            '膳食纤维': {
                '益生菌': '促进肠道健康',
                '水分': '促进纤维发挥作用',
                '维生素B族': '协助纤维发酵'
            },
            
            # 脂溶性维生素吸收
            '健康脂肪': {
                '维生素A': '促进吸收',
                '维生素D': '促进吸收',
                '维生素E': '促进吸收',
                '维生素K': '促进吸收'
            },
            
            # 矿物质互补
            '钙': {
                '镁': '平衡矿物质比例',
                '维生素K': '协助钙质利用',
                '硼': '促进钙质吸收'
            },
            '铁': {
                '铜': '协助造血功能',
                '维生素B12': '促进造血功能',
                '叶酸': '协助铁质利用'
            },
            
            # 抗氧化协同
            '类黄酮': {
                '维生素C': '增强抗氧化效果',
                '维生素E': '协同抗氧化',
                '硒': '提高抗氧化能力'
            }
        }
        
        # 特殊人群限制
        self.population_restrictions = {
            '高血压': {'咸鱼', '腌制品', '酱菜', '火腿'},
            '糖尿病': {'糖果', '蜂蜜', '果脯', '含糖饮料'},
            '痛风': {'动物内脏', '沙丁鱼', '虾', '啤酒'},
            '贫血': {'浓茶', '咖啡'},
            '孕妇': {'生食', '发芽土豆', '未煮熟的豆类'},
        }
        
    def check_compatibility(self, food1: str, food2: str) -> FoodCompatibility:
        """
        检查两种食物的相配程度
        
        Args:
            food1: 第一种食物
            food2: 第二种食物
            
        Returns:
            食物相配等级
        """
        # 检查相克
        for base_food, incompatible_set in self.incompatible_pairs.items():
            if (food1 == base_food and food2 in incompatible_set) or \
               (food2 == base_food and food1 in incompatible_set):
                return FoodCompatibility.BAD
                
        # 检查相生
        for base_food, compatible_set in self.compatible_pairs.items():
            if (food1 == base_food and food2 in compatible_set) or \
               (food2 == base_food and food1 in compatible_set):
                return FoodCompatibility.EXCELLENT
                
        # 检查营养互补
        for nutrient1, complement_set in self.nutritional_complement.items():
            if (food1 in nutrient1 and food2 in complement_set) or \
               (food2 in nutrient1 and food1 in complement_set):
                return FoodCompatibility.GOOD
                
        return FoodCompatibility.NEUTRAL
        
    def get_restrictions(self, health_conditions: List[str]) -> Set[str]:
        """
        获取特定健康状况的食物限制
        
        Args:
            health_conditions: 健康状况列表
            
        Returns:
            需要限制的食物集合
        """
        restricted_foods = set()
        for condition in health_conditions:
            if condition in self.population_restrictions:
                restricted_foods.update(self.population_restrictions[condition])
        return restricted_foods
        
    def suggest_combinations(self, base_food: str, available_foods: List[str],
                           health_conditions: Optional[List[str]] = None) -> Dict[str, List[str]]:
        """
        为基础食材推荐搭配
        
        Args:
            base_food: 基础食材
            available_foods: 可选食材列表
            health_conditions: 健康状况列表（可选）
            
        Returns:
            按相配程度分类的推荐搭配
        """
        # 获取限制食物
        restricted_foods = set()
        if health_conditions:
            restricted_foods = self.get_restrictions(health_conditions)
            
        recommendations = {
            'excellent': [],
            'good': [],
            'neutral': [],
        }
        
        for food in available_foods:
            # 跳过限制食物
            if food in restricted_foods:
                continue
                
            compatibility = self.check_compatibility(base_food, food)
            if compatibility == FoodCompatibility.EXCELLENT:
                recommendations['excellent'].append(food)
            elif compatibility == FoodCompatibility.GOOD:
                recommendations['good'].append(food)
            elif compatibility == FoodCompatibility.NEUTRAL:
                recommendations['neutral'].append(food)
                
        return recommendations
        
    def validate_meal_combination(self, foods: List[str],
                                health_conditions: Optional[List[str]] = None) -> Dict[str, List[str]]:
        """
        验证一顿饭的食材组合是否合理
        
        Args:
            foods: 食材列表
            health_conditions: 健康状况列表（可选）
            
        Returns:
            验证结果，包含警告和建议
        """
        warnings = []
        suggestions = []
        
        # 检查健康限制
        if health_conditions:
            restricted_foods = self.get_restrictions(health_conditions)
            for food in foods:
                if food in restricted_foods:
                    warnings.append(f"'{food}'不适合{', '.join(health_conditions)}人群食用")
                    
        # 检查食物相克
        for i, food1 in enumerate(foods):
            for food2 in foods[i+1:]:
                compatibility = self.check_compatibility(food1, food2)
                if compatibility == FoodCompatibility.BAD:
                    warnings.append(f"'{food1}'和'{food2}'相克，建议分开食用")
                elif compatibility == FoodCompatibility.EXCELLENT:
                    suggestions.append(f"'{food1}'和'{food2}'相生，是很好的搭配")
                    
        # 检查营养均衡
        food_categories = self._categorize_foods(foods)
        if not food_categories.get('protein'):
            suggestions.append("建议添加蛋白质类食物")
        if not food_categories.get('vegetable'):
            suggestions.append("建议添加蔬菜类食物")
        if not food_categories.get('grain'):
            suggestions.append("建议添加谷物类主食")
            
        return {
            'warnings': warnings,
            'suggestions': suggestions
        }
        
    def evaluate_food_for_constitution(self, food: str, constitution: str) -> float:
        """
        根据体质评估食物的适合程度
        
        Args:
            food: 食物名称
            constitution: 体质类型
            
        Returns:
            适合度评分（0-1）
        """
        if constitution not in self.constitution_diet:
            return 0.5  # 未知体质返回中性评分
            
        diet_advice = self.constitution_diet[constitution]
        score = 0.5  # 默认中性评分
        
        # 检查食物的功效属性
        for property_type, property_info in self.food_properties.items():
            if food in property_info['foods']:
                # 如果食物的功效在推荐列表中
                if property_type in diet_advice['推荐']:
                    score += 0.25
                # 如果食物的功效在避免列表中
                elif property_type in diet_advice['避免']:
                    score -= 0.25
                    
        # 确保评分在0-1之间
        return max(0, min(1, score))
        
    def get_food_properties(self, food: str) -> Dict[str, List[str]]:
        """
        获取食物的功效属性
        
        Args:
            food: 食物名称
            
        Returns:
            食物的功效列表
        """
        properties = []
        descriptions = []
        
        for property_type, property_info in self.food_properties.items():
            if food in property_info['foods']:
                properties.append(property_type)
                descriptions.append(property_info['description'])
                
        return {
            'properties': properties,
            'descriptions': descriptions
        }
        
    def _categorize_foods(self, foods: List[str]) -> Dict[str, List[str]]:
        """
        对食物进行分类
        
        Args:
            foods: 食物列表
            
        Returns:
            分类结果
        """
        # 定义详细的食物分类系统
        food_categories = {
            'protein': {
                '肉类': {'猪肉', '牛肉', '羊肉', '鸡肉', '鸭肉'},
                '海鲜': {'鱼', '虾', '蟹', '贝类', '鱿鱼', '海参'},
                '蛋类': {'鸡蛋', '鸭蛋', '皮蛋', '咸蛋'},
                '豆制品': {'豆腐', '豆干', '豆浆', '腐竹', '豆豉'}
            },
            'vegetable': {
                '叶菜类': {'白菜', '生菜', '菠菜', '油菜', '韭菜', '空心菜'},
                '根茎类': {'萝卜', '土豆', '山药', '莲藕', '胡萝卜'},
                '瓜类': {'黄瓜', '冬瓜', '丝瓜', '苦瓜', '南瓜'},
                '菌菇类': {'香菇', '木耳', '金针菇', '平菇', '杏鲍菇'},
                '调味蔬菜': {'葱', '姜', '蒜', '辣椒', '花椒'}
            },
            'grain': {
                '米类': {'大米', '糙米', '糯米', '小米', '黑米'},
                '面食': {'面条', '馒头', '花卷', '包子', '饺子'},
                '杂粮': {'玉米', '燕麦', '薏米', '荞麦', '红豆', '绿豆'}
            },
            'fruit': {
                '浆果类': {'草莓', '蓝莓', '葡萄', '树莓'},
                '柑橘类': {'橙子', '柚子', '橘子', '柠檬'},
                '核果类': {'桃子', '李子', '杏', '樱桃'},
                '仁果类': {'苹果', '梨', '山楂'},
                '瓜果类': {'西瓜', '哈密瓜', '香瓜'}
            },
            'dairy': {
                '乳制品': {'牛奶', '酸奶', '奶酪', '黄油', '奶油'}
            },
            'nuts': {
                '坚果': {'花生', '杏仁', '核桃', '开心果', '腰果'},
                '种子': {'瓜子', '芝麻', '葵花籽', '南瓜籽'}
            },
            'condiments': {
                '调味品': {'酱油', '醋', '料酒', '蚝油', '豆瓣酱'},
                '香辛料': {'八角', '桂皮', '香叶', '胡椒', '孜然'}
            }
        }
        
        # 分类结果
        categories = {main_cat: [] for main_cat in food_categories.keys()}
        categories['other'] = []  # 未分类食物
        
        # 对食物进行分类
        for food in foods:
            categorized = False
            for main_cat, sub_cats in food_categories.items():
                for sub_cat, food_set in sub_cats.items():
                    if food in food_set:
                        categories[main_cat].append(food)
                        categorized = True
                        break
                if categorized:
                    break
            if not categorized:
                categories['other'].append(food)
                
        return categories