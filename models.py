from flask_login import UserMixin
from web.extensions import db
from datetime import datetime

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), index=True, unique=True)
    email = db.Column(db.String(120), index=True, unique=True)
    password_hash = db.Column(db.String(256))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # 管理员标识
    is_admin = db.Column(db.Boolean, default=False)
    role = db.Column(db.String(20), default='user')
    
    # 基本信息
    age = db.Column(db.Integer)
    height = db.Column(db.Float)
    weight = db.Column(db.Float)
    gender = db.Column(db.String(10))
    
    # 健康信息
    activity_level = db.Column(db.String(20))
    health_goal = db.Column(db.String(20))
    health_type = db.Column(db.String(20))
    illness_type = db.Column(db.String(50))
    
    # 女性健康信息
    menstrual_cycle_length = db.Column(db.Integer)
    menstrual_duration = db.Column(db.Integer)
    menstrual_start_date = db.Column(db.String(20))
    menstrual_flow_level = db.Column(db.String(20))
    
    # 孕期/产后/哺乳期信息
    pregnancy_week = db.Column(db.Integer)
    postpartum_week = db.Column(db.Integer)
    breastfeeding_week = db.Column(db.Integer)
    delivery_type = db.Column(db.String(20))
    breastfeeding_type = db.Column(db.String(20))
    
    # 生活方式
    cooking_skill = db.Column(db.String(20))
    daily_available_time = db.Column(db.Integer)
    weekly_budget = db.Column(db.Float)
    taste_preference = db.Column(db.String(20))
    
    # 文本字段
    preferred_cuisine = db.Column(db.Text)
    forbidden_foods = db.Column(db.Text)
    menstrual_symptoms = db.Column(db.Text)
    pregnancy_symptoms = db.Column(db.String(50))
    pregnancy_nutrition_concerns = db.Column(db.Text)
    postpartum_concerns = db.Column(db.Text)
    breastfeeding_concerns = db.Column(db.Text)
    
    # 用户头像
    avatar_url = db.Column(db.String(500))

    def set_password(self, password):
        from werkzeug.security import generate_password_hash
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        from werkzeug.security import check_password_hash
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'

class CheckinRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, index=True, nullable=False)
    date = db.Column(db.Date, index=True, nullable=False)
    habit_id = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    __table_args__ = (db.UniqueConstraint('user_id', 'date', 'habit_id', name='uq_user_date_habit'),)
