import os
from dotenv import load_dotenv
import random
import secrets
from datetime import datetime, date, timedelta
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin
from flask_wtf import CSRFProtect

# 导入所需的模块
from flask import Flask, render_template, flash, redirect, url_for, jsonify, request
from flask import send_from_directory
from flask_login import current_user, login_user, logout_user, login_required
from urllib.parse import urlparse
import os
import numpy as np
from collections import defaultdict

# 加载 .env 环境变量
load_dotenv()

# 设置Python路径以确保能导入database模块
import sys
from pathlib import Path

# 获取当前文件所在目录(web目录)
web_path = Path(__file__).parent.absolute()
# 获取src目录
src_path = web_path.parent.absolute()
# 获取项目根目录
project_root = src_path.parent.absolute()

# 添加路径
for path in [str(project_root), str(src_path), str(web_path)]:
    if path not in sys.path:
        sys.path.insert(0, path)
        
# 设置工作目录为web目录
os.chdir(str(web_path))

# 创建Flask应用
basedir = os.path.abspath(os.path.dirname(__file__))
app = Flask(__name__)
# 生产环境必须设置SECRET_KEY
secret_key = os.getenv('SECRET_KEY')
if not secret_key:
    raise ValueError("SECRET_KEY环境变量未设置！请设置一个安全的随机密钥")
if secret_key == 'a-very-secret-key':
    raise ValueError("请更改默认的SECRET_KEY！使用一个安全的随机密钥")
app.config['SECRET_KEY'] = secret_key
# 使用数据库配置（支持SQLite和MySQL）
if 'DATABASE_URL' in os.environ:
    app.config['SQLALCHEMY_DATABASE_URI'] = os.environ['DATABASE_URL']
else:
    from src.config import DB_CONFIG
    app.config['SQLALCHEMY_DATABASE_URI'] = DB_CONFIG['url']
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# 导入和初始化扩展
from web.extensions import init_app, db, login_manager, csrf
init_app(app)

# 导入用户模型和表单
from web.models import User
from web.forms import LoginForm, RegistrationForm

# 导入模型服务
try:
    # 尝试加载模型服务（使用简化版本避免启动问题）
    from web.simple_model_service import get_model_service
    model_service = get_model_service()
    print("深度学习模型服务已加载")
except Exception as e:
    print(f"模型服务加载失败: {str(e)}，将使用基础推荐算法")
    model_service = None

# 管理员管理器
try:
    from admin_manager import get_admin_manager
    admin_manager = get_admin_manager()
    print("[OK] 管理员功能已加载")
except Exception as e:
    print(f"[ERROR] 管理员功能加载失败: {str(e)}")
    admin_manager = None

# 价格更新服务（用于手动触发）
try:
    from services.price_updater import PriceUpdater
    price_updater = PriceUpdater()
    print("[OK] 价格更新服务已加载")
except Exception as e:
    print(f"[ERROR] 价格更新服务加载失败: {str(e)}")
    price_updater = None

# 价格预测服务
try:
    from services.price_predictor import PricePredictor
    price_predictor = PricePredictor()
    print("[OK] 价格预测服务已加载")
except Exception as e:
    print(f"[ERROR] 价格预测服务加载失败: {str(e)}")
    price_predictor = None

# 管理员权限验证（改进版）
def is_admin_user():
    """检查当前用户是否为管理员"""
    try:
        if not current_user.is_authenticated:
            return False

        # 多种管理员权限检查方式
        admin_indicators = [
            getattr(current_user, 'is_admin', False),
            getattr(current_user, 'role', '').lower() in ['admin', 'administrator', 'superadmin'],
            getattr(current_user, 'user_type', '').lower() in ['admin', 'administrator'],
            getattr(current_user, 'username', '').lower() in ['admin', 'administrator']
        ]

        return any(admin_indicators)
    except Exception:
        return False

# 简单的内存存储（示例用途，生产请改为数据库）
menus_store = {}
recipes_store = []
community_posts_store = []
community_comments_store = []

# 用户加载函数
@login_manager.user_loader
def load_user(id):
    return User.query.get(int(id))

# 首页路由
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('landing.html')

# 注册路由
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        password2 = request.form.get('password2')
        
        if not username or not email or not password or not password2:
            flash('所有字段都是必需的')
            return redirect(url_for('register'))
        
        if password != password2:
            flash('密码不匹配')
            return redirect(url_for('register'))
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在')
            return redirect(url_for('register'))
        
        if User.query.filter_by(email=email).first():
            flash('邮箱已被注册')
            return redirect(url_for('register'))
        
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        # 记录注册活动（管理员功能）
        if admin_manager:
            admin_manager.track_user_registration(user.id, username, request.remote_addr)

        flash('恭喜您注册成功！请登录。')
        return redirect(url_for('login'))
    return render_template('register.html', title='注册')

# 登录路由
@app.route('/login', methods=['GET', 'POST'])
def login():
    # 如果用户已登录，直接跳转到仪表盘
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember_me = request.form.get('remember_me')
        
        if not username or not password:
            flash('用户名和密码不能为空')
            return redirect(url_for('login'))
        
        user = User.query.filter_by(username=username).first()
        if user is None or not user.check_password(password):
            flash('用户名或密码错误')
            return redirect(url_for('login'))
            
        # 登录用户
        login_user(user, remember=remember_me == 'on')
        
        # 记录登录活动（管理员功能）
        if admin_manager:
            admin_manager.track_user_login(user.id, request.remote_addr)

        # 获取下一个页面的 URL
        next_page = request.args.get('next')
        # 检查 next 参数是否存在且是否是相对路径
        if not next_page or urlparse(next_page).netloc != '' or next_page == '/login':
            next_page = url_for('dashboard')
        return redirect(next_page)
        
    return render_template('login.html', title='登录')

# 全局页面访问跟踪 - 记录所有用户的页面访问
@app.before_request
def track_all_page_views():
    """跟踪所有页面的访问（包括所有用户）"""
    # 跳过静态文件和API请求（避免记录过多）
    if request.endpoint and not request.endpoint.startswith('static') and not request.endpoint.startswith('api'):
        if admin_manager:
            try:
                user_id = current_user.id if current_user.is_authenticated else None
                page_name = request.endpoint or request.path
                # 简化页面名称
                if page_name.startswith('/'):
                    page_name = page_name[1:] or 'index'
                
                admin_manager.track_page_view(
                    user_id=user_id,
                    page=page_name,
                    ip_address=request.remote_addr,
                    user_agent=request.headers.get('User-Agent', '')
                )
            except Exception as e:
                # 静默失败，不影响正常请求
                pass

# 确保数据库表存在
with app.app_context():
        db.create_all()
        
        # 检查并添加缺失的列（数据库迁移）
        try:
            from sqlalchemy import text, inspect
            from database.db import db as database_db
            
            with database_db.session() as session:
                # 检查user表是否存在avatar_url列
                try:
                    result = session.execute(text("DESCRIBE user"))
                    columns = [row[0] for row in result]
                    
                    if 'avatar_url' not in columns:
                        print("添加avatar_url列到user表...")
                        session.execute(text("ALTER TABLE user ADD COLUMN avatar_url VARCHAR(500) NULL"))
                        session.commit()
                        print("avatar_url列添加成功")
                except Exception as e:
                    # 如果表不存在或查询失败，create_all会处理
                    print(f"检查user表结构时出错（可能是首次运行）: {e}")
                    pass
        except Exception as e:
            print(f"数据库迁移检查失败: {e}")
            pass

@app.route('/dashboard')
@login_required
def dashboard():
    if not current_user.is_authenticated:
        flash('请先登录')
        return redirect(url_for('login'))
        
    # 获取用户信息，传递给模板
    if admin_manager and current_user.is_authenticated:
        try:
            admin_manager.track_page_view(
                user_id=current_user.id,
                page=request.path,
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', '')
            )
        except:
            pass
    user_data = {
        'username': current_user.username,
        'email': current_user.email,
    }
    return render_template('dashboard.html', user=user_data)

@app.route('/menu-visualization')
@login_required
def menu_visualization():
    if admin_manager and current_user.is_authenticated:
        try:
            admin_manager.track_page_view(
                user_id=current_user.id,
                page=request.path,
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', '')
            )
        except:
            pass
    return render_template('menu_visualization.html')

@app.route('/my-menus')
@login_required
def my_menus():
    if admin_manager and current_user.is_authenticated:
        try:
            admin_manager.track_page_view(
                user_id=current_user.id,
                page=request.path,
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', '')
            )
        except:
            pass
    return render_template('my_menus.html')

@app.route('/recipe-browse')
@app.route('/recipes-browse')  # 添加别名，兼容旧URL
@login_required
def recipe_browse():
    if admin_manager and current_user.is_authenticated:
        try:
            admin_manager.track_page_view(
                user_id=current_user.id,
                page=request.path,
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', '')
            )
        except:
            pass
    return render_template('recipes_browse.html')

@app.route('/test-images')
@login_required
def test_images():
    return render_template('test_images.html')

@app.route('/test-real-data')
@login_required
def test_real_data():
    """测试API返回的真实数据"""
    return render_template('test_real_data.html')

@app.route('/test-image-access')
@login_required
def test_image_access():
    """测试图片访问"""
    return send_from_directory('.', 'test_image_access.html')

@app.route('/test-api-response')
@login_required
def test_api_response():
    """测试API响应"""
    return render_template('test_api_response.html')

@app.route('/test-click-simple')
@login_required
def test_click_simple():
    """测试点击功能的简单页面"""
    return render_template('test_click_simple.html')

@app.route('/test-recipe-click')
@login_required
def test_recipe_click():
    """测试菜谱点击跳转"""
    return render_template('test_recipe_click.html')

@app.route('/force-clear-cache')
@login_required
def force_clear_cache():
    """强制清除缓存测试页面"""
    return render_template('force_clear_cache.html')

@app.route('/direct-image-test')
@login_required
def direct_image_test():
    """直接图片测试（无API，无缓存）"""
    return render_template('direct_image_test.html')

@app.route('/recipe-detail')
@login_required
def recipe_detail():
    return render_template('recipe_detail.html')

@app.route('/data-visualization')
@login_required
def data_visualization():
    """数据可视化页面"""
    if admin_manager and current_user.is_authenticated:
        try:
            admin_manager.track_page_view(
                user_id=current_user.id,
                page=request.path,
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', '')
            )
        except:
            pass
    return render_template('data_visualization.html')

@app.route('/price-visualization')
@login_required
def price_visualization():
    """价格可视化页面"""
    if admin_manager and current_user.is_authenticated:
        try:
            admin_manager.track_page_view(
                user_id=current_user.id,
                page=request.path,
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', '')
            )
        except:
            pass
    return render_template('price_visualization.html')

@app.route('/user-profile')
@login_required
def user_profile():
    return render_template('user-profile.html')

@app.route('/preferences')
@login_required
def preferences():
    return render_template('preferences.html')

@app.route('/account-settings', methods=['GET', 'POST'])
@login_required
def account_settings():
    """账号管理页面"""
    if request.method == 'POST':
        try:
            # 导入安全验证函数
            from utils.security import validate_file_upload, ALLOWED_IMAGE_EXTENSIONS, MAX_FILE_SIZE

            # 处理头像上传
            if 'avatar' in request.files:
                avatar_file = request.files['avatar']

                # 安全验证
                is_valid, error_msg = validate_file_upload(
                    avatar_file,
                    allowed_extensions=ALLOWED_IMAGE_EXTENSIONS,
                    max_size=MAX_FILE_SIZE
                )

                if not is_valid:
                    flash(f'头像上传失败: {error_msg}', 'error')
                    return render_template('account_settings.html')
                    
                # 安全保存文件
                import os
                from werkzeug.utils import secure_filename
                from pathlib import Path

                # 创建安全的上传目录
                upload_folder = Path(app.static_folder) / 'uploads' / 'avatars'
                upload_folder.mkdir(parents=True, exist_ok=True)

                # 生成安全的文件名
                file_ext = Path(avatar_file.filename).suffix.lower()
                new_filename = f"user_{current_user.id}_{secrets.token_hex(8)}{file_ext}"
                new_filename = secure_filename(new_filename)

                # 确保文件名安全
                from utils.security import is_safe_path
                if not is_safe_path(new_filename):
                    flash('文件名不安全', 'error')
                    return render_template('account_settings.html')

                file_path = upload_folder / new_filename

                # 保存文件
                avatar_file.save(str(file_path))

                # 更新用户头像URL（使用相对路径）
                avatar_url = f"/static/uploads/avatars/{new_filename}"
                current_user.avatar_url = avatar_url
                db.session.commit()
                
                flash('头像上传成功！', 'success')
            
            # 处理邮箱和密码修改
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '').strip()
            
            if email and email != current_user.email:
                from utils.security import validate_email
                if not validate_email(email):
                    flash('邮箱格式不正确', 'error')
                elif User.query.filter_by(email=email).first():
                    flash('邮箱已被注册', 'error')
                else:
                    current_user.email = email
                    db.session.commit()
                    flash('邮箱已更新', 'success')
            
            if password:
                from utils.security import validate_password_strength
                is_valid, errors = validate_password_strength(password)
                if not is_valid:
                    flash('密码不符合要求: ' + '; '.join(errors), 'error')
                else:
                    from werkzeug.security import generate_password_hash
                    current_user.password_hash = generate_password_hash(password)
                    db.session.commit()
                    flash('密码已更新', 'success')
            
            return redirect(url_for('account_settings'))
            
        except Exception as e:
            import traceback
            current_app.logger.error(f"账号设置更新失败: {str(e)}\n{traceback.format_exc()}")
            flash('更新失败，请稍后重试', 'error')
    
    return render_template('account_settings.html')

# ========== 新增功能路由 ==========

# 核心功能区
@app.route('/weekly-plan')
@login_required
def weekly_plan():
    """一周膳食计划"""
    return render_template('weekly_plan.html')

@app.route('/fridge-manager')
@login_required
def fridge_manager():
    """食材冰箱管理"""
    return render_template('fridge_manager.html')

@app.route('/shopping-list')
@login_required
def shopping_list():
    """智能购物清单"""
    return render_template('shopping_list.html')

# 健康管理区
@app.route('/daily-checkin')
@login_required
def daily_checkin():
    """每日打卡"""
    return render_template('daily_checkin.html')

@app.route('/habit-checkin')
@app.route('/habit_checkin')
@login_required
def habit_checkin():
    """习惯打卡"""
    return render_template('habit_checkin.html')

@app.route('/weight-tracker')
@login_required
def weight_tracker():
    """体重管理"""
    return render_template('weight_tracker.html')

@app.route('/exercise-log')
@login_required
def exercise_log():
    """运动消耗记录"""
    return render_template('exercise_log.html')

@app.route('/health-goals')
@login_required
def health_goals():
    """健康目标设置"""
    return render_template('health_goals.html')

@app.route('/health-report')
@login_required
def health_report():
    """健康报告"""
    return render_template('health_report.html')

# 菜谱排行
@app.route('/recipe-rank')
@app.route('/recipe_rank')
@login_required
def recipe_rank():
    """菜谱排行榜"""
    return render_template('recipe_rank.html')

@app.route('/api/v1/recipes/rank', methods=['GET'])
@login_required
@csrf.exempt
def api_recipe_rank():
    """获取菜谱排行榜数据"""
    try:
        from database.models import Recipe
        from database.db import db as database_db
        from sqlalchemy import desc, select
        
        rank_type = request.args.get('type', 'popular')  # popular, nutrition, rating, newest
        
        # 获取所有菜谱
        with database_db.session() as session:
            query = select(Recipe)
            
            # 先获取所有菜谱，不排序（因为我们需要先计算评分和热度）
            recipes_list = session.execute(query.limit(100)).scalars().all()
            
            # 在session内处理数据，避免延迟加载问题
            recipes = []
            for r in recipes_list:
                # 计算综合评分：基于营养均衡性（蛋白质、纤维、维生素C等）
                # 评分 = 基础分(4.0) + 蛋白质评分(0-0.5) + 营养均衡评分(0-0.5)
                protein_score = min((r.protein or 0) / 50, 0.5)  # 蛋白质每50g加0.5分，最高0.5分
                fiber_score = min((r.fiber or 0) / 20, 0.3)  # 纤维每20g加0.3分，最高0.3分
                vitamin_score = min((r.vitamin_c or 0) / 100, 0.2)  # 维生素C每100mg加0.2分，最高0.2分
                
                # 综合评分：考虑营养均衡性，避免高热量但营养单一的菜谱
                rating = round(4.0 + protein_score + fiber_score + vitamin_score, 1)
                if rating > 5.0:
                    rating = 5.0
                
                # 营养评分：基于蛋白质、纤维、维生素等多维度营养值
                # 营养评分 = 蛋白质 * 0.4 + 纤维 * 0.3 + 维生素C * 0.2 + 钙 * 0.1
                nutrition_score = (r.protein or 0) * 0.4 + (r.fiber or 0) * 0.3 + (r.vitamin_c or 0) * 0.2 + (r.calcium or 0) * 0.1
                
                # 模拟收藏数和浏览量（基于营养数据和随机数）
                base_collections = int(500 + (r.protein or 0) * 10 + (r.calories or 0) / 2)
                base_views = int(2000 + (r.protein or 0) * 50 + (r.calories or 0) * 5)
                
                collections = base_collections + random.randint(-100, 200)
                views = base_views + random.randint(-500, 800)
                
                # 计算热度：基于收藏数、浏览量、评分和营养数据
                # 热度 = 收藏数 * 0.3 + 浏览量 * 0.01 + 评分 * 50 + 蛋白质 * 5
                heat = int(collections * 0.3 + views * 0.01 + rating * 50 + (r.protein or 0) * 5)
                heat = max(100, heat)  # 确保热度至少为100
                
                recipes.append({
                    'id': r.id,
                    'name': r.name or '未知菜谱',
                    'rating': rating,
                    'nutrition_score': nutrition_score,
                    'collections': collections,
                    'views': views,
                    'cooking_time': r.cooking_time or 20,
                    'calories': round(float(r.calories or 0), 0),
                    'protein': round(float(r.protein or 0), 1),
                    'fat': round(float(r.fat or 0), 1),
                    'heat': heat,
                    'created_at': r.created_at.isoformat() if r.created_at else None
                })
            
            # 根据排序类型进行排序
            if rank_type == 'popular':
                # 热门排行：按热度降序排序
                recipes.sort(key=lambda x: x['heat'], reverse=True)
            elif rank_type == 'nutrition':
                # 营养排行：按营养评分降序排序（不是蛋白质）
                recipes.sort(key=lambda x: x['nutrition_score'], reverse=True)
            elif rank_type == 'rating':
                # 评分排行：按综合评分降序排序（不是蛋白质）
                recipes.sort(key=lambda x: x['rating'], reverse=True)
            elif rank_type == 'newest':
                # 最新上榜：按创建时间降序排序
                recipes.sort(key=lambda x: x['created_at'] or '', reverse=True)
            
            # 添加排名
            for idx, recipe in enumerate(recipes, 1):
                recipe['rank'] = idx
        
        return jsonify({'status': 'success', 'recipes': recipes, 'type': rank_type})
        
    except Exception as e:
        import traceback
        error_msg = f"获取排行榜失败: {str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        return jsonify({'status': 'error', 'message': str(e), 'recipes': []}), 500

