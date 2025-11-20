"""
命令行工具模块
"""
import click
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any
import logging
from .service import DietRecommendationService
from .config import MODEL_DIR

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def load_json(file_path: str) -> Dict:
    """加载JSON文件"""
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)
        
def save_json(data: Dict, file_path: str) -> None:
    """保存JSON文件"""
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

@click.group()
def cli():
    """饮食推荐系统命令行工具"""
    pass

@cli.command()
def init_db():
    """初始化数据库"""
    try:
        service = DietRecommendationService()
        service.initialize_database()
        click.echo("数据库初始化成功")
    except Exception as e:
        click.echo(f"数据库初始化失败: {str(e)}", err=True)

@cli.command()
@click.argument('user_data_file', type=click.Path(exists=True))
def register_user(user_data_file):
    """
    注册新用户
    
    Args:
        user_data_file: 用户数据JSON文件路径
    """
    try:
        user_data = load_json(user_data_file)
        service = DietRecommendationService()
        result = service.register_user(user_data)
        click.echo(f"用户注册成功: {result}")
    except Exception as e:
        click.echo(f"用户注册失败: {str(e)}", err=True)

@cli.command()
@click.argument('user_id', type=int)
@click.argument('profile_data_file', type=click.Path(exists=True))
def update_profile(user_id, profile_data_file):
    """
    更新用户档案
    
    Args:
        user_id: 用户ID
        profile_data_file: 档案数据JSON文件路径
    """
    try:
        profile_data = load_json(profile_data_file)
        service = DietRecommendationService()
        result = service.update_user_profile(user_id, profile_data)
        click.echo(f"用户档案更新成功: {result}")
    except Exception as e:
        click.echo(f"用户档案更新失败: {str(e)}", err=True)

@cli.command()
@click.argument('user_id', type=int)
@click.argument('meal_type')
@click.option('--num-items', '-n', default=5, help='推荐数量')
@click.option('--constraints', '-c', type=click.Path(exists=True),
              help='约束条件JSON文件路径')
def get_meal(user_id, meal_type, num_items, constraints):
    """
    获取餐次推荐
    
    Args:
        user_id: 用户ID
        meal_type: 餐次类型
        num_items: 推荐数量
        constraints: 约束条件文件
    """
    try:
        service = DietRecommendationService()
        constraints_data = load_json(constraints) if constraints else None
        result = service.get_meal_recommendation(
            user_id=user_id,
            meal_type=meal_type,
            num_items=num_items,
            constraints=constraints_data
        )
        
        # 保存推荐结果
        output_file = MODEL_DIR / f'meal_recommendation_{user_id}_{meal_type}.json'
        save_json(result, str(output_file))
        click.echo(f"推荐结果已保存到: {output_file}")
    except Exception as e:
        click.echo(f"获取餐次推荐失败: {str(e)}", err=True)

@cli.command()
@click.argument('user_id', type=int)
@click.option('--date', '-d', help='计划日期 (YYYY-MM-DD)')
def get_plan(user_id, date):
    """
    获取每日计划
    
    Args:
        user_id: 用户ID
        date: 计划日期
    """
    try:
        service = DietRecommendationService()
        plan_date = datetime.strptime(date, '%Y-%m-%d') if date else None
        result = service.get_daily_plan(user_id, plan_date)
        
        # 保存计划结果
        output_file = MODEL_DIR / f'daily_plan_{user_id}_{result["date"]}.json'
        save_json(result, str(output_file))
        click.echo(f"每日计划已保存到: {output_file}")
    except Exception as e:
        click.echo(f"获取每日计划失败: {str(e)}", err=True)

@cli.command()
@click.argument('user_id', type=int)
@click.argument('food_id', type=int)
@click.argument('rating', type=float)
@click.option('--feedback', '-f', help='反馈内容')
def record_feedback(user_id, food_id, rating, feedback):
    """
    记录用户反馈
    
    Args:
        user_id: 用户ID
        food_id: 食物ID
        rating: 评分
        feedback: 反馈内容
    """
    try:
        service = DietRecommendationService()
        result = service.record_user_feedback(
            user_id=user_id,
            food_id=food_id,
            rating=rating,
            feedback=feedback
        )
        click.echo(f"反馈记录成功: {result}")
    except Exception as e:
        click.echo(f"记录用户反馈失败: {str(e)}", err=True)

@cli.command()
@click.argument('user_id', type=int)
@click.option('--days', '-d', default=30, help='分析天数')
def analyze_nutrition(user_id, days):
    """
    分析用户营养状况
    
    Args:
        user_id: 用户ID
        days: 分析天数
    """
    try:
        service = DietRecommendationService()
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        result = service.get_nutrition_analysis(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date
        )
        
        # 保存分析结果
        output_file = MODEL_DIR / f'nutrition_analysis_{user_id}.json'
        save_json(result, str(output_file))
        click.echo(f"营养分析结果已保存到: {output_file}")
    except Exception as e:
        click.echo(f"营养分析失败: {str(e)}", err=True)

@cli.command()
@click.option('--days', '-d', default=30, help='评估天数')
def evaluate_system(days):
    """
    评估系统性能
    
    Args:
        days: 评估天数
    """
    try:
        service = DietRecommendationService()
        result = service.evaluate_system(evaluation_period=days)
        
        # 保存评估结果
        output_file = MODEL_DIR / 'system_evaluation.json'
        save_json(result, str(output_file))
        click.echo(f"系统评估结果已保存到: {output_file}")
    except Exception as e:
        click.echo(f"系统评估失败: {str(e)}", err=True)

@cli.command()
@click.argument('user_id', type=int)
@click.option('--days', '-d', default=30, help='分析天数')
def get_insights(user_id, days):
    """
    获取用户洞察
    
    Args:
        user_id: 用户ID
        days: 分析天数
    """
    try:
        service = DietRecommendationService()
        result = service.generate_insights(
            user_id=user_id,
            period=days
        )
        
        # 保存洞察结果
        output_file = MODEL_DIR / f'user_insights_{user_id}.json'
        save_json(result, str(output_file))
        click.echo(f"用户洞察结果已保存到: {output_file}")
    except Exception as e:
        click.echo(f"生成用户洞察失败: {str(e)}", err=True)

if __name__ == '__main__':
    cli()