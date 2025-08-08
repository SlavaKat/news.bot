import os
import logging
from dotenv import load_dotenv
load_dotenv()
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, ReplyKeyboardMarkup, KeyboardButton
from database import Database
import aiohttp
import feedparser
import asyncio
from datetime import datetime, timedelta
import re
import json
import random

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Конфигурация
BOT_TOKEN = os.getenv("BOT_TOKEN")
NEWS_API_KEY = os.getenv("NEWS_API_KEY")  # Для мировых и российских новостей

# Инициализация базы данных
try:
    db = Database()
    logger.info("База данных успешно инициализирована")
except Exception as e:
    logger.error(f"Ошибка инициализации базы данных: {str(e)}")
    raise SystemExit("Не удалось инициализировать базу данных")

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

# Основное меню
main_keyboard = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🌍 Мировые новости"), KeyboardButton(text="🇷🇺 Новости России")],
        [KeyboardButton(text="🌄 Ставропольский край"), KeyboardButton(text="⚡ Срочные новости")],
        [KeyboardButton(text="⚙️ Настройки"), KeyboardButton(text="📩 Обратная связь")]
    ],
    resize_keyboard=True
)

# Клавиатура для Ставропольского края
stavropol_keyboard = InlineKeyboardMarkup(inline_keyboard=[
    [InlineKeyboardButton(text="Главные", callback_data="stav_main")],
    [InlineKeyboardButton(text="Политика", callback_data="stav_politics")],
    [InlineKeyboardButton(text="Экономика", callback_data="stav_economy")],
    [InlineKeyboardButton(text="Происшествия", callback_data="stav_incidents")],
    [InlineKeyboardButton(text="Культура", callback_data="stav_culture")]
])

# Региональные СМИ Ставропольского края
STAVROPOL_SOURCES = {
    "stavgorod": "https://stavgorod.ru/rss/",
    "regnum": "https://regnum.ru/rss/region/stavropol",
    "vesti26": "https://vesti26.ru/rss.xml",
    "bezformatatop": "https://stavropol.bezformata.com/rsstop.xml",
    "bezformata": "https://stavropol.bezformata.com/rss.xml",
    "ria": "https://ria.ru/export/rss2/archive/index.xml"
}

# Российские источники (RSS)
RUSSIAN_SOURCES = {
    "ria": "https://ria.ru/export/rss2/archive/index.xml",
    "tass": "https://tass.ru/rss/v2.xml",
    "lenta": "https://lenta.ru/rss",
    "kommersant": "https://www.kommersant.ru/RSS/news.xml",
    "vedomosti": "https://www.vedomosti.ru/rss/news",
    "rt": "https://russian.rt.com/rss",
    "mk": "https://www.mk.ru/rss/news/index.xml"
}

# Мировые источники (RSS)
WORLD_SOURCES = {
    "rambler": "https://news.rambler.ru/rss/head/",
    "interfax": "https://www.interfax.ru/rss.asp?sec=1461",
    "rbc": "https://www.rbc.ru/v10/topnews/world/index.rss",
    "rt": "https://russian.rt.com/rss",
    "mail": "https://news.mail.ru/rss//"
}

# Команда /start
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    await message.answer(
        "📰 Добро пожаловать в универсальный новостной бот!\n\n"
        "Получайте самые свежие новости:\n"
        "- 🌍 Мировые события\n"
        "- 🇷🇺 Новости России\n"
        "- 🌄 События Ставропольского края\n\n"
        "Используйте кнопки ниже для навигации:",
        reply_markup=main_keyboard
    )

# Обработка кнопки "Мировые новости"
@dp.message(F.text == "🌍 Мировые новости")
async def world_news(message: types.Message):
    await message.answer("🌍 Загружаю мировые новости...")
    await get_world_news(message)

# Обработка кнопки "Новости России"
@dp.message(F.text == "🇷🇺 Новости России")
async def russian_news(message: types.Message):
    await message.answer("🇷🇺 Загружаю новости России...")
    await get_russian_news(message)

# Обработка кнопки "Ставропольский край"
@dp.message(F.text == "🌄 Ставропольский край")
async def stavropol_news(message: types.Message):
    await message.answer(
        "🌄 Выберите категорию новостей Ставропольского края:",
        reply_markup=stavropol_keyboard
    )