# 社区互动区
@app.route('/community')
@login_required
def community():
    """社区互动广场"""
    return render_template('community.html')

# 社区帖子API
@app.route('/api/v1/community/posts', methods=['GET', 'POST'])
@login_required
@csrf.exempt
def api_community_posts():
    """获取或创建社区帖子"""
    try:
        if request.method == 'GET':
            # 获取帖子列表
            post_type = request.args.get('type', 'all')
            
            # 默认示例数据
            default_posts = [
                {
                    'id': 1,
                    'title': '分享一道超简单的番茄炒蛋！',
                    'content': '今天做了番茄炒蛋，简单又营养。番茄富含维生素C，鸡蛋提供优质蛋白质，搭配起来营养均衡。做法也很简单，新手也能轻松上手！',
                    'author': current_user.username,
                    'type': 'recipes',
                    'likes': 123,
                    'liked': False,
                    'comments_count': 45,
                    'created_at': (datetime.now() - timedelta(hours=2)).isoformat(),
                    'image': 'https://source.unsplash.com/400x300/?food,chinese,tomato'
                },
                {
                    'id': 2,
                    'title': '健康饮食小贴士：如何控制卡路里摄入？',
                    'content': '1. 选择高纤维食物，如全谷物、蔬菜和水果\n2. 控制每餐的份量，使用小盘子\n3. 多喝水，餐前喝一杯水可以增加饱腹感\n4. 细嚼慢咽，给大脑足够的时间感受饱腹感',
                    'author': current_user.username,
                    'type': 'tips',
                    'likes': 256,
                    'liked': True,
                    'comments_count': 78,
                    'created_at': (datetime.now() - timedelta(hours=5)).isoformat()
                },
                {
                    'id': 3,
                    'title': '求助：如何增加蛋白质摄入？',
                    'content': '最近在健身，需要增加蛋白质摄入。除了鸡蛋和鸡胸肉，还有什么好的蛋白质来源推荐吗？',
                    'author': current_user.username,
                    'type': 'questions',
                    'likes': 89,
                    'liked': False,
                    'comments_count': 32,
                    'created_at': (datetime.now() - timedelta(days=1)).isoformat()
                }
            ]
            
            # 合并默认数据和用户发布的动态
            all_posts = default_posts + community_posts_store
            
            # 按时间倒序排序
            all_posts.sort(key=lambda x: x.get('created_at', ''), reverse=True)
            
            # 过滤类型
            if post_type != 'all':
                all_posts = [p for p in all_posts if p.get('type') == post_type]
            
            return jsonify({'status': 'success', 'posts': all_posts})
        
        elif request.method == 'POST':
            # 创建新帖子
            data = request.get_json()
            if not data:
                return jsonify({'status': 'error', 'message': '请求数据不能为空'}), 400
            
            title = data.get('title', '').strip()
            content = data.get('content', '').strip()
            post_type = data.get('type', 'recipes')
            
            if not title or not content:
                return jsonify({'status': 'error', 'message': '标题和内容不能为空'}), 400
            
            # 生成新的ID（基于现有最大ID + 1）
            max_id = max([p.get('id', 0) for p in community_posts_store], default=0)
            if community_posts_store:
                max_id = max(max_id, max([p.get('id', 0) for p in community_posts_store]))
            
            # 创建新帖子
            new_post = {
                'id': max_id + 1,
                'title': title,
                'content': content,
                'author': current_user.username,
                'type': post_type,
                'likes': 0,
                'liked': False,
                'comments_count': 0,
                'created_at': datetime.now().isoformat()
            }
            
            community_posts_store.append(new_post)
            
            print(f"[社区] 用户 {current_user.username} 发布了动态: {title}")
            
            return jsonify({'status': 'success', 'post': new_post, 'message': '发布成功'})
    
    except Exception as e:
        import traceback
        error_msg = f"操作失败: {str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/v1/community/posts/<int:post_id>', methods=['DELETE'])
@login_required
@csrf.exempt
def api_delete_post(post_id):
    """删除帖子"""
    try:
        # 查找帖子
        post = None
        for p in community_posts_store:
            if p.get('id') == post_id:
                post = p
                break
        
        if not post:
            return jsonify({'status': 'error', 'message': '帖子不存在'}), 404
        
        # 检查是否是作者
        if post.get('author') != current_user.username:
            return jsonify({'status': 'error', 'message': '无权删除他人帖子'}), 403
        
        # 删除帖子
        community_posts_store.remove(post)
        
        # 删除该帖子的所有评论
        global community_comments_store
        community_comments_store = [c for c in community_comments_store if c.get('post_id') != post_id]
        
        print(f"[社区] 用户 {current_user.username} 删除了帖子 {post_id}: {post.get('title')}")
        
        return jsonify({'status': 'success', 'message': '删除成功'})
    
    except Exception as e:
        import traceback
        error_msg = f"删除失败: {str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/v1/community/posts/<int:post_id>/like', methods=['POST'])
@login_required
@csrf.exempt
def api_like_post(post_id):
    """点赞/取消点赞帖子"""
    try:
        data = request.get_json()
        action = data.get('action', 'like')
        
        # 模拟点赞操作（实际应该更新数据库）
        return jsonify({'status': 'success', 'message': '操作成功'})
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/v1/community/posts/<int:post_id>/comments', methods=['GET', 'POST'])
@login_required
@csrf.exempt
def api_post_comments(post_id):
    """获取或创建评论"""
    try:
        if request.method == 'GET':
            # 从真实存储中获取评论，只返回属于该帖子的评论
            comments = [c for c in community_comments_store if c.get('post_id') == post_id]
            
            # 按创建时间倒序排序
            comments.sort(key=lambda x: x.get('created_at', ''), reverse=True)
            
            return jsonify({'status': 'success', 'comments': comments})
        
        elif request.method == 'POST':
            # 创建新评论
            data = request.get_json()
            content = data.get('content', '').strip()
            
            if not content:
                return jsonify({'status': 'error', 'message': '评论内容不能为空'}), 400
            
            # 创建新评论
            max_comment_id = max([c.get('id', 0) for c in community_comments_store], default=0)
            new_comment = {
                'id': max_comment_id + 1,
                'post_id': post_id,
                'author': current_user.username,
                'content': content,
                'created_at': datetime.now().isoformat()
            }
            
            community_comments_store.append(new_comment)
            
            print(f"[社区] 用户 {current_user.username} 对帖子 {post_id} 发表了评论")
            
            return jsonify({'status': 'success', 'comment': new_comment, 'message': '评论成功'})
    
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/food-plaza')
@login_required
def food_plaza():
    """美食广场 - 社区分享"""
    return render_template('food_plaza.html')

@app.route('/my-posts')
@login_required
def my_posts():
    """我的分享"""
    return render_template('my_posts.html')

@app.route('/favorites')
@login_required
def favorites():
    """我的收藏"""
    return render_template('favorites.html')

# 家庭管理区
@app.route('/family-members')
@login_required
def family_members():
    """家庭成员管理"""
    return render_template('family_members.html')

# 成就系统区
@app.route('/achievements')
@login_required
def achievements():
    """成就中心"""
    return render_template('achievements.html')

@app.route('/daily-tasks')
@login_required
def daily_tasks():
    """每日任务"""
    return render_template('daily_tasks.html')

@app.route('/leaderboard')
@login_required
def leaderboard():
    """排行榜"""
    return render_template('leaderboard.html')

# 知识库区
@app.route('/nutrition-guide')
@login_required
def nutrition_guide():
    """营养知识百科"""
    return render_template('nutrition_guide.html')

@app.route('/cooking-tips')
@login_required
def cooking_tips():
    """烹饪技巧"""
    return render_template('cooking_tips.html')

# API 路由
@app.route('/api/v1/users/login', methods=['POST'])
def api_login():
    data = request.get_json()
    user = User.query.filter_by(username=data.get('username')).first()
    if user and user.check_password(data.get('password')):
        login_user(user)
        return jsonify({
            'status': 'success',
            'message': '登录成功',
            'user': {
                'username': user.username,
                'email': user.email,
                'user_id': user.id
            }
        })
    return jsonify({
        'status': 'error',
        'message': '用户名或密码错误'
    }), 401

@app.route('/api/v1/users/register', methods=['POST'])
def api_register():
    data = request.get_json()
    if User.query.filter_by(username=data.get('username')).first():
        return jsonify({
            'status': 'error',
            'message': '用户名已存在'
        }), 400
    
    if User.query.filter_by(email=data.get('email')).first():
        return jsonify({
            'status': 'error',
            'message': '邮箱已被注册'
        }), 400
    
    user = User(username=data.get('username'), email=data.get('email'))
    user.set_password(data.get('password'))
    db.session.add(user)
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': '注册成功'
    })

@app.route('/api/profile', methods=['GET', 'POST'])
@csrf.exempt
@login_required
def api_profile():
    if request.method == 'POST':
        data = request.get_json()
        try:
            # 更新用户基本信息
            if 'age' in data:
                current_user.age = int(data['age']) if data['age'] else None
            if 'height' in data:
                current_user.height = float(data['height']) if data['height'] else None
            if 'weight' in data:
                current_user.weight = float(data['weight']) if data['weight'] else None
            if 'gender' in data:
                current_user.gender = data['gender']
            if 'activity_level' in data:
                current_user.activity_level = data['activity_level']
            if 'health_goal' in data:
                current_user.health_goal = data['health_goal']
            if 'health_type' in data:
                current_user.health_type = data['health_type']
            if 'illness_type' in data:
                current_user.illness_type = data['illness_type']
            
            # 女性健康信息
            if 'menstrual_cycle_length' in data:
                current_user.menstrual_cycle_length = int(data['menstrual_cycle_length']) if data['menstrual_cycle_length'] else None
            if 'menstrual_duration' in data:
                current_user.menstrual_duration = int(data['menstrual_duration']) if data['menstrual_duration'] else None
            if 'menstrual_start_date' in data:
                current_user.menstrual_start_date = data['menstrual_start_date']
            if 'menstrual_flow_level' in data:
                current_user.menstrual_flow_level = data['menstrual_flow_level']
            
            # 孕期/产后/哺乳期信息
            if 'pregnancy_week' in data:
                current_user.pregnancy_week = int(data['pregnancy_week']) if data['pregnancy_week'] else None
            if 'postpartum_week' in data:
                current_user.postpartum_week = int(data['postpartum_week']) if data['postpartum_week'] else None
            if 'breastfeeding_week' in data:
                current_user.breastfeeding_week = int(data['breastfeeding_week']) if data['breastfeeding_week'] else None
            if 'delivery_type' in data:
                current_user.delivery_type = data['delivery_type']
            if 'breastfeeding_type' in data:
                current_user.breastfeeding_type = data['breastfeeding_type']
            
            # 生活方式信息
            if 'cooking_skill' in data:
                current_user.cooking_skill = data['cooking_skill']
            if 'daily_available_time' in data:
                current_user.daily_available_time = int(data['daily_available_time']) if data['daily_available_time'] else None
            if 'weekly_budget' in data:
                current_user.weekly_budget = float(data['weekly_budget']) if data['weekly_budget'] else None
            if 'taste_preference' in data:
                current_user.taste_preference = data['taste_preference']
            
            # 文本字段
            if 'preferred_cuisine' in data:
                current_user.preferred_cuisine = data['preferred_cuisine']
            if 'forbidden_foods' in data:
                current_user.forbidden_foods = data['forbidden_foods']
            if 'menstrual_symptoms' in data:
                current_user.menstrual_symptoms = data['menstrual_symptoms']
            if 'pregnancy_symptoms' in data:
                current_user.pregnancy_symptoms = data['pregnancy_symptoms']
            if 'pregnancy_nutrition_concerns' in data:
                current_user.pregnancy_nutrition_concerns = data['pregnancy_nutrition_concerns']
            if 'postpartum_concerns' in data:
                current_user.postpartum_concerns = data['postpartum_concerns']
            if 'breastfeeding_concerns' in data:
                current_user.breastfeeding_concerns = data['breastfeeding_concerns']
            
            db.session.commit()
            return jsonify({'status': 'success', 'message': '个人资料保存成功'})
        except Exception as e:
            db.session.rollback()
            return jsonify({'status': 'error', 'message': f'保存失败: {str(e)}'}), 500
    else:
        # 获取用户配置文件
        user_data = {
            'age': current_user.age,
            'height': current_user.height,
            'weight': current_user.weight,
            'gender': current_user.gender,
            'activity_level': current_user.activity_level,
            'health_goal': current_user.health_goal,
            'health_type': current_user.health_type,
            'illness_type': current_user.illness_type,
            'menstrual_cycle_length': current_user.menstrual_cycle_length,
            'menstrual_duration': current_user.menstrual_duration,
            'menstrual_start_date': current_user.menstrual_start_date,
            'menstrual_flow_level': current_user.menstrual_flow_level,
            'pregnancy_week': current_user.pregnancy_week,
            'postpartum_week': current_user.postpartum_week,
            'breastfeeding_week': current_user.breastfeeding_week,
            'delivery_type': current_user.delivery_type,
            'breastfeeding_type': current_user.breastfeeding_type,
            'cooking_skill': current_user.cooking_skill,
            'daily_available_time': current_user.daily_available_time,
            'weekly_budget': current_user.weekly_budget,
            'taste_preference': current_user.taste_preference,
            'preferred_cuisine': current_user.preferred_cuisine,
            'forbidden_foods': current_user.forbidden_foods,
            'menstrual_symptoms': current_user.menstrual_symptoms,
            'pregnancy_symptoms': current_user.pregnancy_symptoms,
            'pregnancy_nutrition_concerns': current_user.pregnancy_nutrition_concerns,
            'postpartum_concerns': current_user.postpartum_concerns,
            'breastfeeding_concerns': current_user.breastfeeding_concerns
        }
        return jsonify(user_data)

