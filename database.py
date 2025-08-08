import sqlite3
import logging
from typing import Dict, Any

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class Database:
    def __init__(self, db_path: str = "bot_settings.db"):
        try:
            logger.info(f"Попытка подключения к базе данных {db_path}")
            self.conn = sqlite3.connect(db_path, check_same_thread=False)
            self.cursor = self.conn.cursor()
            logger.info("Успешное подключение к базе данных")
            self._init_db()
        except sqlite3.Error as e:
            logger.error(f"Ошибка подключения к базе данных: {str(e)}")
            raise Exception(f"Не удалось подключиться к базе данных: {str(e)}")

    def _init_db(self):
        """Initialize the database with required tables"""
        try:
            # Проверяем, существует ли таблица
            self.cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='user_settings'")
            table_exists = self.cursor.fetchone()

            if not table_exists:
                # Создаем таблицу, если она не существует
                self.cursor.execute("""
                CREATE TABLE user_settings (
                    user_id INTEGER PRIMARY KEY,
                    notifications_enabled BOOLEAN DEFAULT TRUE,
                    language TEXT DEFAULT 'ru',
                    update_frequency TEXT DEFAULT 'hourly'
                )
                """)
                self.conn.commit()
                logger.info("Создана таблица user_settings")
            else:
                logger.info("Таблица user_settings уже существует")

            self.conn.commit()
        except Exception as e:
            logger.error(f"Ошибка при инициализации базы данных: {e}")
            raise

    def get_user_settings(self, user_id: int) -> Dict[str, Any]:
        """Get user settings from the database"""
        try:
            logger.info(f"Получение настроек для пользователя {user_id}")
            self.cursor.execute("SELECT * FROM user_settings WHERE user_id = ?", (user_id,))
            result = self.cursor.fetchone()

            if not result:
                # Если пользователь не найден, создаем записи с настройками по умолчанию
                self.cursor.execute(
                    "INSERT INTO user_settings (user_id) VALUES (?)",
                    (user_id,)
                )
                self.conn.commit()
                return {
                    "notifications_enabled": True,
                    "language": "ru",
                    "update_frequency": "hourly"
                }

            return {
                "notifications_enabled": bool(result[1]),
                "language": result[2],
                "update_frequency": result[3]
            }
        except Exception as e:
            logger.error(f"Ошибка при получении настроек пользователя: {e}")
            raise

    def update_user_setting(self, user_id: int, setting: str, value: Any):
        """Update a specific setting for a user"""
        try:
            logger.info(f"Обновление настройки {setting} для пользователя {user_id} на значение {value}")
            self.cursor.execute(
                f"UPDATE user_settings SET {setting} = ? WHERE user_id = ?",
                (value, user_id)
            )
            self.conn.commit()
        except Exception as e:
            logger.error(f"Ошибка при обновлении настройки: {e}")
            raise

    def close(self):
        """Close the database connection"""
        self.conn.close()