# Обработка кнопки "Срочные новости"
@dp.message(F.text == "⚡ Срочные новости")
async def breaking_news(message: types.Message):
    await message.answer("⚡ Ищу самые свежие экстренные новости...")
    await get_breaking_news(message)

# Обработка выбора категорий Ставропольского края
@dp.callback_query(F.data.startswith("stav_"))
async def handle_stavropol_category(callback: types.CallbackQuery):
    category = callback.data.split("_")[1]
    category_names = {
        "main": "Главные",
        "politics": "Политика",
        "economy": "Экономика",
        "incidents": "Происшествия",
        "culture": "Культура"
    }
    
    await callback.answer(f"Загружаю: {category_names[category]}")
    await get_stavropol_news(callback.message, category)

# Получение мировых новостей
async def get_world_news(message: types.Message, limit: int = 5):
    if NEWS_API_KEY:
        # Используем NewsAPI для мировых новостей
        await get_newsapi_news(message, "world", "Мировые новости")
    else:
        # Используем RSS-источники как запасной вариант
        await parse_multiple_rss(message, WORLD_SOURCES, "🌍 Мировые новости", limit)

# Получение российских новостей
async def get_russian_news(message: types.Message, limit: int = 5):
    if NEWS_API_KEY:
        # Используем NewsAPI для российских новостей
        await get_newsapi_news(message, "ru", "Новости России")
    else:
        # Используем RSS-источники как запасной вариант
        await parse_multiple_rss(message, RUSSIAN_SOURCES, "🇷🇺 Новости России", limit)

# Получение новостей Ставропольского края
async def get_stavropol_news(message: types.Message, category: str = "main", limit: int = 5):
    category_keywords = {
        "main": ["новости", "события", "край"],
        "politics": ["власть", "губернатор", "выборы", "депутат"],
        "economy": ["экономика", "бизнес", "инвестиции", "предприятия"],
        "incidents": ["происшествия", "дтп", "пожар", "преступление"],
        "culture": ["культура", "театр", "фестиваль", "выставка"]
    }
    
    await parse_rss_with_filter(
        message, 
        STAVROPOL_SOURCES, 
        f"🌄 Новости Ставропольского края ({category})",
        category_keywords[category],
        limit
    )

# Получение срочных новостей
async def get_breaking_news(message: types.Message):
    # Собираем экстренные новости из всех категорий
    sources = {**WORLD_SOURCES, **RUSSIAN_SOURCES, **STAVROPOL_SOURCES}
    keywords = ["срочно", "экстренно", "чп", "авария", "теракт", "пожар", "наводнение", "землетрясение"]
    
    await parse_rss_with_filter(
        message, 
        sources, 
        "⚡ Срочные новости",
        keywords,
        5
    )

# Использование NewsAPI
async def get_newsapi_news(message: types.Message, query: str, title: str, limit: int = 5):
    try:
        url = "https://newsapi.org/v2/top-headlines"
        params = {
            "apiKey": NEWS_API_KEY,
            "pageSize": limit
        }
        
        if query == "world":
            params["category"] = "general"
            params["language"] = "en"
        elif query == "ru":
            params["country"] = "ru"
        else:
            params["q"] = query
            params["language"] = "ru"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as response:
                data = await response.json()
                
                if data["status"] != "ok" or not data["articles"]:
                    await message.answer(f"😢 {title} не найдены. Попробуйте позже.")
                    return
                
                await message.answer(f"📰 {title}:")
                
                for article in data["articles"]:
                    title = article.get("title", "Без заголовка")
                    description = article.get("description", "Описание отсутствует")
                    url = article.get("url", "#")
                    source = article.get("source", {}).get("name", "Неизвестный источник")
                    
                    news_text = (
                        f"<b>{title}</b>\n\n"
                        f"{description}\n\n"
                        f"<b>Источник:</b> {source}\n"
                        f"<a href='{url}'>Читать полностью</a>"
                    )
                    
                    await message.answer(news_text, parse_mode="HTML")
    
    except Exception as e:
        logger.error(f"Ошибка NewsAPI: {e}")
        await message.answer("⚠️ Ошибка при получении новостей. Попробуйте позже.")