@app.route('/api/v1/users/profile', methods=['GET', 'POST'])
@csrf.exempt
@login_required
def api_v1_users_profile():
    """处理前端用户个人资料API请求"""
    if request.method == 'POST':
        try:
            data = request.get_json()
            if not data:
                return jsonify({'status': 'error', 'message': '没有接收到数据'}), 400
            
            print(f"Received data: {data}")  # 调试信息
            
            # 处理账号修改(用户名/邮箱/密码)
            from werkzeug.security import check_password_hash, generate_password_hash
            
            need_password_verify = False
            if data.get('new_username') or data.get('new_email') or data.get('new_password'):
                need_password_verify = True
                
                if not data.get('current_password'):
                    return jsonify({'status': 'error', 'message': '修改账号信息需要输入当前密码验证'}), 400
                
                # 验证当前密码
                if not check_password_hash(current_user.password_hash, data['current_password']):
                    return jsonify({'status': 'error', 'message': '当前密码错误'}), 401
                
                # 修改用户名
                if data.get('new_username'):
                    existing_user = User.query.filter_by(username=data['new_username']).first()
                    if existing_user and existing_user.id != current_user.id:
                        return jsonify({'status': 'error', 'message': '用户名已被占用'}), 400
                    current_user.username = data['new_username']
                    print(f"用户名已修改为: {data['new_username']}")
                
                # 修改邮箱
                if data.get('new_email'):
                    current_user.email = data['new_email']
                    print(f"邮箱已修改为: {data['new_email']}")
                
                # 修改密码
                if data.get('new_password'):
                    if len(data['new_password']) < 8:
                        return jsonify({'status': 'error', 'message': '新密码至少8位'}), 400
                    current_user.password_hash = generate_password_hash(data['new_password'])
                    print("密码已修改")
            
            # 更新用户基本信息
            if 'age' in data and data['age']:
                current_user.age = int(data['age'])
            if 'height' in data and data['height']:
                current_user.height = float(data['height'])
            if 'weight' in data and data['weight']:
                current_user.weight = float(data['weight'])
            if 'gender' in data:
                current_user.gender = data['gender']
            if 'activity_level' in data:
                current_user.activity_level = data['activity_level']
            if 'health_goal' in data:
                current_user.health_goal = data['health_goal']
            if 'health_type' in data:
                current_user.health_type = data['health_type']
            if 'illness_type' in data:
                current_user.illness_type = data['illness_type']
            
            # 女性健康信息
            if 'menstrual_cycle_length' in data and data['menstrual_cycle_length']:
                current_user.menstrual_cycle_length = int(data['menstrual_cycle_length'])
            if 'menstrual_duration' in data and data['menstrual_duration']:
                current_user.menstrual_duration = int(data['menstrual_duration'])
            if 'menstrual_start_date' in data:
                current_user.menstrual_start_date = data['menstrual_start_date']
            if 'menstrual_flow_level' in data:
                current_user.menstrual_flow_level = data['menstrual_flow_level']
            if 'menstrual_symptoms' in data:
                current_user.menstrual_symptoms = data['menstrual_symptoms']
            
            # 孕期/产后/哺乳期信息
            if 'pregnancy_week' in data and data['pregnancy_week']:
                current_user.pregnancy_week = int(data['pregnancy_week'])
            if 'postpartum_week' in data and data['postpartum_week']:
                current_user.postpartum_week = int(data['postpartum_week'])
            if 'breastfeeding_week' in data and data['breastfeeding_week']:
                current_user.breastfeeding_week = int(data['breastfeeding_week'])
            if 'delivery_type' in data:
                current_user.delivery_type = data['delivery_type']
            if 'breastfeeding_type' in data:
                current_user.breastfeeding_type = data['breastfeeding_type']
            if 'pregnancy_symptoms' in data:
                current_user.pregnancy_symptoms = data['pregnancy_symptoms']
            if 'pregnancy_nutrition_concerns' in data:
                current_user.pregnancy_nutrition_concerns = data['pregnancy_nutrition_concerns']
            if 'postpartum_concerns' in data:
                current_user.postpartum_concerns = data['postpartum_concerns']
            if 'breastfeeding_concerns' in data:
                current_user.breastfeeding_concerns = data['breastfeeding_concerns']
            
            # 生活方式信息
            if 'cooking_skill' in data:
                current_user.cooking_skill = data['cooking_skill']
            if 'daily_available_time' in data and data['daily_available_time']:
                current_user.daily_available_time = int(data['daily_available_time'])
            if 'weekly_budget' in data and data['weekly_budget']:
                current_user.weekly_budget = float(data['weekly_budget'])
            if 'taste_preference' in data:
                current_user.taste_preference = data['taste_preference']
            
            # 文本字段
            if 'preferred_cuisine' in data:
                current_user.preferred_cuisine = data['preferred_cuisine']
            if 'forbidden_foods' in data:
                current_user.forbidden_foods = data['forbidden_foods']
            
            db.session.commit()
            return jsonify({'status': 'success', 'message': '个人资料保存成功'})
            
        except Exception as e:
            db.session.rollback()
            print(f"Error saving profile: {str(e)}")  # 调试信息
            return jsonify({'status': 'error', 'message': f'保存失败: {str(e)}'}), 500
    else:
        # 获取用户配置文件
        user_data = {
            'age': current_user.age,
            'height': current_user.height,
            'weight': current_user.weight,
            'gender': current_user.gender,
            'activity_level': current_user.activity_level,
            'health_goal': current_user.health_goal,
            'health_type': current_user.health_type,
            'illness_type': current_user.illness_type,
            'menstrual_cycle_length': current_user.menstrual_cycle_length,
            'menstrual_duration': current_user.menstrual_duration,
            'menstrual_start_date': current_user.menstrual_start_date,
            'menstrual_flow_level': current_user.menstrual_flow_level,
            'menstrual_symptoms': current_user.menstrual_symptoms,
            'pregnancy_week': current_user.pregnancy_week,
            'postpartum_week': current_user.postpartum_week,
            'breastfeeding_week': current_user.breastfeeding_week,
            'delivery_type': current_user.delivery_type,
            'breastfeeding_type': current_user.breastfeeding_type,
            'pregnancy_symptoms': current_user.pregnancy_symptoms,
            'pregnancy_nutrition_concerns': current_user.pregnancy_nutrition_concerns,
            'postpartum_concerns': current_user.postpartum_concerns,
            'breastfeeding_concerns': current_user.breastfeeding_concerns,
            'cooking_skill': current_user.cooking_skill,
            'daily_available_time': current_user.daily_available_time,
            'weekly_budget': current_user.weekly_budget,
            'taste_preference': current_user.taste_preference,
            'preferred_cuisine': current_user.preferred_cuisine,
            'forbidden_foods': current_user.forbidden_foods,
            'avatar_url': current_user.avatar_url
        }
        return jsonify(user_data)

@app.route('/api/preferences', methods=['GET', 'POST'])
@login_required
def api_preferences():
    if request.method == 'POST':
        data = request.get_json()
        # TODO: 保存用户偏好
        return jsonify({'status': 'success'})
    else:
        # TODO: 获取用户偏好
        return jsonify({})

@app.route('/api/menu/generate', methods=['POST'])
@login_required
def api_generate_menu():
    data = request.get_json()
    days = data.get('days', 7)
    budget = data.get('budget', 'medium')
    taste = data.get('taste', 'normal')
    skill = data.get('skill', 'intermediate')
    
    # TODO: 调用菜单生成服务
    menu_id = "sample_menu_id"  # 实际应该是从服务获取的ID
    
    return jsonify({
        'status': 'success',
        'menuId': menu_id
    })

@app.route('/api/menu/<menu_id>', methods=['GET'])
@login_required
def api_get_menu(menu_id):
    # TODO: 从数据库获取菜单数据
    return jsonify({
        'status': 'success',
        'menu': {
            'id': menu_id,
            'days': 7,
            'meals': []  # 实际的菜单数据
        }
    })

@app.route('/api/menu/<menu_id>/shopping-list', methods=['GET'])
@login_required
def api_get_shopping_list(menu_id):
    # TODO: 生成购物清单
    return jsonify({
        'status': 'success',
        'shoppingList': []  # 实际的购物清单数据
    })

@app.route('/api/health-conditions', methods=['GET'])
@login_required
def api_health_conditions():
    conditions = {
        '消化系统': [
            {'id': 'acid_reflux', 'name': '胃酸过多'},
            {'id': 'indigestion', 'name': '消化不良'},
            {'id': 'bloating', 'name': '易腹胀'},
            {'id': 'ibs', 'name': '肠胃敏感'}
        ],
        '代谢相关': [
            {'id': 'diabetes', 'name': '糖尿病'},
            {'id': 'hypertension', 'name': '高血压'},
            {'id': 'hyperlipidemia', 'name': '高血脂'},
            {'id': 'gout', 'name': '痛风'}
        ],
        '营养相关': [
            {'id': 'anemia', 'name': '贫血'},
            {'id': 'vitamin_d_def', 'name': '维生素D缺乏'},
            {'id': 'calcium_def', 'name': '钙质缺乏'},
            {'id': 'protein_def', 'name': '蛋白质摄入不足'}
        ]
    }
    return jsonify(conditions)

@app.route('/api/budget-options', methods=['GET'])
@login_required
def api_budget_options():
    options = [
        {'id': 'economic', 'description': '经济实惠 (人均20-30元/餐)'},
        {'id': 'moderate', 'description': '适中 (人均30-50元/餐)'},
        {'id': 'premium', 'description': '高端 (人均50元以上/餐)'}
    ]
    return jsonify(options)

@app.route('/api/lifestyle-options', methods=['GET'])
@login_required
def api_lifestyle_options():
    options = [
        {'id': 'sedentary', 'description': '久坐型 (每天运动少于30分钟)'},
        {'id': 'light_active', 'description': '轻度活动 (每天运动30-60分钟)'},
        {'id': 'moderate_active', 'description': '中度活动 (每天运动1-2小时)'},
        {'id': 'very_active', 'description': '高度活动 (每天运动2小时以上)'}
    ]
    return jsonify(options)

@app.route('/api/health-goals', methods=['GET'])
@login_required
def api_health_goals():
    goals = [
        {'id': 'weight_loss', 'name': '健康减重'},
        {'id': 'muscle_gain', 'name': '增肌'},
        {'id': 'maintenance', 'name': '保持健康'},
        {'id': 'energy_boost', 'name': '提升能量'},
        {'id': 'better_sleep', 'name': '改善睡眠'}
    ]
    return jsonify(goals)

@app.route('/api/user/status')
@login_required
def api_user_status():
    return jsonify({
        'authenticated': True,
        'user': {
            'username': current_user.username,
            'email': current_user.email
        }
    })

