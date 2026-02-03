from .bot_main import bot
from .database import setup_database, get_user_points, update_user_points

__all__ = ['bot', 'setup_database', 'get_user_points', 'update_user_points']