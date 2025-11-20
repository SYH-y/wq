from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import json
from typing import Dict, List, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建数据库引擎
engine = create_engine('sqlite:///diet_system.db', echo=True)
Base = declarative_base()
Session = sessionmaker(bind=engine)

class User(Base):
    """用户表"""
    __tablename__ = 'users'

    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    age = Column(Integer)
    gender = Column(String(10))
    height = Column(Float)  # 单位：cm
    weight = Column(Float)  # 单位：kg
    activity_level = Column(String(20))
    health_goal = Column(String(20))
    health_conditions = Column(JSON)  # 存储为JSON格式的健康状况列表
    dietary_restrictions = Column(JSON)  # 存储为JSON格式的饮食限制
    preferences = Column(JSON)  # 存储为JSON格式的偏好设置
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # 关系
    health_records = relationship("HealthRecord", back_populates="user")
    meal_records = relationship("MealRecord", back_populates="user")

class Food(Base):
    """食物表"""
    __tablename__ = 'foods'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    category = Column(String(50))
    energy = Column(Float)  # 能量(千卡)
    protein = Column(Float)  # 蛋白质(克)
    fat = Column(Float)     # 脂肪(克)
    carbs = Column(Float)   # 碳水化合物(克)
    fiber = Column(Float)   # 膳食纤维(克)
    vitamins = Column(JSON) # 维生素含量
    minerals = Column(JSON) # 矿物质含量
    health_score = Column(Float)  # 健康评分
    properties = Column(JSON)  # 其他属性（如：热量密度、营养密度等）

class Recipe(Base):
    """食谱表"""
    __tablename__ = 'recipes'

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    ingredients = Column(JSON)  # 存储为JSON格式的配料列表
    nutrition = Column(JSON)    # 存储为JSON格式的营养信息
    cooking_method = Column(String(50))
    preparation_time = Column(Integer)  # 单位：分钟
    difficulty = Column(String(20))
    tags = Column(JSON)  # 存储为JSON格式的标签列表
    score = Column(Float)  # 综合评分

class MealRecord(Base):
    """用户餐饮记录表"""
    __tablename__ = 'meal_records'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'))
    meal_type = Column(String(20))  # 早餐/午餐/晚餐/加餐
    foods = Column(JSON)  # 存储为JSON格式的食物列表
    portions = Column(JSON)  # 存储为JSON格式的份量信息
    nutrition = Column(JSON)  # 存储为JSON格式的营养摄入
    timestamp = Column(DateTime, default=datetime.utcnow)
    score = Column(Float)  # 该餐评分

    # 关系
    user = relationship("User", back_populates="meal_records")

class HealthRecord(Base):
    """用户健康记录表"""
    __tablename__ = 'health_records'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'))
    weight = Column(Float)
    bmi = Column(Float)
    blood_pressure = Column(String(20))
    blood_sugar = Column(Float)
    timestamp = Column(DateTime, default=datetime.utcnow)
    notes = Column(String(500))

    # 关系
    user = relationship("User", back_populates="health_records")

class MenuPlan(Base):
    """菜单计划表"""
    __tablename__ = 'menu_plans'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'))
    plan_type = Column(String(20))  # 日计划/周计划
    start_date = Column(DateTime)
    end_date = Column(DateTime)
    meals = Column(JSON)  # 存储为JSON格式的餐饮安排
    nutrition_goals = Column(JSON)  # 存储为JSON格式的营养目标
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    score = Column(Float)  # 计划评分

class NutritionHistory(Base):
    """营养摄入历史表"""
    __tablename__ = 'nutrition_history'

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey('users.id'))
    date = Column(DateTime)
    total_energy = Column(Float)
    total_protein = Column(Float)
    total_fat = Column(Float)
    total_carbs = Column(Float)
    total_fiber = Column(Float)
    vitamins = Column(JSON)
    minerals = Column(JSON)
    nutrition_score = Column(Float)