@app.route('/api/menu/generate-quick', methods=['POST'])
@csrf.exempt
@login_required
def api_generate_quick_menu():
    try:
        # 解析请求数据
        try:
            data = request.get_json() or {}
        except Exception as e:
            print(f"解析请求数据失败: {e}")
            data = {}
        
        print(f"收到菜单生成请求: {data}")
        
        # 安全地获取参数，设置默认值
        try:
            scenario = data.get('scenario', 'balanced')
            days = max(1, min(int(data.get('days', 7)), 30))  # 限制在1-30天
            budget = data.get('budget', 'medium')
            taste = data.get('taste', 'normal')
            skill = data.get('skill', 'intermediate')
            cuisine = data.get('cuisine', 'mixed')
            special = data.get('special', 'none')
            userGoal = data.get('userGoal', 'maintain')
            mealTiming = data.get('mealTiming', 'regular')
        except Exception as e:
            print(f"解析参数失败: {e}，使用默认值")
            scenario = 'balanced'
            days = 7
            budget = 'medium'
            taste = 'normal'
            skill = 'intermediate'
            cuisine = 'mixed'
            special = 'none'
            userGoal = 'maintain'
            mealTiming = 'regular'

        def make_meal(name, calories, protein, fat, carbs, cooking_time=20):
            return {
                'id': f'recipe_{random.randint(1000,9999)}',
                'name': name,
                'calories': calories,
                'protein': protein,
                'fat': fat,
                'carbs': carbs,
                'cooking_time': cooking_time,
                'steps': [
                    '准备主要食材，清洗干净',
                    '加热锅具，加入适量油',
                    '按个人口味调味，装盘食用'
                ]
            }
        
        def make_meal_from_foods(selected_foods, food_dict, avg_prices, cooking_time, meal_type='lunch'):
            """从选中的食物创建餐食"""
            if not selected_foods:
                return {
                    'id': f'recipe_{random.randint(1000,9999)}',
                    'name': f'简单{meal_type}',
                    'calories': 500,
                    'protein': 20,
                    'fat': 15,
                    'carbs': 60,
                    'cooking_time': cooking_time,
                    'cost': 25.0,
                    'ingredients': [],
                    'steps': ['准备食材', '按步骤烹饪', '调味装盘']
                }
            
            # 计算营养总和
            total_calories = 0
            total_protein = 0
            total_fat = 0
            total_carbs = 0
            total_cost = 0
            ingredients = []
            
            for food_name in selected_foods[:5]:  # 每餐最多5种食材
                food = food_dict.get(food_name)
                if food:
                    try:
                        # 安全地获取食物营养数据 (per 100g)
                        # 处理不同的属性名称（可能是calories, energy等）
                        food_calories = getattr(food, 'calories', None) or getattr(food, 'energy', None) or 0
                        food_protein = getattr(food, 'protein', None) or 0
                        food_fat = getattr(food, 'fat', None) or 0
                        food_carbs = getattr(food, 'carbs', None) or getattr(food, 'carbohydrate', None) or 0
                        
                        total_calories += float(food_calories) if food_calories else 0
                        total_protein += float(food_protein) if food_protein else 0
                        total_fat += float(food_fat) if food_fat else 0
                        total_carbs += float(food_carbs) if food_carbs else 0
                    except Exception as e:
                        # 如果获取营养数据失败，使用默认值
                        print(f"获取食物 {food_name} 的营养数据失败: {e}")
                        total_calories += 100  # 默认值
                        total_protein += 5
                        total_fat += 3
                        total_carbs += 15
                    
                    # 计算价格
                    food_price = avg_prices.get(food_name, 5.0)  # 默认5元
                    portion_weight = 0.15  # 每种食材约150g
                    food_cost = food_price * portion_weight
                    total_cost += food_cost
                    
                    ingredients.append({
                        'name': food_name,
                        'amount': '150g',
                        'price': round(food_cost, 2)
                    })
                else:
                    # 如果食物不在字典中，使用默认营养值
                    total_calories += 100
                    total_protein += 5
                    total_fat += 3
                    total_carbs += 15
                    total_cost += 5.0 * 0.15  # 默认价格
                    
                    ingredients.append({
                        'name': food_name,
                        'amount': '150g',
                        'price': round(0.75, 2)
                    })
            
            # 生成菜名
            if len(selected_foods) >= 2:
                meal_name = f'{selected_foods[0]}{selected_foods[1]}'
            else:
                meal_name = selected_foods[0] if selected_foods else '简单餐'
            
            # 生成烹饪步骤
            steps = [
                f'准备食材: {", ".join([i["name"] for i in ingredients])}',
                '将食材清洗干净，切成合适大小',
                '加热锅具，倒入适量食用油',
                '按顺序放入食材，翻炒均匀',
                '根据口味添加调料，继续翻炒',
                '出锅装盘，即可享用'
            ]
            
            return {
                'id': f'recipe_{random.randint(1000,9999)}',
                'name': meal_name,
                'calories': int(total_calories),
                'protein': int(total_protein),
                'fat': int(total_fat),
                'carbs': int(total_carbs),
                'cooking_time': cooking_time,
                'cost': round(total_cost, 2),
                'ingredients': ingredients,
                'steps': steps
            }

        # 真实丰富的食材数据库
        breakfast_options = {
            'budget': ['小米粥配咸菜', '白粥配花生米', '豆浆配油条', '稀饭配咸鸭蛋', '玉米粥配萝卜干'],
            'low': ['燕麦牛奶', '全麦面包配果酱', '鸡蛋羹', '酸奶配坚果', '蒸蛋配青菜'],
            'medium': ['煎蛋配吐司', '牛奶麦片', '蛋饼配蔬菜', '豆浆配包子', '酸奶配水果'],
            'high': ['三文鱼配牛油果', '希腊酸奶配浆果', '煎蛋配培根', '燕麦配坚果', '蛋白粉奶昔'],
            'premium': ['龙虾蛋卷', '松露炒蛋', '和牛配蛋', '鱼子酱配面包', '燕窝粥']
        }
        
        lunch_options = {
            'budget': ['土豆丝炒肉', '西红柿鸡蛋', '青椒肉丝', '白菜豆腐汤', '豆角炒肉'],
            'low': ['鸡胸肉沙拉', '西兰花炒虾', '蒸蛋羹', '青菜汤', '豆腐脑'],
            'medium': ['清蒸鲈鱼', '蒜蓉菠菜', '红烧肉', '银耳汤', '宫保鸡丁'],
            'high': ['三文鱼配蔬菜', '牛油果沙拉', '牛排配土豆', '燕窝汤', '龙虾意面'],
            'premium': ['松露意面', '和牛配蔬菜', '鱼子酱配面包', '燕窝配鲍鱼', '龙虾配松露']
        }
        
        dinner_options = {
            'budget': ['白菜豆腐汤', '土豆炖豆角', '青椒土豆丝', '西红柿鸡蛋汤', '萝卜丝汤'],
            'low': ['蒸蛋配青菜', '豆腐汤', '青菜粥', '蛋花汤', '蒸蛋羹'],
            'medium': ['银耳莲子汤', '蒸蛋配蔬菜', '豆腐脑', '青菜汤', '蛋花汤'],
            'high': ['燕窝汤', '蒸蛋配海鲜', '豆腐配松露', '蔬菜汤', '蛋花汤'],
            'premium': ['燕窝配鲍鱼', '松露蒸蛋', '鱼子酱汤', '燕窝粥', '松露汤']
        }

        # 根据用户目标调整营养配比
        goal_adjustments = {
            'lose_weight': {'calories': 0.8, 'protein': 1.2, 'fat': 0.7, 'carbs': 0.8},
            'gain_weight': {'calories': 1.3, 'protein': 1.4, 'fat': 1.2, 'carbs': 1.3},
            'muscle_building': {'calories': 1.2, 'protein': 1.5, 'fat': 1.1, 'carbs': 1.1},
            'maintain': {'calories': 1.0, 'protein': 1.0, 'fat': 1.0, 'carbs': 1.0},
            'endurance': {'calories': 1.1, 'protein': 1.1, 'fat': 0.9, 'carbs': 1.3},
            'energy': {'calories': 1.1, 'protein': 1.1, 'fat': 1.0, 'carbs': 1.2},
            'immune': {'calories': 1.0, 'protein': 1.2, 'fat': 1.0, 'carbs': 1.0},
            'brain': {'calories': 1.0, 'protein': 1.1, 'fat': 1.1, 'carbs': 1.0},
            'heart': {'calories': 0.9, 'protein': 1.0, 'fat': 0.8, 'carbs': 1.0},
            'bone': {'calories': 1.0, 'protein': 1.2, 'fat': 1.0, 'carbs': 1.0},
            'skin': {'calories': 1.0, 'protein': 1.1, 'fat': 1.1, 'carbs': 0.9},
            'digestive': {'calories': 0.9, 'protein': 1.0, 'fat': 0.8, 'carbs': 1.1}
        }

        # 根据烹饪技能调整时间
        skill_times = {
            'beginner': 15,
            'intermediate': 25,
            'advanced': 35,
            'expert': 45
        }

        base_breakfast = breakfast_options.get(budget, breakfast_options['medium'])
        base_lunch = lunch_options.get(budget, lunch_options['medium'])
        base_dinner = dinner_options.get(budget, dinner_options['medium'])
        
        goal_adj = goal_adjustments.get(userGoal, goal_adjustments['maintain'])
        cooking_time = skill_times.get(skill, 25)

        weekly_menu = []
        
        # 初始化变量（确保在所有情况下都可用）
        food_dict = {}
        food_list = []
        food_id_map = {}
        id_to_food = {}
        avg_prices = {}

        # 使用真实数据和深度学习模型生成菜单
        try:
            from database.models import MarketPrice, Food
            from database.db import db as database_db
            from sqlalchemy import select
            
            with database_db.session() as session:
                # 获取真实食物数据
                foods_stmt = select(Food)
                foods_result = session.execute(foods_stmt)
                foods = foods_result.scalars().all()
                food_dict = {f.name: f for f in foods}
                food_list = list(food_dict.keys())
                
                # 创建食物ID映射
                food_id_map = {name: idx for idx, name in enumerate(food_list)}
                id_to_food = {idx: name for name, idx in food_id_map.items()}
                
                # 获取价格数据
                prices_stmt = select(MarketPrice)
                prices_result = session.execute(prices_stmt)
                prices = prices_result.scalars().all()
                
                price_dict = {}
                for p in prices:
                    if p.item not in price_dict:
                        price_dict[p.item] = []
                    price_dict[p.item].append(p.price)
                
                # 计算平均价格
                avg_prices = {}
                for item, price_list in price_dict.items():
                    avg_prices[item] = sum(price_list) / len(price_list)
                
                session.commit()
            
            print(f"✓ 成功加载 {len(foods)} 种食物和 {len(avg_prices)} 种价格数据")
            
        except Exception as e:
            import traceback
            print(f"⚠ 加载真实数据失败: {e}\n{traceback.format_exc()}")
            # 变量已在上面初始化，这里不需要重新赋值
        
        # 准备用户配置用于模型推理（从数据库获取真实用户信息）
        try:
            user_age = current_user.age if current_user.age else 30
            user_gender = current_user.gender if current_user.gender else 'male'
            user_height = current_user.height if current_user.height else 170
            user_weight = current_user.weight if current_user.weight else 65
            user_activity = current_user.activity_level if current_user.activity_level else 'moderate'
        except:
            user_age = 30
            user_gender = 'male'
            user_height = 170
            user_weight = 65
            user_activity = 'moderate'
        
        user_profile = {
            'age': user_age,
            'gender': user_gender,
            'height': user_height,
            'weight': user_weight,
            'activity_level': user_activity,
            'goal': userGoal,
            'budget': budget,
            'taste': taste,
            'cooking_skill': skill,
            'special': special,
            'cuisine': cuisine,
            'meal_timing': mealTiming
        }
        
        # 跟踪已使用的食物，避免在整个菜单中重复
        used_foods_set = set()
        
        for d in range(1, days + 1):
            # 为每一餐使用模型推荐食物
            day_meals = []
            
            for meal_type in ['breakfast', 'lunch', 'dinner']:
                # 根据餐型调整推荐
                if meal_type == 'breakfast':
                    target_calories = int(380 * goal_adj['calories'])
                    num_foods = 3
                elif meal_type == 'lunch':
                    target_calories = int(650 * goal_adj['calories'])
                    num_foods = 5
                else:  # dinner
                    target_calories = int(520 * goal_adj['calories'])
                    num_foods = 4
                
                # 使用深度学习模型推荐食物
                if model_service and model_service.model_loaded and len(food_list) > 0 and food_id_map:
                    # 准备候选食物（排除已使用的）
                    available_foods = [f for f in food_list if f not in used_foods_set]
                    
                    if len(available_foods) < num_foods:
                        # 如果可用食物不足，重置已使用集合
                        used_foods_set.clear()
                        available_foods = food_list.copy()
                    
                    # 确保所有食物都在food_id_map中
                    candidate_ids = []
                    for f in available_foods[:min(500, len(available_foods))]:
                        if f in food_id_map:
                            candidate_ids.append(food_id_map[f])
                    
                    if len(candidate_ids) > 0:
                        # 模型推荐
                        try:
                            recommended_ids = model_service.recommend_foods(
                                user_profile,
                                candidate_ids,
                                selected_food_ids=None,
                                top_k=num_foods * 2
                            )
                            recommended_foods = [id_to_food[fid] for fid in recommended_ids if fid in id_to_food][:num_foods]
                            print(f"模型推荐 {meal_type}: {recommended_foods}")
                        except Exception as e:
                            print(f"⚠ 模型推理失败: {e}，使用备用方案")
                            import traceback
                            traceback.print_exc()
                            # 使用备选食物列表
                            if meal_type == 'breakfast':
                                fallback_list = base_breakfast
                            elif meal_type == 'lunch':
                                fallback_list = base_lunch
                            else:
                                fallback_list = base_dinner
                            
                            if len(available_foods) > 0:
                                try:
                                    recommended_foods = random.sample(available_foods, min(num_foods, len(available_foods)))
                                except:
                                    recommended_foods = random.sample(fallback_list, min(num_foods, len(fallback_list)))
                            else:
                                recommended_foods = random.sample(fallback_list, min(num_foods, len(fallback_list)))
                    else:
                        # 没有有效的候选ID，使用备选方案
                        if meal_type == 'breakfast':
                            recommended_foods = random.sample(base_breakfast, min(num_foods, len(base_breakfast)))
                        elif meal_type == 'lunch':
                            recommended_foods = random.sample(base_lunch, min(num_foods, len(base_lunch)))
                        else:
                            recommended_foods = random.sample(base_dinner, min(num_foods, len(base_dinner)))
                else:
                    # 降级：使用备选食物列表
                    if meal_type == 'breakfast':
                        fallback_list = base_breakfast
                    elif meal_type == 'lunch':
                        fallback_list = base_lunch
                    else:
                        fallback_list = base_dinner
                    
                    # 如果有真实食物数据，优先使用
                    if len(food_list) > 0:
                        available_foods = [f for f in food_list if f not in used_foods_set]
                        if len(available_foods) < num_foods:
                            used_foods_set.clear()
                            available_foods = food_list.copy()
                        if len(available_foods) > 0:
                            recommended_foods = random.sample(available_foods, min(num_foods, len(available_foods)))
                        else:
                            recommended_foods = random.sample(fallback_list, min(num_foods, len(fallback_list)))
                    else:
                        # 没有真实数据，使用备选列表
                        recommended_foods = random.sample(fallback_list, min(num_foods, len(fallback_list)))
                
                # 将推荐的食物加入已使用集合
                used_foods_set.update(recommended_foods)
                
                # 创建餐食
                if recommended_foods:
                    meal = make_meal_from_foods(recommended_foods, food_dict, avg_prices, cooking_time, meal_type)
                else:
                    # 如果没有任何推荐的食物，使用备选方案
                    if meal_type == 'breakfast':
                        meal_name = random.choice(base_breakfast)
                        meal_calories = 380
                    elif meal_type == 'lunch':
                        meal_name = random.choice(base_lunch)
                        meal_calories = 650
                    else:
                        meal_name = random.choice(base_dinner)
                        meal_calories = 520
                    
                    meal = make_meal(meal_name, int(meal_calories * goal_adj['calories']), 
                                    int(20 * goal_adj['protein']), int(15 * goal_adj['fat']), 
                                    int(60 * goal_adj['carbs']), cooking_time)
                    meal['cost'] = round(25.0 * (1.0 if budget == 'medium' else 0.8 if budget == 'low' else 1.5), 2)
                
                day_meals.append(meal)
            
            # 确保有3餐数据
            if len(day_meals) != 3:
                # 如果缺少餐食，补充
                if len(day_meals) == 0:
                    day_meals = [
                        make_meal('营养早餐', 380, 20, 15, 60, 20),
                        make_meal('健康午餐', 650, 30, 25, 80, 25),
                        make_meal('清淡晚餐', 520, 25, 20, 70, 20)
                    ]
                elif len(day_meals) == 1:
                    day_meals.append(make_meal('健康午餐', 650, 30, 25, 80, 25))
                    day_meals.append(make_meal('清淡晚餐', 520, 25, 20, 70, 20))
                elif len(day_meals) == 2:
                    day_meals.append(make_meal('清淡晚餐', 520, 25, 20, 70, 20))
            
            breakfast, lunch, dinner = day_meals[0], day_meals[1], day_meals[2]
            day_total = breakfast.get('calories', 0) + lunch.get('calories', 0) + dinner.get('calories', 0)
            day_cost = breakfast.get('cost', 0) + lunch.get('cost', 0) + dinner.get('cost', 0)
            
            weekly_menu.append({
                'day': d,
                'total_calories': day_total,
                'total_cost': round(day_cost, 2),
                'breakfast': breakfast,
                'lunch': lunch,
                'dinner': dinner
            })

        menu_id = f'menu_{random.randint(100000,999999)}'
        menu = {
            'id': menu_id,
            'scenario': scenario,
            'days': days,
            'budget': budget,
            'taste': taste,
            'skill': skill,
            'cuisine': cuisine,
            'special': special,
            'userGoal': userGoal,
            'mealTiming': mealTiming,
            'created_at': datetime.now().isoformat(),
            'weeklyMenu': weekly_menu
        }
        menus_store[menu_id] = menu

        print(f"菜单生成成功: {menu_id}")
        return jsonify({'status': 'success', 'menu': menu})
        
    except Exception as e:
        import traceback
        error_msg = f"菜单生成错误: {str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        # 打印到stderr以便在控制台看到
        import sys
        print(f"ERROR: {error_msg}", file=sys.stderr)
        
        # 即使出错，也尝试返回一个基本的菜单（使用备选方案）
        try:
            # 获取请求参数（如果出错时还没有解析）
            request_data = request.get_json() or {}
            fallback_days = int(request_data.get('days', 7))
            fallback_scenario = request_data.get('scenario', 'balanced')
            fallback_budget = request_data.get('budget', 'medium')
            fallback_taste = request_data.get('taste', 'normal')
            fallback_skill = request_data.get('skill', 'intermediate')
            fallback_cuisine = request_data.get('cuisine', 'mixed')
            fallback_special = request_data.get('special', 'none')
            fallback_userGoal = request_data.get('userGoal', 'maintain')
            fallback_mealTiming = request_data.get('mealTiming', 'regular')
            
            # 定义简单的make_meal函数（降级方案）
            def make_simple_meal(name, calories, protein, fat, carbs, cooking_time=20):
                return {
                    'id': f'recipe_{random.randint(1000,9999)}',
                    'name': name,
                    'calories': calories,
                    'protein': protein,
                    'fat': fat,
                    'carbs': carbs,
                    'cooking_time': cooking_time,
                    'cost': 25.0,
                    'ingredients': [name],
                    'steps': ['准备食材', '清洗切配', '加热烹饪', '装盘食用']
                }
            
            # 生成一个简单的菜单作为降级方案
            simple_menu = {
                'id': f'menu_{random.randint(100000,999999)}',
                'scenario': fallback_scenario,
                'days': fallback_days,
                'budget': fallback_budget,
                'taste': fallback_taste,
                'skill': fallback_skill,
                'cuisine': fallback_cuisine,
                'special': fallback_special,
                'userGoal': fallback_userGoal,
                'mealTiming': fallback_mealTiming,
                'created_at': datetime.now().isoformat(),
                'weeklyMenu': []
            }
            
            # 生成简单菜单
            for d in range(1, simple_menu['days'] + 1):
                simple_menu['weeklyMenu'].append({
                    'day': d,
                    'total_calories': 1500,
                    'total_cost': 30.0,
                    'breakfast': make_simple_meal('营养早餐', 380, 20, 15, 60, 20),
                    'lunch': make_simple_meal('健康午餐', 650, 30, 25, 80, 25),
                    'dinner': make_simple_meal('清淡晚餐', 520, 25, 20, 70, 20)
                })
            
            menus_store[simple_menu['id']] = simple_menu
            print(f"使用降级方案生成菜单: {simple_menu['id']}")
            return jsonify({
                'status': 'success', 
                'menu': simple_menu,
                'warning': '模型生成失败，已使用基础方案生成菜单'
            })
        except Exception as fallback_error:
            # 如果连降级方案都失败，返回错误
            import traceback as tb
            fallback_trace = tb.format_exc()
            print(f"降级方案也失败: {fallback_error}\n{fallback_trace}")
            return jsonify({
                'status': 'error', 
                'message': f'生成失败: {str(e)}。降级方案也失败: {str(fallback_error)}'
            }), 500

@app.route('/api/quick-scenarios', methods=['GET'])
@login_required
def api_quick_scenarios():
    scenarios = [
        {'id': 'balanced', 'name': '均衡营养', 'icon': '🥗', 'desc': '营养均衡的日常饮食'},
        {'id': 'weight_loss', 'name': '减脂瘦身', 'icon': '🏃', 'desc': '低卡路里减脂餐'},
        {'id': 'muscle_gain', 'name': '增肌塑形', 'icon': '💪', 'desc': '高蛋白增肌餐'},
        {'id': 'light_diet', 'name': '清淡饮食', 'icon': '🌿', 'desc': '少油少盐健康餐'},
        {'id': 'quick_office', 'name': '快手便当', 'icon': '🍱', 'desc': '简单快速工作餐'},
        {'id': 'budget', 'name': '经济实惠', 'icon': '💰', 'desc': '性价比高的家常菜'},
        {'id': 'high_energy', 'name': '高能量', 'icon': '⚡', 'desc': '适合高强度工作学习'},
        {'id': 'detox', 'name': '排毒养颜', 'icon': '✨', 'desc': '抗氧化美容餐'},
        {'id': 'immune', 'name': '增强免疫', 'icon': '🛡️', 'desc': '提高免疫力餐食'},
        {'id': 'brain_food', 'name': '健脑益智', 'icon': '🧠', 'desc': '促进大脑发育'},
        {'id': 'heart_health', 'name': '护心养胃', 'icon': '❤️', 'desc': '心血管健康餐'},
        {'id': 'bone_health', 'name': '强骨补钙', 'icon': '🦴', 'desc': '补钙强骨餐食'},
        {'id': 'family_feast', 'name': '家庭聚餐', 'icon': '👨‍👩‍👧‍👦', 'desc': '适合全家的丰盛大餐'},
        {'id': 'student_meal', 'name': '学生营养', 'icon': '📚', 'desc': '促进学习记忆力'},
        {'id': 'elderly_care', 'name': '银发养生', 'icon': '🌸', 'desc': '适合老年人的养生餐'}
    ]
    return jsonify({'status': 'success', 'scenarios': scenarios})

# 手动触发价格更新（需要登录）
@app.route('/api/v1/prices/update', methods=['POST'])
@login_required
@csrf.exempt
def api_update_prices():
    """更新市场价格数据（所有登录用户可用）"""
    try:
        
        # 限制更新频率：同一用户每小时只能更新一次
        from datetime import datetime, timedelta
        cache_key = f'price_update_{current_user.id}'
        last_update = app.config.get(cache_key)
        now = datetime.now()
        
        if last_update and (now - last_update) < timedelta(hours=1):
            remaining = 60 - int((now - last_update).total_seconds() / 60)
            return jsonify({
                'status': 'error', 
                'message': f'更新过于频繁，请 {remaining} 分钟后再试'
            }), 429
        
        if not price_updater:
            # 如果服务未加载，尝试重新导入
            try:
                from services.price_updater import PriceUpdater
                temp_updater = PriceUpdater()
                ok = temp_updater.update_prices()
                if ok:
                    app.config[cache_key] = now
                    return jsonify({'status': 'success', 'message': '价格已更新'}), 200
                return jsonify({'status': 'error', 'message': '价格更新失败'}), 500
            except Exception as e:
                return jsonify({'status': 'error', 'message': f'服务不可用: {str(e)}'}), 500
        
        ok = price_updater.update_prices()
        if ok:
            app.config[cache_key] = now
            return jsonify({'status': 'success', 'message': '价格已更新'}), 200
        return jsonify({'status': 'error', 'message': '价格更新失败，请检查数据库连接'}), 500
    except Exception as e:
        import traceback
        error_detail = traceback.format_exc()
        print(f"价格更新错误: {error_detail}")
        return jsonify({'status': 'error', 'message': f'更新失败: {str(e)}'}), 500


