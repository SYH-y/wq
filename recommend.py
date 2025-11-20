"""
推荐系统命令行工具
"""
import click
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database.models import User
from recommendation.service import RecommendationService
from config import DB_CONFIG

def create_session():
    """创建数据库会话"""
    engine = create_engine(DB_CONFIG['url'])
    Session = sessionmaker(bind=engine)
    return Session()

def print_meal_recommendations(recommendations):
    """打印膳食推荐结果"""
    for meal_type, items in recommendations.items():
        click.echo(f"\n=== {meal_type.title()} ===")
        
        total_nutrition = {
            'energy': 0,
            'protein': 0,
            'fat': 0,
            'carbs': 0,
            'fiber': 0
        }
        
        for item in items:
            click.echo(f"\n- {item['name']} ({item['category']})")
            
            # 打印营养信息
            nutrition = item['nutrition']
            if nutrition['energy']:
                click.echo(f"  能量: {nutrition['energy']:.0f} 千卡")
                total_nutrition['energy'] += nutrition['energy']
            if nutrition['protein']:
                click.echo(f"  蛋白质: {nutrition['protein']:.1f} 克")
                total_nutrition['protein'] += nutrition['protein']
            if nutrition['fat']:
                click.echo(f"  脂肪: {nutrition['fat']:.1f} 克")
                total_nutrition['fat'] += nutrition['fat']
            if nutrition['carbs']:
                click.echo(f"  碳水化合物: {nutrition['carbs']:.1f} 克")
                total_nutrition['carbs'] += nutrition['carbs']
            if nutrition['fiber']:
                click.echo(f"  膳食纤维: {nutrition['fiber']:.1f} 克")
                total_nutrition['fiber'] += nutrition['fiber']
                
            # 打印推荐理由
            if item['reasons']:
                click.echo("  推荐理由: " + " | ".join(item['reasons']))
                
        # 打印这一餐的总营养
        click.echo(f"\n{meal_type.title()}营养总计:")
        click.echo(f"总能量: {total_nutrition['energy']:.0f} 千卡")
        click.echo(f"总蛋白质: {total_nutrition['protein']:.1f} 克")
        click.echo(f"总脂肪: {total_nutrition['fat']:.1f} 克")
        click.echo(f"总碳水化合物: {total_nutrition['carbs']:.1f} 克")
        click.echo(f"总膳食纤维: {total_nutrition['fiber']:.1f} 克")

@click.group()
def cli():
    """饮食推荐系统命令行工具"""
    pass

@cli.command()
@click.argument('username')
def recommend(username):
    """为指定用户生成膳食推荐"""
    session = create_session()
    
    try:
        # 查找用户
        user = session.query(User).filter_by(username=username).first()
        if not user:
            click.echo(f"找不到用户: {username}", err=True)
            return
            
        # 创建推荐服务
        service = RecommendationService(session)
        
        # 生成推荐
        recommendations = service.recommend_daily_meals(user)
        
        # 打印推荐结果
        click.echo(f"\n为用户 {user.username} 生成的膳食推荐：")
        print_meal_recommendations(recommendations)
        
    finally:
        session.close()

if __name__ == '__main__':
    cli()