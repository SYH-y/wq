"""
管理员功能模块
提供用户管理、系统监控、数据统计等功能
"""
import os
import time
import threading
from datetime import datetime, timedelta
from collections import defaultdict, deque
from typing import Dict, List, Any, Optional
from flask import current_app
import logging

logger = logging.getLogger(__name__)

class AdminManager:
    """管理员功能管理器"""

    def __init__(self):
        self.active_sessions = {}  # 在线会话
        self.page_views = deque(maxlen=10000)  # 页面访问记录
        self.user_activities = defaultdict(list)  # 用户活动记录
        self.system_stats = {
            'total_visits': 0,
            'unique_visitors': set(),
            'page_visits': defaultdict(int),
            'daily_visits': defaultdict(int),
            'user_registrations': 0,
            'api_calls': defaultdict(int)
        }
        self._lock = threading.Lock()
        self._cleanup_thread = None
        self._start_cleanup_thread()

    def _start_cleanup_thread(self):
        """启动清理线程"""
        if self._cleanup_thread is None or not self._cleanup_thread.is_alive():
            self._cleanup_thread = threading.Thread(target=self._cleanup_loop, daemon=True)
            self._cleanup_thread.start()

    def _cleanup_loop(self):
        """清理过期数据"""
        while True:
            try:
                self._cleanup_expired_sessions()
                time.sleep(300)  # 每5分钟清理一次
            except Exception as e:
                logger.error(f"清理过期数据失败: {e}")

    def _cleanup_expired_sessions(self):
        """清理过期会话"""
        current_time = datetime.now()
        expired_sessions = []

        with self._lock:
            for session_id, session_data in self.active_sessions.items():
                last_activity = session_data.get('last_activity')
                if last_activity and (current_time - last_activity).seconds > 1800:  # 30分钟无活动
                    expired_sessions.append(session_id)

            for session_id in expired_sessions:
                del self.active_sessions[session_id]

        if expired_sessions:
            logger.info(f"清理了 {len(expired_sessions)} 个过期会话")

    def track_page_view(self, user_id: Optional[int], page: str, ip_address: str, user_agent: str):
        """记录页面访问"""
        current_time = datetime.now()

        # 记录页面访问
        view_data = {
            'timestamp': current_time,
            'user_id': user_id,
            'page': page,
            'ip_address': ip_address,
            'user_agent': user_agent
        }

        with self._lock:
            self.page_views.append(view_data)
            self.system_stats['total_visits'] += 1
            self.system_stats['page_visits'][page] += 1

            # 按天统计
            date_key = current_time.strftime('%Y-%m-%d')
            self.system_stats['daily_visits'][date_key] += 1

            if user_id:
                self.system_stats['unique_visitors'].add(user_id)
                self.user_activities[user_id].append({
                    'timestamp': current_time,
                    'action': 'page_view',
                    'page': page,
                    'ip_address': ip_address
                })

                # 更新用户会话
                if user_id not in self.active_sessions:
                    self.active_sessions[user_id] = {
                        'login_time': current_time,
                        'last_activity': current_time,
                        'page_views': 0,
                        'ip_address': ip_address
                    }
                else:
                    self.active_sessions[user_id]['last_activity'] = current_time

                self.active_sessions[user_id]['page_views'] += 1

    def track_user_login(self, user_id: int, ip_address: str):
        """记录用户登录"""
        current_time = datetime.now()

        with self._lock:
            self.system_stats['unique_visitors'].add(user_id)
            self.user_activities[user_id].append({
                'timestamp': current_time,
                'action': 'login',
                'ip_address': ip_address
            })

            self.active_sessions[user_id] = {
                'login_time': current_time,
                'last_activity': current_time,
                'page_views': 0,
                'ip_address': ip_address
            }

        logger.info(f"用户 {user_id} 从 {ip_address} 登录")

    def track_user_logout(self, user_id: int):
        """记录用户登出"""
        current_time = datetime.now()

        with self._lock:
            self.user_activities[user_id].append({
                'timestamp': current_time,
                'action': 'logout'
            })

            if user_id in self.active_sessions:
                del self.active_sessions[user_id]

        logger.info(f"用户 {user_id} 登出")

    def track_user_registration(self, user_id: int, username: str, ip_address: str):
        """记录用户注册"""
        current_time = datetime.now()

        with self._lock:
            self.system_stats['user_registrations'] += 1
            self.user_activities[user_id].append({
                'timestamp': current_time,
                'action': 'register',
                'username': username,
                'ip_address': ip_address
            })

        logger.info(f"新用户注册: {username} (ID: {user_id})")

    def track_api_call(self, endpoint: str, user_id: Optional[int] = None):
        """记录API调用"""
        with self._lock:
            self.system_stats['api_calls'][endpoint] += 1

            if user_id:
                self.user_activities[user_id].append({
                    'timestamp': datetime.now(),
                    'action': 'api_call',
                    'endpoint': endpoint
                })

    def get_dashboard_stats(self) -> Dict[str, Any]:
        """获取仪表板统计数据"""
        current_time = datetime.now()

        with self._lock:
            # 在线用户统计
            online_users = len(self.active_sessions)

            # 今日访问统计
            today = current_time.strftime('%Y-%m-%d')
            today_visits = self.system_stats['daily_visits'].get(today, 0)

            # 总用户数
            total_unique_users = len(self.system_stats['unique_visitors'])

            # 最近活动
            recent_activities = []
            for user_id, activities in list(self.user_activities.items())[-10:]:
                if activities:
                    recent_activities.append({
                        'user_id': user_id,
                        'last_activity': activities[-1]
                    })

            # 页面访问排行
            top_pages = sorted(
                self.system_stats['page_visits'].items(),
                key=lambda x: x[1],
                reverse=True
            )[:10]

            # API调用统计
            top_apis = sorted(
                self.system_stats['api_calls'].items(),
                key=lambda x: x[1],
                reverse=True
            )[:10]

            return {
                'online_users': online_users,
                'today_visits': today_visits,
                'total_visits': self.system_stats['total_visits'],
                'total_users': total_unique_users,
                'total_registrations': self.system_stats['user_registrations'],
                'recent_activities': recent_activities,
                'top_pages': top_pages,
                'top_apis': top_apis,
                'last_updated': current_time.isoformat()
            }

    def get_online_users(self) -> List[Dict[str, Any]]:
        """获取在线用户列表"""
        current_time = datetime.now()
        online_users = []

        with self._lock:
            for user_id, session_data in self.active_sessions.items():
                online_users.append({
                    'user_id': user_id,
                    'login_time': session_data['login_time'].isoformat(),
                    'last_activity': session_data['last_activity'].isoformat(),
                    'session_duration': (current_time - session_data['login_time']).seconds,
                    'page_views': session_data['page_views'],
                    'ip_address': session_data['ip_address']
                })

        # 按最后活动时间排序
        online_users.sort(key=lambda x: x['last_activity'], reverse=True)
        return online_users

    def get_user_activities(self, user_id: Optional[int] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """获取用户活动记录"""
        with self._lock:
            if user_id:
                activities = self.user_activities.get(user_id, [])
            else:
                # 获取所有用户的最近活动
                all_activities = []
                for uid, user_acts in self.user_activities.items():
                    for act in user_acts:
                        all_activities.append({**act, 'user_id': uid})

                # 按时间排序
                all_activities.sort(key=lambda x: x['timestamp'], reverse=True)
                activities = all_activities[:limit]

            # 格式化时间戳并添加用户名
            for activity in activities:
                if isinstance(activity['timestamp'], datetime):
                    activity['timestamp'] = activity['timestamp'].isoformat()
                
                # 如果没有username字段，尝试从user_id获取
                if activity.get('user_id') and not activity.get('username'):
                    # 这里不直接查询数据库，由调用方处理
                    activity['username'] = None  # 标记需要查询

            return activities

    def get_page_analytics(self, days: int = 7) -> Dict[str, Any]:
        """获取页面分析数据"""
        current_time = datetime.now()
        start_date = current_time - timedelta(days=days)

        with self._lock:
            # 筛选指定日期范围内的访问记录
            filtered_views = [
                view for view in self.page_views
                if view['timestamp'] >= start_date
            ]

            # 按日期统计
            daily_stats = defaultdict(lambda: {'visits': 0, 'unique_users': set()})
            for view in filtered_views:
                date_key = view['timestamp'].strftime('%Y-%m-%d')
                daily_stats[date_key]['visits'] += 1
                if view['user_id']:
                    daily_stats[date_key]['unique_users'].add(view['user_id'])

            # 转换为列表格式
            chart_data = []
            for date in sorted(daily_stats.keys()):
                chart_data.append({
                    'date': date,
                    'visits': daily_stats[date]['visits'],
                    'unique_users': len(daily_stats[date]['unique_users'])
                })

            # 热门页面
            page_stats = defaultdict(int)
            for view in filtered_views:
                page_stats[view['page']] += 1

            hot_pages = sorted(page_stats.items(), key=lambda x: x[1], reverse=True)[:10]

            return {
                'period_days': days,
                'total_visits': len(filtered_views),
                'daily_stats': chart_data,
                'hot_pages': hot_pages
            }

    def get_system_health(self) -> Dict[str, Any]:
        """获取系统健康状态"""
        try:
            # 获取系统信息
            import psutil
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')

            # 检查数据库连接
            db_status = "OK"
            try:
                from sqlalchemy import text
                # 使用database.db中的数据库管理器
                try:
                    from database.db import db as database_db
                    with database_db.session() as session:
                        result = session.execute(text("SELECT 1"))
                        result.fetchone()  # 确保查询执行
                except ImportError:
                    # 如果导入失败，尝试直接使用配置
                    try:
                        from src.config import DB_CONFIG
                        from sqlalchemy import create_engine
                        engine = create_engine(DB_CONFIG['url'], pool_pre_ping=True)
                        with engine.connect() as conn:
                            conn.execute(text("SELECT 1"))
                            conn.commit()
                    except Exception as e2:
                        raise e2
            except Exception as e:
                error_msg = str(e)
                if len(error_msg) > 50:
                    error_msg = error_msg[:50] + "..."
                db_status = f"ERROR: {error_msg}"
                logger.error(f"数据库连接检查失败: {e}")
                import traceback
                logger.error(traceback.format_exc())

            return {
                'cpu_percent': cpu_percent,
                'memory_percent': memory.percent,
                'memory_used_gb': round(memory.used / (1024**3), 2),
                'memory_total_gb': round(memory.total / (1024**3), 2),
                'disk_percent': (disk.used / disk.total) * 100,
                'disk_used_gb': round(disk.used / (1024**3), 2),
                'disk_total_gb': round(disk.total / (1024**3), 2),
                'database_status': db_status,
                'active_sessions': len(self.active_sessions),
                'timestamp': datetime.now().isoformat()
            }
        except ImportError:
            # 如果没有psutil，返回基本信息
            return {
                'active_sessions': len(self.active_sessions),
                'database_status': 'OK',
                'message': '安装psutil库以获取详细系统信息',
                'timestamp': datetime.now().isoformat()
            }

# 全局管理员实例
admin_manager = AdminManager()

def get_admin_manager():
    """获取管理员管理器实例"""
    return admin_manager