# Парсинг нескольких RSS-источников
async def parse_multiple_rss(message: types.Message, sources: dict, title: str, limit: int = 5):
    all_news = []
    
    for source_name, url in sources.items():
        try:
            feed = await parse_rss(url)
            for entry in feed.entries[:3]:  # Берем по 3 новости из каждого источника
                if hasattr(entry, 'published_parsed'):
                    published = datetime(*entry.published_parsed[:6])
                else:
                    published = datetime.now() - timedelta(days=365)  # Старая новость
                
                # Проверяем, что новость свежая (не старше 3 дней)
                if (datetime.now() - published) < timedelta(days=3):
                    all_news.append({
                        "title": entry.title,
                        "link": entry.link,
                        "description": clean_html(entry.description) if hasattr(entry, 'description') else "",
                        "source": source_name.upper(),
                        "published": published
                    })
        except Exception as e:
            logger.error(f"Ошибка при получении RSS {source_name}: {e}")
    
    if not all_news:
        await message.answer(f"😢 {title} не найдены. Попробуйте позже.")
        return
    
    # Сортировка и выборка
    all_news.sort(key=lambda x: x["published"], reverse=True)
    selected_news = all_news[:limit]
    
    await message.answer(f"📰 {title}:")
    
    for item in selected_news:
        news_text = (
            f"<b>{item['title']}</b>\n\n"
            f"{item['description'][:300]}{'...' if len(item['description']) > 300 else ''}\n\n"
            f"<b>Источник:</b> {item['source']}\n"
            f"<a href='{item['link']}'>Читать полностью</a>"
        )
        await message.answer(news_text, parse_mode="HTML")

# Парсинг RSS с фильтрацией по ключевым словам
async def parse_rss_with_filter(message: types.Message, sources: dict, title: str, keywords: list, limit: int = 5):
    all_news = []
    
    for source_name, url in sources.items():
        try:
            feed = await parse_rss(url)
            for entry in feed.entries:
                if hasattr(entry, 'published_parsed'):
                    published = datetime(*entry.published_parsed[:6])
                else:
                    published = datetime.now() - timedelta(days=365)
                
                # Проверяем свежесть и соответствие ключевым словам
                if (datetime.now() - published) < timedelta(days=1):
                    title_text = entry.title.lower()
                    description_text = (entry.description if hasattr(entry, 'description') else "").lower()
                    
                    # Проверяем наличие ключевых слов в заголовке или описании
                    if any(keyword in title_text or keyword in description_text for keyword in keywords):
                        all_news.append({
                            "title": entry.title,
                            "link": entry.link,
                            "description": clean_html(entry.description) if hasattr(entry, 'description') else "",
                            "source": source_name.upper(),
                            "published": published
                        })
        except Exception as e:
            logger.error(f"Ошибка при фильтрации RSS {source_name}: {e}")
    
    if not all_news:
        await message.answer(f"😢 {title} не найдены. Попробуйте позже.")
        return
    
    # Сортировка и выборка
    all_news.sort(key=lambda x: x["published"], reverse=True)
    selected_news = all_news[:limit]
    
    await message.answer(f"📰 {title}:")
    
    for item in selected_news:
        news_text = (
            f"<b>{item['title']}</b>\n\n"
            f"{item['description'][:300]}{'...' if len(item['description']) > 300 else ''}\n\n"
            f"<b>Источник:</b> {item['source']}\n"
            f"<a href='{item['link']}'>Читать полностью</a>"
        )
        await message.answer(news_text, parse_mode="HTML")

# Парсинг RSS
async def parse_rss(url: str, retries=3):
    for attempt in range(retries):
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, ssl=False) as response:
                    xml_data = await response.text()
                    return feedparser.parse(xml_data)
        except Exception as e:
            logger.error(f"Attempt {attempt + 1} failed for {url}: {e}")
            if attempt == retries - 1:
                logger.error(f"Failed to fetch {url} after {retries} attempts")
                return None
            await asyncio.sleep(1)