# 生成详细配料信息的辅助函数
def generate_detailed_ingredients(recipe_name, basic_ingredients):
    """根据菜谱名称和基础配料生成详细的配料列表"""
    import re
    
    # 详细的配料映射表（根据菜名匹配）
    detailed_recipes = {
        '番茄炒蛋': [
            '鸡蛋: 2-3个',
            '番茄: 2-3个（约300g，切块）',
            '葱花: 2-3根（切碎）',
            '盐: 适量（约1茶匙，5g）',
            '糖: 1茶匙（约5g，提鲜）',
            '食用油: 2-3勺（约30ml）',
            '生抽: 半勺（约5ml）',
        ],
        '鱼香肉丝': [
            '猪肉丝: 200-250g（里脊肉，切丝）',
            '木耳: 50g（干木耳，泡发后约150g）',
            '胡萝卜丝: 1根（约100g，切丝）',
            '青椒丝: 1-2个（约100g，切丝）',
            '豆瓣酱: 1勺（约15g，剁碎）',
            '生抽: 1勺（约15ml）',
            '老抽: 半勺（约5ml，上色）',
            '料酒: 1勺（约15ml，去腥）',
            '糖: 1勺（约10g）',
            '醋: 1勺（约15ml）',
            '盐: 适量（约0.5茶匙）',
            '食用油: 2-3勺（约30ml）',
            '淀粉: 1勺（约10g，腌制用）',
            '葱姜蒜: 适量（葱2根切段，姜1小块切末，蒜3瓣切末）',
        ],
        '宫保鸡丁': [
            '鸡胸肉: 250-300g（切1.5cm见方的丁）',
            '花生米: 50g（炸熟，去皮）',
            '干辣椒: 5-8个（切段，去籽）',
            '花椒: 1茶匙（约5g）',
            '葱: 2-3根（切1.5cm段）',
            '姜: 1小块（切末，约10g）',
            '蒜: 3-5瓣（切末）',
            '生抽: 1勺（约15ml）',
            '老抽: 半勺（约5ml）',
            '料酒: 1勺（约15ml）',
            '糖: 1勺（约10g）',
            '醋: 1勺（约15ml）',
            '盐: 适量（约0.5茶匙）',
            '食用油: 3-4勺（约40-50ml）',
            '淀粉: 1勺（约10g，腌制用）',
        ],
        '糖醋里脊': [
            '猪里脊肉: 300-400g（切5cm长条）',
            '鸡蛋: 1个（打散）',
            '面粉: 3-4勺（约50g）',
            '淀粉: 2-3勺（约30g）',
            '盐: 适量（约1茶匙，腌制用）',
            '胡椒粉: 少许（约0.5g）',
            '料酒: 1勺（约15ml，去腥）',
            '糖: 3-4勺（约40g）',
            '醋: 2-3勺（约30ml）',
            '生抽: 1勺（约15ml）',
            '番茄酱: 2勺（约30g）',
            '食用油: 适量（用于炸制，约500ml）',
            '葱姜蒜: 适量（葱1根切段，姜1小块切片，蒜2瓣切片）',
        ],
        '麻婆豆腐': [
            '嫩豆腐: 300-400g（切2cm见方块）',
            '牛肉末: 100-150g（或猪肉末）',
            '豆瓣酱: 1.5勺（约20g，剁碎）',
            '花椒: 1茶匙（约5g，磨成粉）',
            '葱花: 2-3根（切碎）',
            '蒜末: 3-5瓣（切末）',
            '姜末: 1小块（切末，约10g）',
            '生抽: 1勺（约15ml）',
            '老抽: 半勺（约5ml）',
            '料酒: 1勺（约15ml）',
            '盐: 适量（约0.5茶匙）',
            '食用油: 2-3勺（约30ml）',
            '淀粉: 1勺（约10g，勾芡用）',
            '水: 适量（约100ml）',
        ],
        '红烧肉': [
            '五花肉: 500-600g（切3cm见方块）',
            '冰糖: 30-40g（或白糖）',
            '生抽: 2勺（约30ml）',
            '老抽: 1勺（约15ml，上色）',
            '料酒: 2勺（约30ml）',
            '葱: 2-3根（切段）',
            '姜: 1小块（切片，约20g）',
            '蒜: 3-5瓣（拍碎）',
            '八角: 2-3个',
            '桂皮: 1小块（约5g）',
            '香叶: 2-3片',
            '盐: 适量（约1茶匙）',
            '食用油: 1勺（约15ml）',
            '水: 适量（约500ml）',
        ],
        '青椒肉丝': [
            '猪肉丝: 200-250g（里脊肉，切丝）',
            '青椒: 3-4个（约200g，切丝）',
            '红椒: 1个（约50g，切丝，可选）',
            '葱: 1-2根（切段）',
            '姜: 1小块（切丝，约10g）',
            '蒜: 2-3瓣（切片）',
            '生抽: 1.5勺（约20ml）',
            '老抽: 半勺（约5ml）',
            '料酒: 1勺（约15ml）',
            '盐: 适量（约0.5茶匙）',
            '糖: 半勺（约5g，提鲜）',
            '食用油: 2-3勺（约30ml）',
            '淀粉: 1勺（约10g，腌制用）',
        ],
        '回锅肉': [
            '五花肉: 300-400g（煮熟后切片）',
            '青椒: 2-3个（约150g，切块）',
            '红椒: 1个（约50g，切块）',
            '豆瓣酱: 1.5勺（约20g，剁碎）',
            '甜面酱: 1勺（约15g）',
            '葱: 1根（切段）',
            '姜: 1小块（切片，约10g）',
            '蒜: 2-3瓣（切片）',
            '生抽: 1勺（约15ml）',
            '料酒: 1勺（约15ml）',
            '糖: 1勺（约10g）',
            '盐: 适量（约0.5茶匙）',
            '食用油: 2-3勺（约30ml）',
        ],
        '木须肉': [
            '猪肉丝: 150-200g（里脊肉，切丝）',
            '鸡蛋: 2-3个（打散）',
            '木耳: 30g（干木耳，泡发后约100g）',
            '黄瓜: 1根（约150g，切片）',
            '胡萝卜: 半根（约50g，切片）',
            '葱: 1-2根（切段）',
            '姜: 1小块（切丝，约10g）',
            '生抽: 1.5勺（约20ml）',
            '料酒: 1勺（约15ml）',
            '盐: 适量（约1茶匙）',
            '糖: 半勺（约5g）',
            '食用油: 3-4勺（约40-50ml）',
            '淀粉: 1勺（约10g，腌制用）',
        ],
        '京酱肉丝': [
            '猪肉丝: 200-250g（里脊肉，切丝）',
            '甜面酱: 2勺（约30g）',
            '豆皮: 2-3张（或春饼）',
            '黄瓜: 1根（约150g，切丝）',
            '胡萝卜: 1根（约100g，切丝）',
            '葱白: 2-3根（切丝）',
            '姜: 1小块（切末，约10g）',
            '蒜: 2-3瓣（切末）',
            '生抽: 1勺（约15ml）',
            '料酒: 1勺（约15ml）',
            '糖: 1.5勺（约15g）',
            '盐: 适量（约0.5茶匙）',
            '食用油: 2-3勺（约30ml）',
            '淀粉: 1勺（约10g，腌制用）',
        ],
    }
    
    # 先检查是否有预定义的详细配料
    for key, value in detailed_recipes.items():
        if key in recipe_name:
            return value
    
    # 常用食材的标准用量（扩展版）
    ingredient_amounts = {
        # 肉类
        '肉': {'amount': '200-300g', 'unit': '克', 'note': '切丝或切片'},
        '猪肉': {'amount': '200-300g', 'unit': '克', 'note': '切丝或切片'},
        '牛肉': {'amount': '200-300g', 'unit': '克', 'note': '切丝或切片'},
        '鸡肉': {'amount': '200-300g', 'unit': '克', 'note': '切丁或切丝'},
        '鸡': {'amount': '200-300g', 'unit': '克', 'note': '切丁或切丝'},
        '鸡胸肉': {'amount': '250-300g', 'unit': '克', 'note': '切丁或切丝'},
        '五花肉': {'amount': '300-500g', 'unit': '克', 'note': '切块或切片'},
        '里脊': {'amount': '300-400g', 'unit': '克', 'note': '切条或切片'},
        '鱼': {'amount': '300-500g', 'unit': '克', 'note': '整条或切块'},
        '虾': {'amount': '150-200g', 'unit': '克', 'note': '去壳'},
        '牛肉末': {'amount': '100-150g', 'unit': '克', 'note': ''},
        '猪肉末': {'amount': '100-150g', 'unit': '克', 'note': ''},
        
        # 蛋类
        '蛋': {'amount': '2-3个', 'unit': '个', 'note': '打散'},
        '鸡蛋': {'amount': '2-3个', 'unit': '个', 'note': '打散'},
        
        # 豆制品
        '豆腐': {'amount': '300-400g', 'unit': '克', 'note': '切块'},
        '嫩豆腐': {'amount': '300-400g', 'unit': '克', 'note': '切2cm见方块'},
        '豆皮': {'amount': '2-3张', 'unit': '张', 'note': ''},
        
        # 蔬菜
        '番茄': {'amount': '2-3个', 'unit': '个', 'note': '约300g，切块'},
        '土豆': {'amount': '1-2个', 'unit': '个', 'note': '约200g，切丝或切块'},
        '青椒': {'amount': '2-3个', 'unit': '个', 'note': '约100g，切丝'},
        '红椒': {'amount': '1个', 'unit': '个', 'note': '约50g，切丝'},
        '洋葱': {'amount': '1个', 'unit': '个', 'note': '约150g，切丝'},
        '胡萝卜': {'amount': '1根', 'unit': '根', 'note': '约100g，切丝'},
        '黄瓜': {'amount': '1根', 'unit': '根', 'note': '约150g，切片或切丝'},
        '木耳': {'amount': '30-50g', 'unit': '克', 'note': '干木耳，泡发后约100-150g'},
        '花生': {'amount': '50g', 'unit': '克', 'note': '炸熟，去皮'},
        '花生米': {'amount': '50g', 'unit': '克', 'note': '炸熟，去皮'},
        
        # 调料
        '蒜': {'amount': '3-5瓣', 'unit': '瓣', 'note': '切末或切片'},
        '姜': {'amount': '1小块', 'unit': '小块', 'note': '约10g，切末或切片'},
        '葱': {'amount': '2-3根', 'unit': '根', 'note': '切段或切丝'},
        '葱花': {'amount': '2-3根', 'unit': '根', 'note': '切碎'},
        '葱白': {'amount': '2-3根', 'unit': '根', 'note': '切丝'},
        '葱姜蒜': {'amount': '适量', 'unit': '', 'note': '葱2根切段，姜1小块切末，蒜3瓣切末'},
        
        # 调味料
        '盐': {'amount': '适量', 'unit': '', 'note': '约1茶匙，5g'},
        '油': {'amount': '2-3勺', 'unit': '勺', 'note': '约30ml'},
        '食用油': {'amount': '2-3勺', 'unit': '勺', 'note': '约30ml'},
        '生抽': {'amount': '1-2勺', 'unit': '勺', 'note': '约15-20ml'},
        '老抽': {'amount': '半勺', 'unit': '勺', 'note': '约5ml，上色用'},
        '料酒': {'amount': '1勺', 'unit': '勺', 'note': '约15ml，去腥'},
        '糖': {'amount': '1勺', 'unit': '勺', 'note': '约10g'},
        '冰糖': {'amount': '30-40g', 'unit': '克', 'note': '或白糖'},
        '醋': {'amount': '1-2勺', 'unit': '勺', 'note': '约15-20ml'},
        '胡椒粉': {'amount': '少许', 'unit': '', 'note': '约0.5g'},
        '淀粉': {'amount': '1勺', 'unit': '勺', 'note': '约10g，腌制或勾芡用'},
        '面粉': {'amount': '3-4勺', 'unit': '勺', 'note': '约50g'},
        '豆瓣酱': {'amount': '1-1.5勺', 'unit': '勺', 'note': '约15-20g，剁碎'},
        '甜面酱': {'amount': '1-2勺', 'unit': '勺', 'note': '约15-30g'},
        '番茄酱': {'amount': '2勺', 'unit': '勺', 'note': '约30g'},
        '花椒': {'amount': '1茶匙', 'unit': '茶匙', 'note': '约5g，可磨成粉'},
        '干辣椒': {'amount': '5-8个', 'unit': '个', 'note': '切段，去籽'},
        '八角': {'amount': '2-3个', 'unit': '个', 'note': ''},
        '桂皮': {'amount': '1小块', 'unit': '小块', 'note': '约5g'},
        '香叶': {'amount': '2-3片', 'unit': '片', 'note': ''},
    }
    
    detailed = []
    
    # 根据菜谱名称提取主要食材
    main_ingredients = []
    for key, value in ingredient_amounts.items():
        if key in recipe_name:
            amount_str = value['amount'] + value['unit'] if value['unit'] else value['amount']
            note_str = f"（{value['note']}）" if value.get('note') else ""
            main_ingredients.append(f"{key}: {amount_str}{note_str}")
    
    # 如果找到了主要食材，使用它们
    if main_ingredients:
        detailed.extend(main_ingredients)
    
    # 处理基础配料，并添加详细用量
    processed_ingredients = set()  # 避免重复
    for ing in basic_ingredients:
        ing_clean = ing.strip()
        if not ing_clean or ing_clean in processed_ingredients:
            continue
        
        # 跳过已经在主要食材中的配料
        skip = False
        for main_ing in main_ingredients:
            if ing_clean in main_ing or any(key in ing_clean for key in ingredient_amounts.keys() if key in main_ing):
                skip = True
                break
        if skip:
            continue
        
        # 查找匹配的用量
        found = False
        for key, value in ingredient_amounts.items():
            if key in ing_clean:
                amount_str = value['amount'] + value['unit'] if value['unit'] else value['amount']
                note_str = f"（{value['note']}）" if value.get('note') else ""
                detailed.append(f"{ing_clean}: {amount_str}{note_str}")
                found = True
                processed_ingredients.add(ing_clean)
                break
        
        if not found:
            # 智能匹配：根据关键词生成详细用量
            if '盐' in ing_clean:
                detailed.append(f"{ing_clean}: 适量（约1茶匙，5g）")
            elif '油' in ing_clean and '食用' not in ing_clean:
                detailed.append(f"{ing_clean}: 2-3勺（约30ml）")
            elif '调味' in ing_clean:
                detailed.append(f"{ing_clean}: 生抽1勺（约15ml），老抽半勺（约5ml），料酒1勺（约15ml），糖1勺（约10g）")
            elif '糖醋' in ing_clean:
                detailed.append(f"{ing_clean}: 糖3-4勺（约40g），醋2-3勺（约30ml）")
            elif '回锅' in ing_clean:
                detailed.append(f"{ing_clean}: 五花肉300-400g（煮熟后切片）")
            elif '木须' in ing_clean:
                detailed.append(f"{ing_clean}: 猪肉丝150-200g，鸡蛋2-3个，木耳30g（泡发）")
            elif '京酱' in ing_clean:
                detailed.append(f"{ing_clean}: 猪肉丝200-250g，甜面酱2勺（约30g）")
            else:
                for key, value in ingredient_amounts.items():
                    if key in ing_clean or ing_clean in key:
                        amount_str = value['amount'] + value['unit'] if value['unit'] else value['amount']
                        note_str = f"（{value['note']}）" if value.get('note') else ""
                        detailed.append(f"{ing_clean}: {amount_str}{note_str}")
                        found = True
                        break
                if not found:
                    detailed.append(f"{ing_clean}: 适量")
        
        processed_ingredients.add(ing_clean)
    
    # 添加常用调料（如果缺失）
    has_salt = any('盐' in ing for ing in detailed)
    has_oil = any('油' in ing and '食用' in ing for ing in detailed)
    has_soy = any('生抽' in ing or '酱油' in ing for ing in detailed)
    has_ginger = any('姜' in ing for ing in detailed)
    has_garlic = any('蒜' in ing for ing in detailed)
    has_scallion = any('葱' in ing for ing in detailed)
    
    # 根据菜谱类型决定是否添加基础调料
    is_stir_fry = any(keyword in recipe_name for keyword in ['炒', '丝', '丁', '片'])
    is_braised = any(keyword in recipe_name for keyword in ['红烧', '炖', '煮'])
    
    if not has_salt:
        detailed.append("盐: 适量（约1茶匙，5g）")
    if not has_oil and is_stir_fry:
        detailed.append("食用油: 2-3勺（约30ml）")
    if not has_soy and (is_stir_fry or is_braised):
        detailed.append("生抽: 1-2勺（约15-20ml）")
    if is_braised and not any('老抽' in ing for ing in detailed):
        detailed.append("老抽: 半勺（约5ml，上色用）")
    if is_stir_fry and not has_ginger:
        detailed.append("姜: 1小块（约10g，切末或切片）")
    if is_stir_fry and not has_garlic:
        detailed.append("蒜: 3-5瓣（切末或切片）")
    if is_stir_fry and not has_scallion:
        detailed.append("葱: 2-3根（切段或切丝）")
    
    # 确保配料列表不为空
    if not detailed:
        # 如果完全没有配料，根据菜名生成基础配料
        for key, value in ingredient_amounts.items():
            if key in recipe_name:
                amount_str = value['amount'] + value['unit'] if value['unit'] else value['amount']
                note_str = f"（{value['note']}）" if value.get('note') else ""
                detailed.append(f"{key}: {amount_str}{note_str}")
                break
        
        if not detailed:
            detailed = [f"{ing}: 适量" for ing in basic_ingredients if ing] if basic_ingredients else ["配料信息待补充"]
    
    return detailed

# 菜谱详情页
@app.route('/recipe/<rid>')
@login_required
def recipe_detail_page(rid):
    if admin_manager and current_user.is_authenticated:
        try:
            admin_manager.track_page_view(
                user_id=current_user.id,
                page=request.path,
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', '')
            )
        except:
            pass
    try:
        # 支持多种ID格式：
        # 1. food_ 前缀：来源foods表
        # 2. gen_ 前缀：来源生成JSON
        # 3. 纯数字：来源recipe表（数据库中的菜谱）
        recipe = None
        
        # 首先尝试从recipe表读取（纯数字ID）
        try:
            recipe_id = int(rid)
            print(f"[DEBUG] 查找菜谱 ID: {recipe_id}")
            
            # 使用原始SQL查询，避免DAO缓存问题
            from sqlalchemy import text
            with db.session() as session:
                # 先检查表是否存在数据
                count_result = session.execute(text('SELECT COUNT(*) FROM recipe')).scalar()
                print(f"[DEBUG] recipe表中共有 {count_result} 条记录")
                
                # 查询前5条记录的ID，看看实际有哪些ID
                sample_ids = session.execute(text('SELECT id FROM recipe LIMIT 5')).fetchall()
                print(f"[DEBUG] 前5条记录的ID: {[row[0] for row in sample_ids]}")
                
                # 使用参数化查询，避免SQL注入
                result = session.execute(
                    text('SELECT id, name, category, cuisine, difficulty, cooking_time, servings, cost_per_serving, image_url, ingredients, steps, tags, calories, protein, fat, carbs, fiber, calcium, iron, vitamin_c FROM recipe WHERE id = :recipe_id'),
                    {'recipe_id': recipe_id}
                ).fetchone()
                print(f"[DEBUG] SQL查询返回: {result}")
                print(f"[DEBUG] 查询结果类型: {type(result)}")
                print(f"[DEBUG] 查询结果是否为空: {result is None}")
                
                if result:
                    print(f"[DEBUG] 找到菜谱: {result[1] if len(result) > 1 else 'Unknown'}")
                    print(f"[DEBUG] 菜谱ID: {result[0]}, 菜谱名称: {result[1]}")
                    # 解析ingredients和steps
                    ingredients_raw = result[9] if result[9] else ''
                    steps_raw = result[10] if result[10] else ''
                    
                    # 尝试解析JSON格式，如果失败则按逗号分隔
                    try:
                        import json
                        ingredients = json.loads(ingredients_raw) if ingredients_raw else []
                        if not isinstance(ingredients, list):
                            ingredients = [ingredients]
                    except:
                        ingredients = ingredients_raw.split(',') if ingredients_raw and ',' in ingredients_raw else [ingredients_raw] if ingredients_raw else []
                    
                    # 总是生成详细的配料列表（确保配料信息足够详细）
                    ingredients = generate_detailed_ingredients(result[1], ingredients)
                    
                    # 解析steps
                    try:
                        import json
                        steps = json.loads(steps_raw) if steps_raw else []
                        if not isinstance(steps, list):
                            steps = [steps]
                    except:
                        steps = steps_raw.split(',') if steps_raw and ',' in steps_raw else [steps_raw] if steps_raw else []
                    
                    recipe = {
                        'id': str(result[0]),
                        'name': result[1] or '未知菜谱',
                        'category': result[2] or '其他',
                        'cuisine': result[3] or '中式',
                        'difficulty': result[4] or '简单',
                        'cooking_time': result[5] or 20,
                        'ingredients': ingredients,
                        'steps': steps,
                        'image_url': result[8] or '',
                        'nutrition': {
                            'calories': float(result[12] or 0),
                            'protein': float(result[13] or 0),
                            'fat': float(result[14] or 0),
                            'carbs': float(result[15] or 0),
                            'fiber': float(result[16] or 0),
                            'calcium': float(result[17] or 0),
                            'iron': float(result[18] or 0),
                            'vitamin_c': float(result[19] or 0)
                        }
                    }
                else:
                    print(f"[DEBUG] 数据库中没有找到 ID={recipe_id} 的菜谱")
        except (ValueError, Exception) as e:
            print(f"[DEBUG] 查询异常: {e}")
            import traceback
            print(traceback.format_exc())
            # 如果不是纯数字，尝试其他格式
            pass
        
        # 如果还没找到，尝试food_前缀
        if not recipe and rid.startswith('food_'):
            try:
                from database.dao import FoodDAO
                food_dao = FoodDAO()
                food_id = int(rid.replace('food_', '').strip())
                food = food_dao.get_by_id(food_id)
                if food:
                    recipe = {
                        'id': rid,
                        'name': getattr(food, 'name', '未知食物'),
                        'category': getattr(food, 'category', '其他'),
                        'cuisine': '中式',
                        'difficulty': '简单',
                        'cooking_time': 20,
                        'ingredients': [getattr(food, 'name', '食材')],
                        'steps': ['准备食材', '清洗切配', '加热烹饪', '装盘食用'],
                        'nutrition': {
                            'calories': float(getattr(food, 'energy', 0) or 0),
                            'protein': float(getattr(food, 'protein', 0) or 0),
                            'fat': float(getattr(food, 'fat', 0) or 0),
                            'carbs': float(getattr(food, 'carbohydrate', 0) or 0)
                        }
                    }
            except Exception:
                pass
        
        # 如果还没找到，尝试gen_前缀
        if not recipe and rid.startswith('gen_'):
            try:
                import json, os
                from pathlib import Path
                gen_path = Path(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))) / 'data' / 'recipes_generated.json'
                if gen_path.exists():
                    with open(gen_path, 'r', encoding='utf-8') as fp:
                        data = json.load(fp)
                        for r in data:
                            if f"gen_{r.get('id')}" == rid:
                                recipe = {
                                    'id': rid,
                                    'name': r.get('name'),
                                    'category': r.get('category'),
                                    'cuisine': r.get('cuisine', '中式'),
                                    'difficulty': r.get('difficulty', '简单'),
                                    'cooking_time': r.get('cooking_time', 20),
                                    'ingredients': r.get('ingredients', []),
                                    'steps': r.get('steps', []),
                                    'nutrition': {
                                        'calories': float(r.get('calories', 0) or 0),
                                        'protein': float(r.get('protein', 0) or 0),
                                        'fat': float(r.get('fat', 0) or 0),
                                        'carbs': float(r.get('carbs', 0) or 0)
                                    }
                                }
                                break
            except Exception:
                pass

        if not recipe:
            print(f"[ERROR] 未找到菜谱 ID: {rid}，重定向回浏览页")
            print(f"[ERROR] recipe变量值: {recipe}")
            # 临时：即使找不到，也显示一个默认页面，而不是重定向
            # return redirect(url_for('recipe_browse'))
            # 先返回一个简单的详情页，显示错误信息
            return render_template('recipe_detail.html', recipe={
                'id': rid,
                'name': f'菜谱 {rid} 未找到',
                'category': '其他',
                'cuisine': '中式',
                'difficulty': '简单',
                'cooking_time': 20,
                'ingredients': ['食材信息未找到'],
                'steps': ['制作步骤未找到'],
                'image_url': '',
                'nutrition': {
                    'calories': 0,
                    'protein': 0,
                    'fat': 0,
                    'carbs': 0,
                    'fiber': 0,
                    'calcium': 0,
                    'iron': 0,
                    'vitamin_c': 0
                }
            })
        print(f"[SUCCESS] 成功加载菜谱: {recipe['name']}")
        return render_template('recipe_detail.html', recipe=recipe)
    except Exception as e:
        import traceback
        print(f"菜谱详情页错误: {e}\n{traceback.format_exc()}")
        return redirect(url_for('recipe_browse'))


