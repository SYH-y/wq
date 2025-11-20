"""
用户管理工具
"""
import click
import hashlib
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database.models import Base, User
from config import DB_CONFIG

def hash_password(password):
    """对密码进行哈希处理"""
    return hashlib.sha256(password.encode()).hexdigest()

@click.group()
def cli():
    """饮食推荐系统用户管理工具"""
    pass

@cli.command()
@click.option('--username', prompt='用户名', help='用户的登录名')
@click.option('--email', prompt='电子邮箱', help='用户的电子邮箱地址')
@click.option('--password', prompt=True, hide_input=True, confirmation_prompt=True, help='登录密码')
@click.option('--age', prompt='年龄', type=int, help='用户年龄')
@click.option('--gender', prompt='性别', type=click.Choice(['男', '女'], case_sensitive=False), help='用户性别')
@click.option('--height', prompt='身高(cm)', type=float, help='用户身高(厘米)')
@click.option('--weight', prompt='体重(kg)', type=float, help='用户体重(公斤)')
@click.option('--activity-level', prompt='活动水平',
              type=click.Choice(['sedentary', 'lightly_active', 'moderately_active', 'very_active', 'extra_active'],
                              case_sensitive=False),
              help='用户活动水平')
@click.option('--health-goal', prompt='健康目标',
              type=click.Choice(['maintain', 'lose_weight', 'gain_weight', 'build_muscle'],
                              case_sensitive=False),
              help='用户健康目标')
@click.option('--dietary-restrictions', prompt='饮食限制(可选)', default='', help='用户饮食限制，如素食、无麸质等')
def add_user(username, email, password, age, gender, height, weight,
            activity_level, health_goal, dietary_restrictions):
    """添加新用户到系统"""
    # 创建数据库会话
    engine = create_engine(DB_CONFIG['url'])
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        # 创建新用户
        user = User(
            username=username,
            email=email,
            password_hash=hash_password(password),
            age=age,
            gender=gender,
            height=height,
            weight=weight,
            activity_level=activity_level,
            health_goal=health_goal,
            dietary_restrictions=dietary_restrictions if dietary_restrictions else None
        )
        
        # 添加到数据库
        session.add(user)
        session.commit()
        click.echo(f"用户 {username} 创建成功！")
        
    except Exception as e:
        session.rollback()
        click.echo(f"创建用户失败: {str(e)}", err=True)
    finally:
        session.close()

@cli.command()
def list_users():
    """列出所有用户"""
    # 创建数据库会话
    engine = create_engine(DB_CONFIG['url'])
    Session = sessionmaker(bind=engine)
    session = Session()

    try:
        users = session.query(User).all()
        if not users:
            click.echo("暂无用户")
            return

        click.echo("\n用户列表:")
        for user in users:
            click.echo("-" * 50)
            click.echo(f"用户名: {user.username}")
            click.echo(f"电子邮箱: {user.email}")
            click.echo(f"年龄: {user.age}")
            click.echo(f"性别: {user.gender}")
            click.echo(f"身高: {user.height}cm")
            click.echo(f"体重: {user.weight}kg")
            click.echo(f"活动水平: {user.activity_level}")
            click.echo(f"健康目标: {user.health_goal}")
            if user.dietary_restrictions:
                click.echo(f"饮食限制: {user.dietary_restrictions}")
            click.echo(f"创建时间: {user.created_at}")

    finally:
        session.close()

if __name__ == '__main__':
    cli()