# Очистка HTML
def clean_html(text: str) -> str:
    clean = re.compile('<.*?>')
    return re.sub(clean, '', text)

# Команда /help
@dp.message(Command("help"))
async def cmd_help(message: types.Message):
    help_text = (
        "📖 Справка по боту:\n\n"
        "Основные команды:\n"
        "/start - Начать работу с ботом\n"
        "/help - Показать эту справку\n"
        "/world - Мировые новости\n"
        "/russia - Новости России\n"
        "/stavropol - Новости Ставропольского края\n"
        "/breaking - Срочные новости\n"
        "/settings - Настройки бота\n"
        "/feedback - Обратная связь\n\n"
        "Используйте кнопки внизу экрана для быстрого доступа к разделам."
    )

# Обработка кнопки "Обратная связь"
@dp.message(F.text == "📩 Обратная связь")
async def feedback(message: types.Message):
    feedback_text = (
        "📩 Обратная связь:\n\n"
        "Вы можете отправить нам сообщение с вашими предложениями, замечаниями или вопросами.\n\n"
        "Просто напишите ваше сообщение в ответ на это, и мы обязательно рассмотрим его!"
    )
    await message.answer(feedback_text)
    await message.answer(help_text)

# Обработка кнопки "Настройки"
@dp.message(F.text == "⚙️ Настройки")
async def settings(message: types.Message):
    try:
        logger.info(f"Попытка получения настроек для пользователя {message.from_user.id}")

        # Проверяем подключение к базе данных
        if not hasattr(db, 'conn') or not db.conn:
            logger.error("База данных не инициализирована")
            await message.answer("⚠️ Ошибка: база данных не инициализирована. Попробуйте позже.")
            return

        # Проверяем, что у нас есть доступ к таблице
        try:
            db.cursor.execute("SELECT 1 FROM user_settings LIMIT 1")
            db.cursor.fetchone()
            logger.info("Успешный доступ к таблице user_settings")
        except sqlite3.Error as e:
            logger.error(f"Ошибка доступа к таблице user_settings: {str(e)}")
            await message.answer("⚠️ Ошибка доступа к базе данных. Попробуйте позже.")
            return

        # Получаем настройки пользователя
        logger.info(f"Получение настроек для пользователя {message.from_user.id}")
        user_settings = db.get_user_settings(message.from_user.id)
        logger.info(f"Получены настройки: {user_settings}")

        # Определяем текущие настройки
        notifications_status = "Включены" if user_settings['notifications_enabled'] else "Отключены"
        language_status = "Русский" if user_settings['language'] == 'ru' else "Английский"
        frequency_status = "Каждый час" if user_settings['update_frequency'] == 'hourly' else "Каждый день"

        logger.info(f"Настройки пользователя: уведомления={notifications_status}, язык={language_status}, частота={frequency_status}")

        settings_text = (
            "⚙️ Настройки бота:\n\n"
            "Текущие настройки:\n"
            f"- Уведомления: {notifications_status}\n"
            f"- Язык: {language_status}\n"
            f"- Частота обновлений: {frequency_status}\n\n"
            "Используйте команды ниже для изменения настроек:\n"
            "/notifications - Настроить уведомления\n"
            "/language - Изменить язык\n"
            "/update_frequency - Изменить частоту обновлений"
        )
        await message.answer(settings_text)
    except Exception as e:
        logger.error(f"Ошибка при обработке запроса настроек: {str(e)}", exc_info=True)
        await message.answer("⚠️ Произошла ошибка при получении настроек. Попробуйте позже.")

        # Проверяем подключение к базе данных
        if not hasattr(db, 'conn') or not db.conn:
            logger.error("База данных не инициализирована")
            await message.answer("⚠️ Ошибка: база данных не инициализирована. Попробуйте позже.")
            return

        # Проверяем, что у нас есть доступ к таблице
        try:
            db.cursor.execute("SELECT 1 FROM user_settings LIMIT 1")
            db.cursor.fetchone()
        except sqlite3.Error as e:
            logger.error(f"Ошибка доступа к таблице user_settings: {str(e)}")
            await message.answer("⚠️ Ошибка доступа к базе данных. Попробуйте позже.")
            return

        # Получаем настройки пользователя
        user_settings = db.get_user_settings(message.from_user.id)

        # Определяем текущие настройки
        notifications_status = "Включены" if user_settings['notifications_enabled'] else "Отключены"
        language_status = "Русский" if user_settings['language'] == 'ru' else "Английский"
        frequency_status = "Каждый час" if user_settings['update_frequency'] == 'hourly' else "Каждый день"

        settings_text = (
            "⚙️ Настройки бота:\n\n"
            "Текущие настройки:\n"
            f"- Уведомления: {notifications_status}\n"
            f"- Язык: {language_status}\n"
            f"- Частота обновлений: {frequency_status}\n\n"
            "Используйте команды ниже для изменения настроек:\n"
            "/notifications - Настроить уведомления\n"
            "/language - Изменить язык\n"
            "/update_frequency - Изменить частоту обновлений"
        )
        await message.answer(settings_text)
    except Exception as e:
        logger.error(f"Ошибка при получении настроек: {e}")
        await message.answer("⚠️ Произошла ошибка при получении настроек. Попробуйте позже.")
    await message.answer(settings_text)

