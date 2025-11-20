from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'login'
csrf = CSRFProtect()

def init_app(app):
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