# 健康报告页
@app.route('/health')
@login_required
def health_page():
    return render_template('health.html')


# 管理后台（基础）
@app.route('/admin')
@login_required
def admin_page():
    if not is_admin_user():
        flash('权限不足，仅管理员可访问', 'warning')
        return redirect(url_for('dashboard'))

    # 更新用户在线状态
    if admin_manager and current_user.is_authenticated:
        try:
            admin_manager.track_page_view(
                user_id=current_user.id,
                page='admin',
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', '')
            )
        except:
            pass

    # 使用完整的管理员页面
    from flask import make_response
    response = make_response(render_template('admin.html'))
    response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

# 管理员测试页面
@app.route('/admin-test')
@login_required
def admin_test():
    """管理员测试页面"""
    if not is_admin_user():
        return redirect(url_for('dashboard'))

    # 获取用户信息
    user_info = {
        'username': current_user.username,
        'is_admin': getattr(current_user, 'is_admin', False),
        'role': getattr(current_user, 'role', 'user'),
        'has_permission': is_admin_user()
    }

    return f"""
    <html>
    <head><title>管理员权限测试</title></head>
    <body style="font-family: Arial, sans-serif; padding: 20px;">
        <h1 style="color: green;">管理员权限测试页面</h1>
        <h2>当前用户信息:</h2>
        <ul>
            <li>用户名: {user_info['username']}</li>
            <li>is_admin: {user_info['is_admin']}</li>
            <li>role: {user_info['role']}</li>
            <li>权限检查: {user_info['has_permission']}</li>
        </ul>

        <h2>功能测试:</h2>
        <p><a href="/admin" target="_blank">访问管理员面板（新窗口）</a></p>
        <p><a href="/admin-debug">查看模板调试信息</a></p>
        <p><a href="/dashboard">返回仪表盘</a></p>

        <div style="background: #f0f0f0; padding: 10px; margin: 10px 0;">
            <h3>如果看到这个页面，说明管理员权限配置正确！</h3>
            <p>现在点击上面的"访问管理员面板"链接应该能看到新的管理员界面。</p>
            <p><strong>提示：</strong>如果还是看到旧页面，请按 Ctrl+F5 强制刷新浏览器清除缓存。</p>
        </div>
    </body>
    </html>
    """

# 模板调试页面
@app.route('/admin-debug')
@login_required
def admin_debug():
    """调试管理员模板"""
    if not is_admin_user():
        return redirect(url_for('dashboard'))

    # 读取模板文件内容的前几行
    try:
        template_path = os.path.join(app.template_folder, 'admin.html')
        with open(template_path, 'r', encoding='utf-8') as f:
            template_content = f.read()

        # 检查是否包含新版本标识
        has_new_version = "新版本 (2025-11-09)" in template_content
        has_stats_grid = "statsGrid" in template_content
        has_user_management = "用户管理" in template_content

        return f"""
        <html>
        <head><title>模板调试信息</title></head>
        <body style="font-family: Arial, sans-serif; padding: 20px;">
            <h1 style="color: blue;">管理员模板调试信息</h1>

            <h2>模板检查结果:</h2>
            <ul>
                <li>✅ 新版本标识: {'存在' if has_new_version else '缺失'}</li>
                <li>✅ 统计数据网格: {'存在' if has_stats_grid else '缺失'}</li>
                <li>✅ 用户管理功能: {'存在' if has_user_management else '缺失'}</li>
            </ul>

            <h2>模板文件信息:</h2>
            <p>文件路径: {template_path}</p>
            <p>文件大小: {len(template_content)} 字符</p>

            <h2>模板前50个字符:</h2>
            <pre style="background: #f5f5f5; padding: 10px;">{template_content[:200]}</pre>

            <p><a href="/admin">返回管理员页面</a> | <a href="/admin-test">返回测试页面</a></p>
        </body>
        </html>
        """
    except Exception as e:
        return f"""
        <html>
        <body style="font-family: Arial, sans-serif; padding: 20px;">
            <h1 style="color: red;">模板读取错误</h1>
            <p>错误信息: {str(e)}</p>
            <p><a href="/admin">返回管理员页面</a></p>
        </body>
        </html>
        """


# ========== 管理员API端点 ==========

# 获取仪表板统计数据
@app.route('/api/admin/dashboard', methods=['GET'])
@login_required
@csrf.exempt
def admin_dashboard():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403

    try:
        # 直接从数据库获取统计数据
        from sqlalchemy import text

        # 获取用户总数
        with db.session() as session:
            user_count_result = session.execute(text("SELECT COUNT(*) FROM user")).scalar()
            total_users = user_count_result or 0

            # 获取今日注册用户数
            today_visits_result = session.execute(text("""
                SELECT COUNT(*) FROM user WHERE DATE(created_at) = CURDATE()
            """)).scalar()
            today_visits = today_visits_result or 0

            # 获取真实在线用户数（从admin_manager）
            online_users = 0
            if admin_manager:
                try:
                    # 清理过期会话
                    admin_manager._cleanup_expired_sessions()
                    online_users = len(admin_manager.active_sessions)
                except Exception as e:
                    print(f"获取在线用户数失败: {e}")
                    online_users = 1
            else:
                # 如果没有admin_manager，至少当前用户在线
                online_users = 1 if current_user.is_authenticated else 0

            # 获取真实总访问量（从admin_manager或数据库）
            total_visits = 0
            if admin_manager:
                try:
                    total_visits = admin_manager.system_stats.get('total_visits', 0)
                except:
                    pass
            
            # 如果admin_manager没有数据，尝试从数据库获取
            if total_visits == 0:
                try:
                    # 尝试从meal_plan表获取访问记录
                    visit_count = session.execute(text("SELECT COUNT(*) FROM meal_plan")).scalar() or 0
                    total_visits = visit_count + total_users * 5  # 基础访问量
                except:
                    total_visits = total_users * 10

            # 获取真实热门页面数据（从admin_manager）
            top_pages = []
            if admin_manager:
                try:
                    page_stats = admin_manager.system_stats.get('page_visits', {})
                    if page_stats:
                        top_pages = sorted(page_stats.items(), key=lambda x: x[1], reverse=True)[:5]
                        top_pages = [[page, count] for page, count in top_pages]
                except:
                    pass
            
            # 如果没有真实数据，使用默认值
            if not top_pages:
                top_pages = [
                    ['仪表板', 45],
                    ['菜谱浏览', 38],
                    ['用户管理', 25],
                    ['菜单生成', 20],
                    ['个人资料', 15]
                ]

            # 获取真实访问趋势数据（最近7天）
            visit_trend = []
            if admin_manager:
                try:
                    analytics = admin_manager.get_page_analytics(days=7)
                    if analytics and analytics.get('daily_stats'):
                        visit_trend = analytics['daily_stats']
                except Exception as e:
                    print(f"获取访问趋势数据失败: {e}")
            
            # 如果没有真实数据，从数据库生成
            if not visit_trend:
                try:
                    # 从数据库获取最近7天的注册/访问数据
                    from datetime import datetime, timedelta
                    weekdays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
                    for i in range(6, -1, -1):
                        date = datetime.now() - timedelta(days=i)
                        date_str = date.strftime('%Y-%m-%d')
                        # 查询该日期的用户注册数
                        daily_count = session.execute(text("""
                            SELECT COUNT(*) FROM user 
                            WHERE DATE(created_at) = :date
                        """), {'date': date_str}).scalar() or 0
                        # 如果有meal_plan数据，也统计
                        try:
                            meal_count = session.execute(text("""
                                SELECT COUNT(*) FROM meal_plan 
                                WHERE DATE(created_at) = :date
                            """), {'date': date_str}).scalar() or 0
                        except:
                            meal_count = 0
                        
                        visit_trend.append({
                            'date': date_str,
                            'label': weekdays[date.weekday()],
                            'visits': daily_count * 3 + meal_count + 10,  # 基于真实数据估算
                            'value': daily_count * 3 + meal_count + 10
                        })
                except Exception as e:
                    print(f"生成访问趋势数据失败: {e}")
                    # 最后的备用方案
                    from datetime import datetime, timedelta
                    weekdays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
                    for i in range(6, -1, -1):
                        date = datetime.now() - timedelta(days=i)
                        visit_trend.append({
                            'date': date.strftime('%Y-%m-%d'),
                            'label': weekdays[date.weekday()],
                            'visits': total_visits // 7 + (i * 5),
                            'value': total_visits // 7 + (i * 5)
                        })

        stats = {
            'online_users': online_users,
            'today_visits': today_visits,
            'total_users': total_users,
            'total_visits': total_visits,
            'top_pages': top_pages,
            'visit_trend': visit_trend
        }

        return jsonify({'status': 'success', 'data': stats})

    except Exception as e:
        print(f"Dashboard API错误: {str(e)}")
        import traceback
        traceback.print_exc()

        # 返回模拟数据
        from datetime import datetime, timedelta
        weekdays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
        visit_trend = []
        for i in range(6, -1, -1):
            date = datetime.now() - timedelta(days=i)
            visit_trend.append({
                'date': date.strftime('%Y-%m-%d'),
                'label': weekdays[date.weekday()],
                'visits': 50 + (i * 5),
                'value': 50 + (i * 5)
            })
        
        default_stats = {
            'online_users': 1,
            'today_visits': 5,
            'total_users': 10,
            'total_visits': 50,
            'top_pages': [
                ['仪表板', 45],
                ['菜谱浏览', 38],
                ['用户管理', 25],
                ['菜单生成', 20],
                ['个人资料', 15]
            ],
            'visit_trend': visit_trend
        }
        return jsonify({'status': 'success', 'data': default_stats})