# Запуск бота
async def main():
    await dp.start_polling(bot)

# Обработчики для команд настройки
@dp.message(Command("notifications"))
async def cmd_notifications(message: types.Message):
    user_settings = db.get_user_settings(message.from_user.id)
    status = "Включены" if user_settings['notifications_enabled'] else "Отключены"

    await message.answer(
        f"🔔 Настройка уведомлений:\n\n"
        f"Текущий статус: {status}\n\n"
        "Используйте команды:\n"
        "/enable_notifications - Включить уведомления\n"
        "/disable_notifications - Отключить уведомления"
    )

@dp.message(Command("enable_notifications"))
async def cmd_enable_notifications(message: types.Message):
    db.update_user_setting(message.from_user.id, "notifications_enabled", True)
    await message.answer("✅ Уведомления включены")

@dp.message(Command("disable_notifications"))
async def cmd_disable_notifications(message: types.Message):
    db.update_user_setting(message.from_user.id, "notifications_enabled", False)
    await message.answer("❌ Уведомления отключены")

@dp.message(Command("language"))
async def cmd_language(message: types.Message):
    user_settings = db.get_user_settings(message.from_user.id)
    current_lang = "Русский" if user_settings['language'] == 'ru' else "Английский"

    await message.answer(
        f"🌐 Настройка языка:\n\n"
        f"Текущий язык: {current_lang}\n\n"
        "Используйте команды:\n"
        "/set_language_ru - Установить русский язык\n"
        "/set_language_en - Установить английский язык"
    )

@dp.message(Command("set_language_ru"))
async def cmd_set_language_ru(message: types.Message):
    db.update_user_setting(message.from_user.id, "language", "ru")
    await message.answer("🇷🇺 Язык изменен на русский")

@dp.message(Command("set_language_en"))
async def cmd_set_language_en(message: types.Message):
    db.update_user_setting(message.from_user.id, "language", "en")
    await message.answer("🇬🇧 Язык изменен на английский")

@dp.message(Command("update_frequency"))
async def cmd_update_frequency(message: types.Message):
    user_settings = db.get_user_settings(message.from_user.id)
    current_freq = "Каждый час" if user_settings['update_frequency'] == 'hourly' else "Каждый день"

    await message.answer(
        f"🔄 Настройка частоты обновлений:\n\n"
        f"Текущая частота: {current_freq}\n\n"
        "Используйте команды:\n"
        "/set_frequency_hourly - Обновлять каждый час\n"
        "/set_frequency_daily - Обновлять каждый день"
    )

@dp.message(Command("set_frequency_hourly"))
async def cmd_set_frequency_hourly(message: types.Message):
    db.update_user_setting(message.from_user.id, "update_frequency", "hourly")
    await message.answer("⏰ Частота обновлений установлена: каждый час")

@dp.message(Command("set_frequency_daily"))
async def cmd_set_frequency_daily(message: types.Message):
    db.update_user_setting(message.from_user.id, "update_frequency", "daily")
    await message.answer("📅 Частота обновлений установлена: каждый день")

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