class DatabaseManager:
    """数据库管理器"""
    def __init__(self):
        """初始化数据库管理器"""
        self.Session = Session
        
    def create_tables(self):
        """创建所有数据表"""
        Base.metadata.create_all(engine)
        logger.info("所有数据表创建完成")

    def get_session(self):
        """获取数据库会话"""
        return self.Session()

    def add_user(self, user_data: Dict) -> User:
        """添加新用户"""
        with self.get_session() as session:
            user = User(**user_data)
            session.add(user)
            session.commit()
            return user

    def get_user(self, user_id: int) -> Optional[User]:
        """获取用户信息"""
        with self.get_session() as session:
            return session.query(User).filter(User.id == user_id).first()

    def update_user(self, user_id: int, user_data: Dict) -> bool:
        """更新用户信息"""
        with self.get_session() as session:
            user = session.query(User).filter(User.id == user_id).first()
            if user:
                for key, value in user_data.items():
                    setattr(user, key, value)
                session.commit()
                return True
            return False

    def add_meal_record(self, meal_data: Dict) -> MealRecord:
        """添加餐饮记录"""
        with self.get_session() as session:
            meal_record = MealRecord(**meal_data)
            session.add(meal_record)
            session.commit()
            return meal_record

    def get_user_meal_history(self, user_id: int, start_date: datetime,
                            end_date: datetime) -> List[MealRecord]:
        """获取用户的餐饮历史"""
        with self.get_session() as session:
            return session.query(MealRecord).filter(
                MealRecord.user_id == user_id,
                MealRecord.timestamp.between(start_date, end_date)
            ).all()

    def add_health_record(self, health_data: Dict) -> HealthRecord:
        """添加健康记录"""
        with self.get_session() as session:
            health_record = HealthRecord(**health_data)
            session.add(health_record)
            session.commit()
            return health_record

    def get_user_health_history(self, user_id: int, start_date: datetime,
                              end_date: datetime) -> List[HealthRecord]:
        """获取用户的健康记录历史"""
        with self.get_session() as session:
            return session.query(HealthRecord).filter(
                HealthRecord.user_id == user_id,
                HealthRecord.timestamp.between(start_date, end_date)
            ).all()

    def add_menu_plan(self, plan_data: Dict) -> MenuPlan:
        """添加菜单计划"""
        with self.get_session() as session:
            menu_plan = MenuPlan(**plan_data)
            session.add(menu_plan)
            session.commit()
            return menu_plan

    def get_user_menu_plans(self, user_id: int) -> List[MenuPlan]:
        """获取用户的菜单计划"""
        with self.get_session() as session:
            return session.query(MenuPlan).filter(
                MenuPlan.user_id == user_id
            ).all()

    def add_food(self, food_data: Dict) -> Food:
        """添加食物"""
        with self.get_session() as session:
            food = Food(**food_data)
            session.add(food)
            session.commit()
            return food

    def get_food(self, food_id: int) -> Optional[Food]:
        """获取食物信息"""
        with self.get_session() as session:
            return session.query(Food).filter(Food.id == food_id).first()

    def get_foods_by_category(self, category: str) -> List[Food]:
        """获取特定分类的食物"""
        with self.get_session() as session:
            return session.query(Food).filter(Food.category == category).all()

    def add_recipe(self, recipe_data: Dict) -> Recipe:
        """添加食谱"""
        with self.get_session() as session:
            recipe = Recipe(**recipe_data)
            session.add(recipe)
            session.commit()
            return recipe

    def get_recipes(self, tags: Optional[List[str]] = None) -> List[Recipe]:
        """获取食谱"""
        with self.get_session() as session:
            query = session.query(Recipe)
            if tags:
                for tag in tags:
                    query = query.filter(Recipe.tags.contains(tag))
            return query.all()

    def add_nutrition_history(self, nutrition_data: Dict) -> NutritionHistory:
        """添加营养摄入历史"""
        with self.get_session() as session:
            nutrition_history = NutritionHistory(**nutrition_data)
            session.add(nutrition_history)
            session.commit()
            return nutrition_history

    def get_user_nutrition_history(self, user_id: int, start_date: datetime,
                                 end_date: datetime) -> List[NutritionHistory]:
        """获取用户的营养摄入历史"""
        with self.get_session() as session:
            return session.query(NutritionHistory).filter(
                NutritionHistory.user_id == user_id,
                NutritionHistory.date.between(start_date, end_date)
            ).all()

# 创建数据库管理器实例
db_manager = DatabaseManager()