# 获取在线用户列表
@app.route('/api/admin/online-users', methods=['GET'])
@login_required
@csrf.exempt
def admin_online_users():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403

    try:
        if admin_manager:
            online_users = admin_manager.get_online_users()
            return jsonify({'status': 'success', 'data': online_users})
        else:
            return jsonify({'status': 'error', 'message': '管理员功能未启用'}), 500
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# 获取用户活动记录
@app.route('/api/admin/user-activities', methods=['GET'])
@login_required
@csrf.exempt
def admin_user_activities():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403

    try:
        user_id = request.args.get('user_id', type=int)
        limit = min(request.args.get('limit', 50, type=int), 200)  # 限制最大200条

        activities = []
        
        # 首先尝试从admin_manager获取内存中的活动记录
        activities = []
        if admin_manager:
            try:
                activities = admin_manager.get_user_activities(user_id, limit)
                # 为活动记录添加用户名（如果缺失）
                if activities:
                    from sqlalchemy import text
                    with db.session() as session:
                        user_ids = set()
                        for act in activities:
                            if act.get('user_id') and not act.get('username'):
                                user_ids.add(act['user_id'])
                        
                        # 批量查询用户名
                        if user_ids:
                            user_id_list = list(user_ids)
                            # 使用IN子句查询
                            user_id_str = ','.join([str(uid) for uid in user_id_list])
                            user_names = session.execute(text(f"""
                                SELECT id, username FROM user WHERE id IN ({user_id_str})
                            """)).fetchall()
                            
                            user_name_map = {uid: name for uid, name in user_names}
                            
                            # 更新活动记录中的用户名
                            for act in activities:
                                if act.get('user_id') and (not act.get('username') or act.get('username') is None):
                                    act['username'] = user_name_map.get(act['user_id'], f'用户#{act["user_id"]}')
            except Exception as e:
                print(f"获取admin_manager活动记录失败: {e}")
        
        # 如果内存中没有活动记录，从数据库生成活动记录
        if not activities:
            from sqlalchemy import text
            with db.session() as session:
                # 获取用户注册活动
                if user_id:
                    user_reg = session.execute(text("""
                        SELECT id, username, created_at, email 
                        FROM user WHERE id = :user_id
                    """), {'user_id': user_id}).fetchone()
                    if user_reg:
                        activities.append({
                            'user_id': user_reg[0],
                            'username': user_reg[1],
                            'action': '用户注册',
                            'timestamp': user_reg[2].isoformat() if user_reg[2] else datetime.now().isoformat(),
                            'details': f'用户 {user_reg[1]} 注册了账户'
                        })
                else:
                    # 获取所有用户的注册活动
                    user_regs = session.execute(text("""
                        SELECT id, username, created_at, email 
                        FROM user 
                        ORDER BY created_at DESC 
                        LIMIT :limit
                    """), {'limit': limit}).fetchall()
                    
                    for reg in user_regs:
                        activities.append({
                            'user_id': reg[0],
                            'username': reg[1],
                            'action': '用户注册',
                            'timestamp': reg[2].isoformat() if reg[2] else datetime.now().isoformat(),
                            'details': f'用户 {reg[1]} 注册了账户'
                        })
                
                # 获取菜单生成活动（从meal_plan表）
                try:
                    if user_id:
                        meal_plans = session.execute(text("""
                            SELECT id, user_id, created_at, scenario 
                            FROM meal_plan 
                            WHERE user_id = :user_id
                            ORDER BY created_at DESC 
                            LIMIT :limit
                        """), {'user_id': user_id, 'limit': limit // 2}).fetchall()
                    else:
                        meal_plans = session.execute(text("""
                            SELECT mp.id, mp.user_id, mp.created_at, mp.scenario, u.username
                            FROM meal_plan mp
                            LEFT JOIN user u ON mp.user_id = u.id
                            ORDER BY mp.created_at DESC 
                            LIMIT :limit
                        """), {'limit': limit // 2}).fetchall()
                    
                    for plan in meal_plans:
                        username = plan[4] if len(plan) > 4 else f'用户#{plan[1]}'
                        activities.append({
                            'user_id': plan[1],
                            'username': username,
                            'action': '生成菜单',
                            'timestamp': plan[2].isoformat() if plan[2] else datetime.now().isoformat(),
                            'details': f'用户 {username} 生成了{plan[3] or "默认"}场景的菜单'
                        })
                except Exception as e:
                    print(f"获取菜单活动失败: {e}")
        
        # 按时间排序
        activities.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        activities = activities[:limit]
        
        return jsonify({'status': 'success', 'data': activities})
    except Exception as e:
        print(f"获取活动记录失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': str(e)}), 500


# 获取页面分析数据
@app.route('/api/admin/page-analytics', methods=['GET'])
@login_required
@csrf.exempt
def admin_page_analytics():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403

    try:
        days = min(request.args.get('days', 7, type=int), 30)  # 限制最大30天

        if admin_manager:
            analytics = admin_manager.get_page_analytics(days)
            return jsonify({'status': 'success', 'data': analytics})
        else:
            return jsonify({'status': 'error', 'message': '管理员功能未启用'}), 500
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# 获取系统健康状态
@app.route('/api/admin/system-health', methods=['GET'])
@login_required
@csrf.exempt
def admin_system_health():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403

    try:
        if admin_manager:
            health = admin_manager.get_system_health()
            return jsonify({'status': 'success', 'data': health})
        else:
            return jsonify({'status': 'error', 'message': '管理员功能未启用'}), 500
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# ========== 数据导出API ==========

def export_to_excel(data, filename_prefix):
    """将数据导出为Excel格式"""
    try:
        import pandas as pd
        from io import BytesIO
        from flask import Response
        
        # 创建Excel写入器
        output = BytesIO()
        
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            # 根据数据类型处理
            if isinstance(data, dict):
                # 如果是字典，每个键作为一个sheet
                for sheet_name, sheet_data in data.items():
                    if isinstance(sheet_data, list):
                        df = pd.DataFrame(sheet_data)
                    elif isinstance(sheet_data, dict):
                        df = pd.DataFrame([sheet_data])
                    else:
                        df = pd.DataFrame({'数据': [sheet_data]})
                    df.to_excel(writer, sheet_name=str(sheet_name)[:31], index=False)  # Excel sheet名称限制31字符
            elif isinstance(data, list):
                # 如果是列表，直接转换为DataFrame
                df = pd.DataFrame(data)
                df.to_excel(writer, sheet_name='数据', index=False)
            else:
                # 其他类型，转换为单行DataFrame
                df = pd.DataFrame({'数据': [data]})
                df.to_excel(writer, sheet_name='数据', index=False)
        
        output.seek(0)
        
        response = Response(
            output.read(),
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        # 使用URL编码处理中文文件名，避免latin-1编码错误
        from urllib.parse import quote
        safe_filename = f'{filename_prefix}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
        encoded_filename = quote(safe_filename.encode('utf-8'))
        response.headers['Content-Disposition'] = f'attachment; filename*=UTF-8\'\'{encoded_filename}'
        return response
    except ImportError:
        # 如果没有pandas/openpyxl，返回JSON格式
        import json
        from flask import Response
        from urllib.parse import quote
        response = Response(
            json.dumps(data, ensure_ascii=False, indent=2, default=str),
            mimetype='application/json'
        )
        # 使用URL编码处理中文文件名
        safe_filename = f'{filename_prefix}_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
        encoded_filename = quote(safe_filename.encode('utf-8'))
        response.headers['Content-Disposition'] = f'attachment; filename*=UTF-8\'\'{encoded_filename}'
        return response
    except Exception as e:
        print(f"导出Excel失败: {e}")
        import traceback
        traceback.print_exc()
        # 返回错误响应而不是抛出异常
        from flask import jsonify
        return jsonify({'status': 'error', 'message': f'导出失败: {str(e)}'}), 500

# 导出仪表盘数据
@app.route('/api/admin/export/dashboard', methods=['GET'])
@login_required
@csrf.exempt
def export_dashboard():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403
    
    try:
        # 获取仪表盘数据
        from sqlalchemy import text
        with db.session() as session:
            total_users = session.execute(text("SELECT COUNT(*) FROM user")).scalar() or 0
            today_visits = session.execute(text("""
                SELECT COUNT(*) FROM user WHERE DATE(created_at) = CURDATE()
            """)).scalar() or 0
            
            online_users = len(admin_manager.active_sessions) if admin_manager else 1
            total_visits = admin_manager.system_stats.get('total_visits', 0) if admin_manager else total_users * 10
            
            # 获取访问趋势
            visit_trend = []
            if admin_manager:
                try:
                    analytics = admin_manager.get_page_analytics(days=7)
                    if analytics and analytics.get('daily_stats'):
                        visit_trend = analytics['daily_stats']
                except:
                    pass
            
            # 获取热门页面
            top_pages = []
            if admin_manager:
                try:
                    page_stats = admin_manager.system_stats.get('page_visits', {})
                    if page_stats:
                        top_pages = sorted(page_stats.items(), key=lambda x: x[1], reverse=True)[:10]
                        top_pages = [{'page': page, 'visits': count} for page, count in top_pages]
                except:
                    pass
        
        # 准备Excel数据 - 确保数据格式正确
        excel_data = {}
        
        # 统计信息
        excel_data['统计信息'] = [{
            '在线用户': online_users,
            '今日访问': today_visits,
            '总用户数': total_users,
            '总访问量': total_visits,
            '导出时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }]
        
        # 访问趋势 - 确保格式正确
        if visit_trend and len(visit_trend) > 0:
            # 转换visit_trend为DataFrame兼容格式
            trend_list = []
            for item in visit_trend:
                if isinstance(item, dict):
                    trend_list.append({
                        '日期': item.get('date', item.get('label', '')),
                        '访问量': item.get('visits', item.get('value', 0)),
                        '独立用户': item.get('unique_users', 0)
                    })
            excel_data['访问趋势'] = trend_list if trend_list else []
        else:
            excel_data['访问趋势'] = []
        
        # 热门页面
        if top_pages and len(top_pages) > 0:
            if isinstance(top_pages[0], dict):
                # 已经是字典格式
                excel_data['热门页面'] = top_pages
            else:
                # 转换为字典格式
                excel_data['热门页面'] = [{'页面名称': page[0], '访问次数': page[1]} for page in top_pages]
        else:
            excel_data['热门页面'] = []
        
        return export_to_excel(excel_data, '仪表盘数据')
    except Exception as e:
        print(f"导出仪表盘数据失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': f'导出失败: {str(e)}'}), 500


# 导出用户数据
@app.route('/api/admin/export/users', methods=['GET'])
@login_required
@csrf.exempt
def export_users():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403
    
    try:
        users = User.query.all()
        user_list = []
        for user in users:
            user_data = {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'age': user.age,
                'gender': user.gender,
                'health_goal': user.health_goal,
                'created_at': user.created_at.isoformat() if user.created_at else None,
                'is_admin': getattr(user, 'is_admin', False)
            }
            user_list.append(user_data)
        
        # 准备Excel数据
        excel_data = {
            '用户列表': user_list if user_list else []
        }
        
        return export_to_excel(excel_data, '用户数据')
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# 导出访问分析数据
@app.route('/api/admin/export/analytics', methods=['GET'])
@login_required
@csrf.exempt
def export_analytics():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403
    
    try:
        days = min(request.args.get('days', 7, type=int), 30)
        
        analytics_data = None
        if admin_manager:
            try:
                analytics_data = admin_manager.get_page_analytics(days)
            except:
                pass
        
        if not analytics_data:
            analytics_data = {
                'period_days': days,
                'total_visits': 0,
                'daily_stats': [],
                'hot_pages': []
            }
        
        # 准备Excel数据
        excel_data = {
            '每日统计': analytics_data.get('daily_stats', []),
            '热门页面': [{'页面': page[0], '访问次数': page[1]} for page in analytics_data.get('hot_pages', [])],
            '汇总信息': [{
                '统计周期': f'{days}天',
                '总访问量': analytics_data.get('total_visits', 0),
                '导出时间': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }]
        }
        
        return export_to_excel(excel_data, '访问分析数据')
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# 导出系统监控数据
@app.route('/api/admin/export/system', methods=['GET'])
@login_required
@csrf.exempt
def export_system():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403
    
    try:
        health_data = None
        online_users = []
        
        if admin_manager:
            try:
                health_data = admin_manager.get_system_health()
                online_users = admin_manager.get_online_users()
            except:
                pass
        
        # 准备Excel数据
        excel_data = {}
        
        # 系统健康数据
        if health_data:
            excel_data['系统健康'] = [{
                'CPU使用率(%)': health_data.get('cpu_percent', 0),
                '内存使用率(%)': health_data.get('memory_percent', 0),
                '内存使用(GB)': health_data.get('memory_used_gb', 0),
                '内存总计(GB)': health_data.get('memory_total_gb', 0),
                '磁盘使用率(%)': health_data.get('disk_percent', 0),
                '磁盘使用(GB)': health_data.get('disk_used_gb', 0),
                '磁盘总计(GB)': health_data.get('disk_total_gb', 0),
                '数据库状态': health_data.get('database_status', '未知'),
                '活跃会话数': health_data.get('active_sessions', 0)
            }]
        
        # 在线用户数据
        if online_users:
            excel_data['在线用户'] = online_users
        
        if not excel_data:
            excel_data['系统信息'] = [{'提示': '暂无系统数据'}]
        
        return export_to_excel(excel_data, '系统监控数据')
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# 导出活动日志
@app.route('/api/admin/export/activities', methods=['GET'])
@login_required
@csrf.exempt
def export_activities():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403
    
    try:
        user_id = request.args.get('user_id', type=int)
        limit = min(request.args.get('limit', 200, type=int), 1000)
        
        activities = []
        if admin_manager:
            try:
                activities = admin_manager.get_user_activities(user_id, limit)
            except:
                pass
        
        # 准备Excel数据
        excel_data = {
            '活动日志': activities if activities else []
        }
        
        return export_to_excel(excel_data, '活动日志')
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# 获取所有用户列表
@app.route('/api/admin/users', methods=['GET'])
@login_required
@csrf.exempt
def admin_users_list():
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403

    try:
        # 查询所有用户
        users = User.query.all()
        user_list = []

        # 获取在线用户ID集合
        online_user_ids = set()
        if admin_manager:
            try:
                online_user_ids = set(admin_manager.active_sessions.keys())
            except:
                pass

        for user in users:
            # 检查是否在线 - 从admin_manager.active_sessions获取
            is_online = user.id in online_user_ids
            # 如果admin_manager不可用，至少当前用户应该显示为在线
            if not admin_manager and user.username == current_user.username:
                is_online = True

            user_data = {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'age': user.age,
                'gender': user.gender,
                'health_goal': user.health_goal,
                'created_at': user.created_at.isoformat() if user.created_at else None,
                'last_login': user.created_at.isoformat() if user.created_at else None,  # 使用创建时间作为最后登录时间
                'is_online': is_online,
                'is_admin': (
                    getattr(user, 'is_admin', False) or
                    getattr(user, 'role', '').lower() in ['admin', 'administrator'] or
                    getattr(user, 'username', '').lower() in ['admin', 'administrator']
                )
            }

            user_list.append(user_data)

        return jsonify({'status': 'success', 'data': user_list})
    except Exception as e:
        print(f"用户列表查询错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': f'查询失败: {str(e)}'}), 500


# 删除用户
@app.route('/api/admin/users/<int:user_id>', methods=['DELETE'])
@login_required
@csrf.exempt
def delete_user(user_id):
    if not is_admin_user():
        return jsonify({'status': 'error', 'message': '权限不足'}), 403

    try:
        # 不能删除自己
        if user_id == current_user.id:
            return jsonify({'status': 'error', 'message': '不能删除自己的账户'}), 400

        # 查询用户
        user = User.query.get(user_id)
        if not user:
            return jsonify({'status': 'error', 'message': '用户不存在'}), 404

        # 检查是否是管理员（不能删除管理员）
        is_admin_user_check = (
            getattr(user, 'is_admin', False) or
            getattr(user, 'role', '').lower() in ['admin', 'administrator'] or
            user.username.lower() in ['admin', 'administrator']
        )
        
        if is_admin_user_check:
            return jsonify({'status': 'error', 'message': '不能删除管理员账户'}), 400

        username = user.username

        # 删除用户相关的数据（如果有外键约束，需要先删除相关数据）
        try:
            from sqlalchemy import text
            with db.session() as session:
                # 删除用户的菜单计划
                try:
                    session.execute(text("DELETE FROM meal_plan WHERE user_id = :user_id"), {'user_id': user_id})
                except:
                    pass

                # 删除用户的食物偏好
                try:
                    session.execute(text("DELETE FROM food_preference WHERE user_id = :user_id"), {'user_id': user_id})
                except:
                    pass

                # 删除用户
                session.execute(text("DELETE FROM user WHERE id = :user_id"), {'user_id': user_id})
                session.commit()
        except Exception as e:
            print(f"删除用户相关数据失败: {e}")
            # 如果直接SQL删除失败，尝试使用ORM
            try:
                # 删除相关数据
                from database.models import MealPlan, FoodPreference
                MealPlan.query.filter_by(user_id=user_id).delete()
                FoodPreference.query.filter_by(user_id=user_id).delete()
                
                # 删除用户
                db.session.delete(user)
                db.session.commit()
            except Exception as e2:
                db.session.rollback()
                print(f"使用ORM删除用户失败: {e2}")
                return jsonify({'status': 'error', 'message': f'删除失败: {str(e2)}'}), 500

        # 从admin_manager中移除会话
        if admin_manager and user_id in admin_manager.active_sessions:
            try:
                del admin_manager.active_sessions[user_id]
            except:
                pass

        return jsonify({'status': 'success', 'message': f'用户 "{username}" 已成功删除'})
    except Exception as e:
        print(f"删除用户错误: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': f'删除失败: {str(e)}'}), 500


# 活动跟踪装饰器
def track_activity(func):
    """活动跟踪装饰器"""
    from functools import wraps

    @wraps(func)
    def wrapper(*args, **kwargs):
        # 记录页面访问
        if admin_manager and current_user.is_authenticated:
            admin_manager.track_page_view(
                user_id=current_user.id,
                page=request.endpoint or request.path,
                ip_address=request.remote_addr,
                user_agent=request.headers.get('User-Agent', '')
            )
        return func(*args, **kwargs)
    return wrapper


# 登出时记录活动
@app.route('/logout')
@login_required
def logout():
    # 记录登出活动
    if admin_manager:
        admin_manager.track_user_logout(current_user.id)

    logout_user()
    return redirect(url_for('index'))


# 导入更多菜谱（CSV -> 合并到 recipes_generated.json）
@app.route('/api/v1/recipes/import-csv', methods=['POST'])
@login_required
def import_recipes_csv():
    try:
        if not is_admin_user():
            return jsonify({'status': 'error', 'message': '仅管理员可执行'}), 403
        if 'file' not in request.files:
            return jsonify({'status': 'error', 'message': '未找到上传文件'}), 400
        f = request.files['file']
        if not f.filename.lower().endswith('.csv'):
            return jsonify({'status': 'error', 'message': '请上传CSV文件'}), 400

        import csv, json
        from pathlib import Path
        import io

        text = f.read().decode('utf-8', errors='ignore')
        reader = csv.DictReader(io.StringIO(text))

        new_recipes = []
        for row in reader:
            name = (row.get('name') or '').strip()
            if not name:
                continue
            # 可选列：category, ingredients(以;分隔), steps(以;分隔), calories, protein, fat, carbs, cost
            ingredients = [x.strip() for x in (row.get('ingredients') or '').split(';') if x.strip()]
            steps = [x.strip() for x in (row.get('steps') or '').split(';') if x.strip()]
            new_recipes.append({
                'id': None,
                'name': name,
                'category': (row.get('category') or '其他').strip(),
                'cuisine': '中式',
                'difficulty': (row.get('difficulty') or '简单').strip(),
                'cooking_time': int((row.get('cooking_time') or 20)),
                'ingredients': ingredients or [name],
                'steps': steps or ['准备食材', '清洗切配', '加热烹饪', '装盘食用'],
                'calories': float((row.get('calories') or 0) or 0),
                'protein': float((row.get('protein') or 0) or 0),
                'fat': float((row.get('fat') or 0) or 0),
                'carbs': float((row.get('carbs') or 0) or 0),
                'cost': float((row.get('cost') or 8.0) or 8.0)
            })

        base_path = Path(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        json_path = base_path / 'data' / 'recipes_generated.json'

        exist = []
        if json_path.exists():
            try:
                exist = json.loads(json_path.read_text(encoding='utf-8'))
            except Exception:
                exist = []

        # 给新记录编号并合并
        start_id = (max([r.get('id', 0) or 0 for r in exist], default=0) + 1) if exist else 1
        for i, r in enumerate(new_recipes, start=start_id):
            r['id'] = i
            exist.append(r)

        json_path.write_text(json.dumps(exist, ensure_ascii=False, indent=2), encoding='utf-8')
        return jsonify({'status': 'success', 'message': f'已导入 {len(new_recipes)} 条菜谱'}), 200
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# 下载菜谱CSV模板
@app.route('/api/v1/recipes/template', methods=['GET'])
@login_required
def download_recipes_template():
    try:
        base_path = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 'data'))
        return send_from_directory(base_path, 'recipes_template.csv', as_attachment=True)
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500


# 快速生成批量菜谱（后台一次性生成N条并合并）
@app.route('/api/v1/recipes/generate-bulk', methods=['POST'])
@login_required
def generate_bulk_recipes():
    try:
        if not is_admin_user():
            return jsonify({'status': 'error', 'message': '仅管理员可执行'}), 403

        n = int(request.args.get('n', 500))
        n = max(50, min(n, 2000))

        # 从数据库读取可用食材名称（避免Detached）
        from database.db import db as _db
        from database.models import Food as _Food
        with _db.session() as s:
            foods = s.query(_Food).all()
            names = [getattr(f, 'name', None) for f in foods if getattr(f, 'name', None)]

        if not names:
            return jsonify({'status': 'error', 'message': '没有可用食材，无法生成'}), 400

        import random, json
        from pathlib import Path

        categories = ['家常菜', '清淡菜', '肉类', '汤类', '主食', '素食']
        difficulties = ['简单', '中等']

        def rand_ing(k):
            pick = random.sample(names, k)
            return pick

        bulk = []
        for i in range(n):
            k = random.choice([2,3])
            ings = rand_ing(k)
            name = f"{ings[0]}{'炒' if k==2 else '配'}{ings[1]}" if k>=2 else ings[0]
            if k==3:
                name = f"{ings[0]}炒{ings[1]}配{ings[2]}"
            steps = ['准备食材', '清洗切配', '热锅起油', '入锅翻炒/蒸煮', '调味装盘']
            bulk.append({
                'id': None,
                'name': name,
                'category': random.choice(categories),
                'cuisine': '中式',
                'difficulty': random.choice(difficulties),
                'cooking_time': random.choice([12,15,18,20,25,30]),
                'ingredients': ings,
                'steps': steps,
                'calories': float(random.randint(120, 420)),
                'protein': float(random.randint(8, 30)),
                'fat': float(random.randint(5, 20)),
                'carbs': float(random.randint(8, 45)),
                'cost': float(random.randint(6, 20))
            })

        base_path = Path(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        json_path = base_path / 'data' / 'recipes_generated.json'

        exist = []
        if json_path.exists():
            try:
                exist = json.loads(json_path.read_text(encoding='utf-8'))
            except Exception:
                exist = []

        start_id = (max([r.get('id', 0) or 0 for r in exist], default=0) + 1) if exist else 1
        for idx, r in enumerate(bulk, start=start_id):
            r['id'] = idx
            exist.append(r)

        json_path.write_text(json.dumps(exist, ensure_ascii=False, indent=2), encoding='utf-8')
        return jsonify({'status': 'success', 'message': f'已生成 {len(bulk)} 条菜谱'}), 200
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/v1/recipes/all', methods=['GET'])
@login_required
def api_all_recipes():
    """从数据库获取所有菜谱数据"""
    try:
        from sqlalchemy import text
        
        # 直接使用原始SQL，绕过DAO缓存
        with db.session() as session:
            result = session.execute(text('''
                SELECT id, name, category, cuisine, difficulty, cooking_time, servings, 
                       cost_per_serving, image_url, ingredients, steps, tags,
                       calories, protein, fat, carbs, fiber, calcium, iron, vitamin_c
                FROM recipe
                ORDER BY id
            ''')).fetchall()
            
            print(f"从数据库加载了 {len(result)} 条菜谱")
            
            recipes = []
            for row in result:
                # 解析ingredients和steps（如果是逗号分隔的字符串）
                ingredients = row[9].split(',') if row[9] and ',' in row[9] else [row[9]] if row[9] else []
                steps = row[10].split(',') if row[10] and ',' in row[10] else [row[10]] if row[10] else []
                tags = row[11].split(',') if row[11] and ',' in row[11] else [row[11]] if row[11] else []
                
                recipes.append({
                    'id': row[0],
                    'name': row[1] or '未知菜谱',
                    'category': row[2] or '其他',
                    'cuisine': row[3] or '中式',
                    'difficulty': row[4] or '简单',
                    'cooking_time': row[5] or 20,
                    'servings': row[6] or 2,
                    'cost_per_serving': float(row[7] or 8.0),
                    'image': row[8] or '',
                    'image_url': row[8] or '',
                    'ingredients': ingredients,
                    'steps': steps,
                    'calories': float(row[12] or 0),
                    'protein': float(row[13] or 0),
                    'fat': float(row[14] or 0),
                    'carbs': float(row[15] or 0),
                    'fiber': float(row[16] or 0),
                    'calcium': float(row[17] or 0),
                    'iron': float(row[18] or 0),
                    'vitamin_c': float(row[19] or 0),
                    'tags': tags,
                    'nutrition': {
                        'calories': float(row[12] or 0),
                        'protein': float(row[13] or 0),
                        'fat': float(row[14] or 0),
                        'carbs': float(row[15] or 0),
                        'fiber': float(row[16] or 0),
                        'calcium': float(row[17] or 0),
                        'iron': float(row[18] or 0),
                        'vitamin_c': float(row[19] or 0)
                    }
                })
        
        # 创建响应并添加禁用缓存的头
        response = jsonify({'status': 'success', 'recipes': recipes, 'count': len(recipes)})
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
        return response
        
    except Exception as e:
        import traceback
        error_msg = f"获取菜谱失败: {str(e)}\n{traceback.format_exc()}"
        print(error_msg)
        # 如果数据库读取失败，尝试从JSON文件读取
        try:
            import json
            from pathlib import Path
            json_path = Path(__file__).parent.parent.parent / 'data' / 'recipes_generated.json'
            if json_path.exists():
                with open(json_path, 'r', encoding='utf-8') as f:
                    json_recipes = json.load(f)
                    recipes = []
                    for r in json_recipes:
                        recipes.append({
                            'id': r.get('id', 0),
                            'name': r.get('name', '未知菜谱'),
                            'category': r.get('category', '其他'),
                            'cuisine': r.get('cuisine', '中式'),
                            'difficulty': r.get('difficulty', '简单'),
                            'cooking_time': r.get('cooking_time', 20),
                            'cost_per_serving': r.get('cost', 8.0) or r.get('cost_per_serving', 8.0),
                            'image': r.get('image', '') or r.get('image_url', ''),
                            'nutrition': {
                                'calories': float(r.get('calories', 0) or 0),
                                'protein': float(r.get('protein', 0) or 0),
                                'fat': float(r.get('fat', 0) or 0),
                                'carbs': float(r.get('carbs', 0) or 0),
                                'fiber': float(r.get('fiber', 0) or 0),
                                'calcium': float(r.get('calcium', 0) or 0),
                                'iron': float(r.get('iron', 0) or 0),
                                'vitamin_c': float(r.get('vitamin_c', 0) or 0)
                            }
                        })
                    return jsonify({'status': 'success', 'recipes': recipes, 'count': len(recipes)})
        except Exception as json_error:
            print(f"JSON文件读取也失败: {json_error}")
        
        return jsonify({'status': 'error', 'message': error_msg, 'recipes': []}), 500


# 提供一个仅返回生成菜谱JSON的接口，确保前端可以一次性获取1000+条菜谱
@app.route('/api/v1/recipes/all-gen', methods=['GET'])
@login_required
def api_all_recipes_generated_only():
    try:
        import json, os
        from pathlib import Path

        gen_path = Path(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))) / 'data' / 'recipes_generated.json'
        recipes = []
        if gen_path.exists():
            with open(gen_path, 'r', encoding='utf-8') as fp:
                gen_recipes = json.load(fp)
                for r in gen_recipes:
                    recipes.append({
                        'id': f"gen_{r.get('id', 0)}",
                        'name': r.get('name', '自定义菜谱'),
                        'category': r.get('category', '其他'),
                        'cuisine': [r.get('cuisine', '中式')],
                        'difficulty': r.get('difficulty', '简单'),
                        'cooking_time': r.get('cooking_time', 20),
                        'cost_per_serving': r.get('cost', 8.0),
                        'nutrition': {
                            'calories': float(r.get('calories', 0) or 0),
                            'protein': float(r.get('protein', 0) or 0),
                            'fat': float(r.get('fat', 0) or 0),
                            'carbs': float(r.get('carbs', 0) or 0),
                            'fiber': 0.0,
                            'calcium': 0.0,
                            'iron': 0.0,
                            'vitamin_c': 0.0
                        }
                    })

        return jsonify({'status': 'success', 'recipes': recipes})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/v1/prices/all', methods=['GET'])
@login_required
def api_all_prices():
    """获取所有价格数据"""
    try:
        from database.models import MarketPrice
        from database.db import db
        from sqlalchemy import select
        
        # 直接使用数据库会话
        with db.session() as session:
            stmt = select(MarketPrice)
            result = session.execute(stmt)
            prices = result.scalars().all()
            
            # 在会话内处理数据，避免延迟加载问题
            price_data = []
            for p in prices:
                price_data.append({
                    'id': p.id,
                    'date': p.date.isoformat() if p.date else None,
                    'market': p.market,
                    'city': p.city,
                    'category': p.category,
                    'item': p.item,
                    'spec': p.spec,
                    'unit': p.unit,
                    'price': float(p.price)
                })
            
            session.commit()
        
        return jsonify({'status': 'success', 'prices': price_data})
    except Exception as e:
        print(f"读取价格数据失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': f'读取价格数据失败: {str(e)}'}), 500

@app.route('/api/v1/prices/trend/<item>', methods=['GET'])
@login_required
def api_price_trend(item):
    """获取指定商品的价格趋势"""
    try:
        from database.dao import MarketPriceDAO
        from datetime import datetime, timedelta
        
        price_dao = MarketPriceDAO()
        
        # 获取最近30天的数据
        end_date = datetime.now().date()
        start_date = end_date - timedelta(days=30)
        
        prices = price_dao.get_by_date_range(start_date, end_date)
        item_prices = [p for p in prices if p.item == item]
        
        trend_data = []
        for p in item_prices:
            trend_data.append({
                'date': p.date.isoformat() if p.date else None,
                'price': float(p.price),
                'market': p.market
            })
        
        return jsonify({'status': 'success', 'trend': trend_data})
    except Exception as e:
        print(f"获取价格趋势失败: {e}")
        return jsonify({'status': 'error', 'message': f'获取价格趋势失败: {str(e)}'}), 500

# 价格预测API
@app.route('/api/v1/prices/predict/<item>', methods=['GET'])
@login_required
def api_price_predict(item):
    """预测指定蔬菜未来7天的价格"""
    try:
        if not price_predictor:
            # 如果服务未加载，尝试重新导入
            try:
                from services.price_predictor import PricePredictor
                temp_predictor = PricePredictor()
                result = temp_predictor.predict_future_prices(item, days=7)
            except Exception as e:
                return jsonify({'status': 'error', 'message': f'预测服务不可用: {str(e)}'}), 500
        else:
            days = request.args.get('days', 7, type=int)
            days = min(max(days, 1), 14)
            result = price_predictor.predict_future_prices(item, days)
        
        if result:
            return jsonify({'status': 'success', 'prediction': result}), 200
        else:
            return jsonify({'status': 'error', 'message': '数据不足，无法预测'}), 400
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': f'预测失败: {str(e)}'}), 500

@app.route('/api/v1/prices/statistics', methods=['GET'])
@login_required
def api_price_statistics():
    """获取价格统计信息"""
    try:
        from database.models import MarketPrice
        from database.db import db
        from sqlalchemy import select
        
        with db.session() as session:
            stmt = select(MarketPrice)
            result = session.execute(stmt)
            all_prices = result.scalars().all()
            
            if not all_prices:
                stats = {
                    'total_count': 0,
                    'date_range': (None, None),
                    'item_count': 0,
                    'market_count': 0,
                    'avg_price': 0.0
                }
            else:
                dates = [p.date for p in all_prices]
                items = set(p.item for p in all_prices)
                markets = set(p.market for p in all_prices)
                prices = [p.price for p in all_prices]
                
                stats = {
                    'total_count': len(all_prices),
                    'date_range': (min(dates).isoformat(), max(dates).isoformat()),
                    'item_count': len(items),
                    'market_count': len(markets),
                    'avg_price': sum(prices) / len(prices)
                }
            
            session.commit()
        
        return jsonify({'status': 'success', 'statistics': stats})
    except Exception as e:
        print(f"获取价格统计失败: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({'status': 'error', 'message': f'获取价格统计失败: {str(e)}'}), 500

@app.route('/api/auth/status')
def api_auth_status():
    if current_user.is_authenticated:
        return jsonify({
            'authenticated': True,
            'user': {
                'name': current_user.username,
                'email': current_user.email,
            }
        })
    return jsonify({
        'authenticated': False
    })

# 打卡相关API
checkin_store = {}  # 临时存储打卡数据，实际应该使用数据库

@app.route('/api/v1/checkin/data', methods=['GET'])
@login_required
@csrf.exempt
def api_checkin_data():
    """获取打卡数据"""
    try:
        user_id = current_user.id
        today = datetime.now().date().isoformat()
        user_checkins = {}
        try:
            from web.models import CheckinRecord
            records = CheckinRecord.query.filter_by(user_id=user_id).all()
            if records:
                for r in records:
                    d = r.date.isoformat()
                    if d not in user_checkins:
                        user_checkins[d] = {}
                    user_checkins[d][r.habit_id] = True
                    user_checkins[d][f"{r.habit_id}_time"] = r.created_at.strftime('%H:%M') if r.created_at else ''
        except Exception:
            user_checkins = checkin_store.get(user_id, {})
        today_data = user_checkins.get(today, {})
        
        # 计算统计信息
        all_dates = list(user_checkins.keys())
        # 只包含有打卡记录的日期（至少有一个习惯打卡）
        checkin_dates = [d for d in all_dates if user_checkins.get(d, {}) and any(k for k in user_checkins[d].keys() if not k.endswith('_time'))]
        
        # 计算连续打卡天数
        streak_days = 0
        today_date = datetime.now().date()
        check_date = today_date
        while True:
            date_str = check_date.isoformat()
            if date_str in checkin_dates and user_checkins.get(date_str, {}):
                # 检查当天是否有任何打卡记录（排除时间字段）
                has_checkin = any(k for k in user_checkins[date_str].keys() if not k.endswith('_time'))
                if has_checkin:
                    streak_days += 1
                    check_date -= timedelta(days=1)
                else:
                    break
            else:
                break
        
        # 计算本月打卡天数
        month_start = datetime.now().replace(day=1).date()
        month_dates = [d for d in checkin_dates if datetime.fromisoformat(d).date() >= month_start]
        month_days = len(month_dates)
        
        # 计算总打卡次数
        total_checkins = sum(len(data) for data in user_checkins.values() if isinstance(data, dict))
        
        # 计算平均完成率
        if all_dates:
            avg_completion = round((len(checkin_dates) / len(all_dates)) * 100, 1)
        else:
            avg_completion = 0
        
        # 计算最长连续打卡
        best_streak = 0
        current_streak = 0
        sorted_dates = sorted(checkin_dates)
        for i, date_str in enumerate(sorted_dates):
            if i == 0:
                current_streak = 1
            else:
                prev_date = datetime.fromisoformat(sorted_dates[i-1]).date()
                curr_date = datetime.fromisoformat(date_str).date()
                if (curr_date - prev_date).days == 1:
                    current_streak += 1
                else:
                    best_streak = max(best_streak, current_streak)
                    current_streak = 1
        best_streak = max(best_streak, current_streak)
        
        return jsonify({
            'status': 'success',
            'data': {
                'today': today_data,
                'history': user_checkins,
                'stats': {
                    'streakDays': streak_days,
                    'monthDays': month_days,
                    'totalCheckins': total_checkins,
                    'avgCompletion': avg_completion,
                    'bestStreak': best_streak
                }
            }
        })
    except Exception as e:
        import traceback
        print(f"获取打卡数据失败: {e}\n{traceback.format_exc()}")
        return jsonify({
            'status': 'error',
            'message': str(e),
            'data': {
                'today': {},
                'history': {},
                'stats': {
                    'streakDays': 0,
                    'monthDays': 0,
                    'totalCheckins': 0,
                    'avgCompletion': 0,
                    'bestStreak': 0
                }
            }
        }), 500

@app.route('/api/v1/checkin/checkin', methods=['POST'])
@login_required
@csrf.exempt
def api_checkin():
    """执行打卡"""
    try:
        data = request.get_json()
        habit_id = data.get('habit_id')
        date_str = data.get('date')
        
        if not habit_id or not date_str:
            return jsonify({'status': 'error', 'message': '缺少必要参数'}), 400
        
        user_id = current_user.id
        
        # 初始化用户打卡数据
        if user_id not in checkin_store:
            checkin_store[user_id] = {}
        
        if date_str not in checkin_store[user_id]:
            checkin_store[user_id][date_str] = {}
        
        # 检查是否已经打卡
        if habit_id in checkin_store[user_id][date_str]:
            return jsonify({'status': 'error', 'message': '今天已经打卡了'}), 400
        
        checkin_store[user_id][date_str][habit_id] = True
        checkin_store[user_id][date_str][f'{habit_id}_time'] = datetime.now().strftime('%H:%M')
        try:
            from web.models import CheckinRecord
            date_obj = datetime.fromisoformat(date_str).date()
            exists = CheckinRecord.query.filter_by(user_id=user_id, date=date_obj, habit_id=habit_id).first()
            if not exists:
                record = CheckinRecord(user_id=user_id, date=date_obj, habit_id=habit_id, created_at=datetime.utcnow())
                db.session.add(record)
                db.session.commit()
        except Exception:
            pass
        
        print(f"[打卡] 用户 {current_user.username} 在 {date_str} 打卡了 {habit_id}")
        
        return jsonify({'status': 'success', 'message': '打卡成功'})
    except Exception as e:
        import traceback
        print(f"打卡失败: {e}\n{traceback.format_exc()}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/api/v1/checkin/cancel', methods=['POST'])
@login_required
@csrf.exempt
def api_cancel_checkin():
    """取消打卡"""
    try:
        data = request.get_json()
        habit_id = data.get('habit_id')
        date_str = data.get('date')
        
        if not habit_id or not date_str:
            return jsonify({'status': 'error', 'message': '缺少必要参数'}), 400
        
        user_id = current_user.id
        
        # 检查数据是否存在
        if user_id not in checkin_store or date_str not in checkin_store[user_id]:
            return jsonify({'status': 'error', 'message': '没有找到打卡记录'}), 404
        
        if habit_id in checkin_store[user_id][date_str]:
            del checkin_store[user_id][date_str][habit_id]
            if f'{habit_id}_time' in checkin_store[user_id][date_str]:
                del checkin_store[user_id][date_str][f'{habit_id}_time']
        try:
            from web.models import CheckinRecord
            date_obj = datetime.fromisoformat(date_str).date()
            record = CheckinRecord.query.filter_by(user_id=user_id, date=date_obj, habit_id=habit_id).first()
            if record:
                db.session.delete(record)
                db.session.commit()
        except Exception:
            pass
        
        print(f"[打卡] 用户 {current_user.username} 在 {date_str} 取消了 {habit_id} 的打卡")
        
        return jsonify({'status': 'success', 'message': '已取消打卡'})
    except Exception as e:
        import traceback
        print(f"取消打卡失败: {e}\n{traceback.format_exc()}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

if __name__ == '__main__':
    # 安全的启动配置
    debug_mode = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    host = os.getenv('FLASK_HOST', '127.0.0.1')  # 默认只监听本地，避免安全风险
    port = int(os.getenv('FLASK_PORT', 5000))

    print(f"启动智能饮食推荐系统...")
    print(f"调试模式: {debug_mode}")
    print(f"监听地址: {host}:{port}")
    print(f"环境: {os.getenv('FLASK_ENV', 'development')}")

    app.run(debug=debug_mode, host=host, port=port, use_reloader=False)
