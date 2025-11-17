import os
import json
import logging
import asyncio
from typing import Dict, Optional, List
from io import BytesIO
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile, BotCommand
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
from telegram.constants import ParseMode
import aiohttp
from dotenv import load_dotenv

# Загружаем переменные окружения из .env файла
load_dotenv()

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Файл для хранения данных
DATA_FILE = "bot_data.json"

# ID каналов для проверки подписки (загружаются из файла)
CHANNEL_IDS = [-1002209682372, -1003028983767]

# Ссылки на каналы для подписки (загружаются из файла)
CHANNEL_LINKS = [
    "https://t.me/pro_intact",
    "https://t.me/+NAp6PQDiSNJjNDVi"
]

# Ссылка на файл для загрузки (загружается из файла)
FILE_URL = "https://github.com/Flibustiertop/ASFDASDGASDBSDARBNWERQNBWQ/raw/refs/heads/main/ProTweaker%20Insteller.exe"

# Хранилище для предыдущих сообщений (user_id -> message_id)
user_messages: Dict[int, Optional[int]] = {}

# Состояния для админ-панели (user_id -> state)
admin_states: Dict[int, Optional[str]] = {}


def load_data():
    """Загружает данные из файла"""
    global CHANNEL_IDS, CHANNEL_LINKS, FILE_URL
    try:
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                CHANNEL_IDS = data.get('channel_ids', CHANNEL_IDS)
                CHANNEL_LINKS = data.get('channel_links', CHANNEL_LINKS)
                FILE_URL = data.get('file_url', FILE_URL)
                return data
    except Exception as e:
        logger.error(f"Ошибка при загрузке данных: {e}")
    return {'admins': [], 'users': [], 'channel_ids': CHANNEL_IDS, 'channel_links': CHANNEL_LINKS, 'file_url': FILE_URL}


def save_data(data: dict):
    """Сохраняет данные в файл"""
    try:
        with open(DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        # Обновляем глобальные переменные
        global CHANNEL_IDS, CHANNEL_LINKS, FILE_URL
        CHANNEL_IDS = data.get('channel_ids', CHANNEL_IDS)
        CHANNEL_LINKS = data.get('channel_links', CHANNEL_LINKS)
        FILE_URL = data.get('file_url', FILE_URL)
        return True
    except Exception as e:
        logger.error(f"Ошибка при сохранении данных: {e}")
        return False


def is_admin(user_id: int) -> bool:
    """Проверяет, является ли пользователь администратором"""
    data = load_data()
    admins = data.get('admins', [])
    return user_id in admins


def add_admin(user_id: int) -> bool:
    """Добавляет администратора"""
    data = load_data()
    admins = data.get('admins', [])
    if user_id not in admins:
        admins.append(user_id)
        data['admins'] = admins
        return save_data(data)
    return False


def remove_admin(user_id: int) -> bool:
    """Удаляет администратора"""
    data = load_data()
    admins = data.get('admins', [])
    if user_id in admins:
        admins.remove(user_id)
        data['admins'] = admins
        return save_data(data)
    return False


def add_user(user_id: int) -> bool:
    """Добавляет пользователя в список (для рассылки)"""
    data = load_data()
    users = data.get('users', [])
    if user_id not in users:
        users.append(user_id)
        data['users'] = users
        return save_data(data)
    return False


def get_all_users() -> List[int]:
    """Возвращает список всех пользователей"""
    data = load_data()
    return data.get('users', [])


# Загружаем данные при запуске
load_data()


async def check_subscription(user_id: int, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Проверяет, подписан ли пользователь на все необходимые каналы"""
    try:
        for channel_id in CHANNEL_IDS:
            try:
                member = await context.bot.get_chat_member(chat_id=channel_id, user_id=user_id)
                # Проверяем статус подписки
                if member.status not in ['member', 'administrator', 'creator']:
                    return False
            except Exception as e:
                logger.error(f"Ошибка при проверке подписки на канал {channel_id}: {e}")
                return False
        return True
    except Exception as e:
        logger.error(f"Ошибка при проверке подписки: {e}")
        return False


async def delete_previous_message(user_id: int, chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    """Удаляет предыдущее сообщение бота пользователю"""
    if user_id in user_messages and user_messages[user_id] is not None:
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=user_messages[user_id])
        except Exception as e:
            # Сообщение уже удалено или не существует - это нормально
            logger.debug(f"Не удалось удалить предыдущее сообщение (возможно, уже удалено): {e}")
        finally:
            user_messages[user_id] = None


async def get_main_menu(user_id: int, context: ContextTypes.DEFAULT_TYPE):
    """Создает главное меню с проверкой подписки"""
    is_subscribed = await check_subscription(user_id, context)
    
    if is_subscribed:
        keyboard = [
            [InlineKeyboardButton("📥 Скачать файл", callback_data="download_file")],
            [InlineKeyboardButton("✅ Проверить подписку", callback_data="check_subscription")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        caption = (
            "👋 <b>Добро пожаловать!</b>\n\n"
            "✅ Вы подписаны на все необходимые каналы!\n\n"
            "Выберите действие:"
        )
        image_path = "succes.png"
    else:
        keyboard = []
        for i, channel_link in enumerate(CHANNEL_LINKS, 1):
            keyboard.append([InlineKeyboardButton(
                f"📢 Подписаться на канал {i}",
                url=channel_link
            )])
        
        keyboard.append([InlineKeyboardButton("✅ Проверить подписку", callback_data="check_subscription")])
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        caption = (
            "👋 <b>Добро пожаловать!</b>\n\n"
            "⚠️ Для использования бота необходимо подписаться на наши каналы.\n\n"
            "Пожалуйста, подпишитесь на каналы ниже и нажмите кнопку проверки:"
        )
        image_path = "error.png"
    
    return caption, reply_markup, image_path


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    # Сохраняем пользователя для рассылки
    add_user(user_id)
    
    # Удаляем предыдущее сообщение
    await delete_previous_message(user_id, chat_id, context)
    
    # Получаем главное меню
    caption, reply_markup, _ = await get_main_menu(user_id, context)
    
    # При первом старте всегда используем Preview.png
    image_path = "Preview.png"
    
    # Отправляем изображение с главным меню
    try:
        with open(image_path, "rb") as photo:
            sent_message = await context.bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=caption,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML
            )
    except FileNotFoundError:
        # Если файл не найден, отправляем текстовое сообщение
        sent_message = await update.message.reply_text(
            caption,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML
        )
    except Exception as e:
        logger.error(f"Ошибка при отправке изображения: {e}")
        # В случае ошибки отправляем текстовое сообщение
        sent_message = await update.message.reply_text(
            caption,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML
        )
    
    # Сохраняем ID отправленного сообщения
    user_messages[user_id] = sent_message.message_id


async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на кнопки"""
    query = update.callback_query
    
    if not query:
        return
    
    user_id = query.from_user.id
    chat_id = query.message.chat_id
    
    # Сохраняем пользователя для рассылки
    add_user(user_id)
    
    # Пытаемся ответить на callback, игнорируем ошибки если запрос уже обработан
    try:
        await query.answer()
    except Exception as e:
        logger.warning(f"Ошибка при ответе на callback query: {e}")
        # Продолжаем выполнение, даже если не удалось ответить
    
    if query.data == "check_subscription":
        # Удаляем предыдущее сообщение
        await delete_previous_message(user_id, chat_id, context)
        
        is_subscribed = await check_subscription(user_id, context)
        
        if is_subscribed:
            # Используем главное меню с кнопками
            keyboard = [
                [InlineKeyboardButton("📥 Скачать файл", callback_data="download_file")],
                [InlineKeyboardButton("✅ Проверить подписку", callback_data="check_subscription")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            caption = (
                "✅ <b>Отлично!</b>\n\n"
                "Вы подписаны на все необходимые каналы!\n\n"
                "Теперь вы можете скачать файл."
            )
            image_path = "succes.png"
        else:
            keyboard = []
            for i, channel_link in enumerate(CHANNEL_LINKS, 1):
                keyboard.append([InlineKeyboardButton(
                    f"📢 Подписаться на канал {i}",
                    url=channel_link
                )])
            
            keyboard.append([InlineKeyboardButton("✅ Проверить подписку", callback_data="check_subscription")])
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            caption = (
                "❌ <b>Подписка не найдена</b>\n\n"
                "Пожалуйста, подпишитесь на все каналы и попробуйте снова."
            )
            image_path = "error.png"
        
        # Отправляем изображение с результатом проверки
        try:
            with open(image_path, "rb") as photo:
                sent_message = await context.bot.send_photo(
                    chat_id=chat_id,
                    photo=photo,
                    caption=caption,
                    reply_markup=reply_markup,
                    parse_mode=ParseMode.HTML
                )
        except FileNotFoundError:
            # Если файл не найден, отправляем текстовое сообщение
            sent_message = await query.message.reply_text(
                caption,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            logger.error(f"Ошибка при отправке изображения: {e}")
            # В случае ошибки отправляем текстовое сообщение
            sent_message = await query.message.reply_text(
                caption,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML
            )
        
        # Удаляем старое сообщение
        try:
            await query.message.delete()
        except Exception as e:
            logger.warning(f"Не удалось удалить сообщение: {e}")
        
        # Сохраняем ID нового сообщения
        user_messages[user_id] = sent_message.message_id
    
    elif query.data == "channel_info":
        await query.answer("Пожалуйста, подпишитесь на каналы через кнопки выше", show_alert=True)
    
    elif query.data.startswith("admin_"):
        # Перенаправляем админ-коллбэки в админ-обработчик
        await admin_callback_handler(update, context)
    
    elif query.data == "main_menu":
        # Удаляем предыдущее сообщение
        await delete_previous_message(user_id, chat_id, context)
        
        # Получаем главное меню
        caption, reply_markup, image_path = await get_main_menu(user_id, context)
        
        # Отправляем изображение с главным меню
        try:
            with open(image_path, "rb") as photo:
                sent_message = await context.bot.send_photo(
                    chat_id=chat_id,
                    photo=photo,
                    caption=caption,
                    reply_markup=reply_markup,
                    parse_mode=ParseMode.HTML
                )
        except FileNotFoundError:
            # Если файл не найден, отправляем текстовое сообщение
            sent_message = await query.message.reply_text(
                caption,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            logger.error(f"Ошибка при отправке изображения: {e}")
            # В случае ошибки отправляем текстовое сообщение
            sent_message = await query.message.reply_text(
                caption,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML
            )
        
        # Удаляем старое сообщение
        try:
            await query.message.delete()
        except Exception as e:
            logger.warning(f"Не удалось удалить сообщение: {e}")
        
        # Сохраняем ID нового сообщения
        user_messages[user_id] = sent_message.message_id
    
    elif query.data == "download_file":
        # Удаляем предыдущее сообщение
        await delete_previous_message(user_id, chat_id, context)
        
        is_subscribed = await check_subscription(user_id, context)
        
        if is_subscribed:
            loading_message_id = None
            try:
                # Отправляем изображение о загрузке и сохраняем его ID
                try:
                    with open("download.jpg", "rb") as photo:
                        loading_message = await context.bot.send_photo(
                            chat_id=chat_id,
                            photo=photo,
                            caption="📥 Загрузка файла..."
                        )
                except FileNotFoundError:
                    # Если файл не найден, отправляем текстовое сообщение
                    loading_message = await query.message.reply_text("📥 Загрузка файла...")
                loading_message_id = loading_message.message_id
                
                async with aiohttp.ClientSession() as session:
                    async with session.get(FILE_URL) as response:
                        if response.status == 200:
                            # Используем InputFile для отправки файла по URL
                            file_data = await response.read()
                            file_obj = BytesIO(file_data)
                            file_obj.name = "Pro Installer.exe"
                            
                            # Создаем кнопку "Главное меню"
                            back_keyboard = [[InlineKeyboardButton("🔙 Главное меню", callback_data="main_menu")]]
                            back_reply_markup = InlineKeyboardMarkup(back_keyboard)
                            
                            sent_message = await context.bot.send_document(
                                chat_id=chat_id,
                                document=InputFile(file_obj, filename="Pro Installer.exe"),
                                caption="📥 <b>Файл успешно загружен!</b>",
                                reply_markup=back_reply_markup,
                                parse_mode=ParseMode.HTML
                            )
                            
                            # Удаляем сообщение "Загрузка файла..."
                            if loading_message_id:
                                try:
                                    await context.bot.delete_message(chat_id=chat_id, message_id=loading_message_id)
                                except Exception as e:
                                    logger.warning(f"Не удалось удалить сообщение о загрузке: {e}")
                            
                            # Удаляем исходное сообщение с кнопкой
                            try:
                                await query.message.delete()
                            except Exception as e:
                                logger.warning(f"Не удалось удалить исходное сообщение: {e}")
                            
                            # Сохраняем ID сообщения с файлом
                            user_messages[user_id] = sent_message.message_id
                        else:
                            # Удаляем сообщение "Загрузка файла..." при ошибке
                            if loading_message_id:
                                try:
                                    await context.bot.delete_message(chat_id=chat_id, message_id=loading_message_id)
                                except Exception as e:
                                    logger.warning(f"Не удалось удалить сообщение о загрузке: {e}")
                            
                            error_text = "❌ Ошибка при загрузке файла. Попробуйте позже."
                            sent_message = await query.message.reply_text(error_text)
                            user_messages[user_id] = sent_message.message_id
            except Exception as e:
                logger.error(f"Ошибка при загрузке файла: {e}")
                
                # Удаляем сообщение "Загрузка файла..." при ошибке, если оно было создано
                if loading_message_id:
                    try:
                        await context.bot.delete_message(chat_id=chat_id, message_id=loading_message_id)
                    except Exception as e:
                        logger.warning(f"Не удалось удалить сообщение о загрузке: {e}")
                
                error_text = "❌ Произошла ошибка при загрузке файла. Попробуйте позже."
                sent_message = await query.message.reply_text(error_text)
                user_messages[user_id] = sent_message.message_id
        else:
            keyboard = []
            for i, channel_link in enumerate(CHANNEL_LINKS, 1):
                keyboard.append([InlineKeyboardButton(
                    f"📢 Подписаться на канал {i}",
                    url=channel_link
                )])
            
            keyboard.append([InlineKeyboardButton("✅ Проверить подписку", callback_data="check_subscription")])
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            text = (
                "❌ <b>Доступ запрещен</b>\n\n"
                "Для скачивания файла необходимо подписаться на все каналы."
            )
            
            sent_message = await query.message.reply_text(
                text,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML
            )
            
            try:
                await query.message.delete()
            except Exception as e:
                logger.warning(f"Не удалось удалить сообщение: {e}")
            
            user_messages[user_id] = sent_message.message_id


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик текстовых сообщений"""
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    # Сохраняем пользователя для рассылки
    add_user(user_id)
    
    # Проверяем, не является ли это сообщением для админ-панели
    if is_admin(user_id) and user_id in admin_states:
        await handle_admin_message(update, context)
        return
    
    # Удаляем предыдущее сообщение
    await delete_previous_message(user_id, chat_id, context)
    
    # Получаем главное меню
    caption, reply_markup, image_path = await get_main_menu(user_id, context)
    
    # Отправляем изображение с главным меню
    try:
        with open(image_path, "rb") as photo:
            sent_message = await context.bot.send_photo(
                chat_id=chat_id,
                photo=photo,
                caption=caption,
                reply_markup=reply_markup,
                parse_mode=ParseMode.HTML
            )
    except FileNotFoundError:
        # Если файл не найден, отправляем текстовое сообщение
        sent_message = await update.message.reply_text(
            caption,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML
        )
    except Exception as e:
        logger.error(f"Ошибка при отправке изображения: {e}")
        # В случае ошибки отправляем текстовое сообщение
        sent_message = await update.message.reply_text(
            caption,
            reply_markup=reply_markup,
            parse_mode=ParseMode.HTML
        )
    
    # Сохраняем ID отправленного сообщения
    user_messages[user_id] = sent_message.message_id


# ==================== АДМИН-ПАНЕЛЬ ====================

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Админ-панель"""
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    if not is_admin(user_id):
        await update.message.reply_text("❌ У вас нет доступа к админ-панели.")
        return
    
    # Удаляем предыдущее сообщение
    await delete_previous_message(user_id, chat_id, context)
    
    keyboard = [
        [InlineKeyboardButton("📢 Управление каналами", callback_data="admin_channels")],
        [InlineKeyboardButton("🔗 Управление ссылками", callback_data="admin_links")],
        [InlineKeyboardButton("📁 Управление файлами", callback_data="admin_files")],
        [InlineKeyboardButton("👥 Управление админами", callback_data="admin_admins")],
        [InlineKeyboardButton("📨 Рассылка", callback_data="admin_broadcast")],
        [InlineKeyboardButton("🔙 Главное меню", callback_data="main_menu")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = (
        "🔐 <b>Админ-панель</b>\n\n"
        "Выберите действие:"
    )
    
    sent_message = await update.message.reply_text(
        text,
        reply_markup=reply_markup,
        parse_mode=ParseMode.HTML
    )
    
    user_messages[user_id] = sent_message.message_id


async def admin_channels_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню управления каналами"""
    query = update.callback_query
    user_id = query.from_user.id
    
    if not is_admin(user_id):
        await query.answer("❌ У вас нет доступа", show_alert=True)
        return
    
    await query.answer()
    
    data = load_data()
    channels = data.get('channel_ids', [])
    
    keyboard = []
    for i, channel_id in enumerate(channels, 1):
        keyboard.append([InlineKeyboardButton(
            f"📢 Канал {i} (ID: {channel_id})",
            callback_data=f"admin_channel_edit_{i}"
        )])
    
    keyboard.extend([
        [InlineKeyboardButton("➕ Добавить канал", callback_data="admin_channel_add")],
        [InlineKeyboardButton("🔙 Назад", callback_data="admin_panel")]
    ])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = (
        "📢 <b>Управление каналами</b>\n\n"
        f"Текущие каналы: {len(channels)}\n\n"
        "Выберите канал для редактирования или добавьте новый:"
    )
    
    await query.message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)


async def admin_links_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню управления ссылками"""
    query = update.callback_query
    user_id = query.from_user.id
    
    if not is_admin(user_id):
        await query.answer("❌ У вас нет доступа", show_alert=True)
        return
    
    await query.answer()
    
    data = load_data()
    links = data.get('channel_links', [])
    
    keyboard = []
    for i, link in enumerate(links, 1):
        keyboard.append([InlineKeyboardButton(
            f"🔗 Ссылка {i}",
            callback_data=f"admin_link_edit_{i}"
        )])
    
    keyboard.extend([
        [InlineKeyboardButton("➕ Добавить ссылку", callback_data="admin_link_add")],
        [InlineKeyboardButton("🔙 Назад", callback_data="admin_panel")]
    ])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = (
        "🔗 <b>Управление ссылками</b>\n\n"
        f"Текущие ссылки: {len(links)}\n\n"
        "Выберите ссылку для редактирования или добавьте новую:"
    )
    
    await query.message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)


async def admin_files_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню управления файлами"""
    query = update.callback_query
    user_id = query.from_user.id
    
    if not is_admin(user_id):
        await query.answer("❌ У вас нет доступа", show_alert=True)
        return
    
    await query.answer()
    
    data = load_data()
    file_url = data.get('file_url', FILE_URL)
    
    keyboard = [
        [InlineKeyboardButton("📝 Изменить ссылку на файл", callback_data="admin_file_edit")],
        [InlineKeyboardButton("📤 Загрузить файл", callback_data="admin_file_upload")],
        [InlineKeyboardButton("🔙 Назад", callback_data="admin_panel")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = (
        "📁 <b>Управление файлами</b>\n\n"
        f"Текущая ссылка:\n<code>{file_url}</code>\n\n"
        "Выберите действие:"
    )
    
    await query.message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)


async def admin_admins_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню управления администраторами"""
    query = update.callback_query
    user_id = query.from_user.id
    
    if not is_admin(user_id):
        try:
            await query.answer("❌ У вас нет доступа", show_alert=True)
        except:
            pass
        return
    
    try:
        await query.answer()
    except:
        pass
    
    data = load_data()
    admins = data.get('admins', [])
    
    keyboard = []
    for admin_id in admins:
        try:
            user = await context.bot.get_chat(admin_id)
            username = user.username if user.username else (user.first_name or f"ID: {admin_id}")
            display_name = f"👤 {username}"
            if admin_id == user_id:
                display_name += " (Вы)"
            keyboard.append([InlineKeyboardButton(
                display_name,
                callback_data=f"admin_remove_{admin_id}"
            )])
        except Exception as e:
            logger.warning(f"Не удалось получить информацию о пользователе {admin_id}: {e}")
            display_name = f"👤 ID: {admin_id}"
            if admin_id == user_id:
                display_name += " (Вы)"
            keyboard.append([InlineKeyboardButton(
                display_name,
                callback_data=f"admin_remove_{admin_id}"
            )])
    
    keyboard.extend([
        [InlineKeyboardButton("➕ Добавить админа", callback_data="admin_add")],
        [InlineKeyboardButton("🔄 Обновить", callback_data="admin_admins")],
        [InlineKeyboardButton("🔙 Назад", callback_data="admin_panel")]
    ])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = (
        "👥 <b>Управление администраторами</b>\n\n"
        f"Текущих админов: <b>{len(admins)}</b>\n\n"
        "Выберите админа для удаления или добавьте нового:"
    )
    
    try:
        await query.message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    except Exception as e:
        logger.warning(f"Не удалось обновить сообщение: {e}")
        # Если не удалось обновить, отправляем новое
        try:
            sent_msg = await query.message.reply_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
            try:
                await query.message.delete()
            except:
                pass
        except:
            pass


async def admin_broadcast_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Меню рассылки"""
    query = update.callback_query
    user_id = query.from_user.id
    
    if not is_admin(user_id):
        await query.answer("❌ У вас нет доступа", show_alert=True)
        return
    
    await query.answer()
    
    # Получаем количество пользователей
    users = get_all_users()
    users_count = len(users)
    
    keyboard = [
        [InlineKeyboardButton("📨 Начать рассылку", callback_data="admin_broadcast_start")],
        [InlineKeyboardButton("🔙 Назад", callback_data="admin_panel")]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    text = (
        "📨 <b>Рассылка</b>\n\n"
        f"👥 Пользователей в базе: <b>{users_count}</b>\n\n"
        "Отправьте сообщение, которое хотите разослать всем пользователям.\n\n"
        "Нажмите кнопку ниже, чтобы начать:"
    )
    
    await query.message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)


async def admin_callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик callback для админ-панели"""
    query = update.callback_query
    
    if not query:
        return
    
    user_id = query.from_user.id
    chat_id = query.message.chat_id
    
    if not is_admin(user_id):
        try:
            await query.answer("❌ У вас нет доступа", show_alert=True)
        except Exception as e:
            logger.warning(f"Ошибка при ответе на callback query: {e}")
        return
    
    # Пытаемся ответить на callback, игнорируем ошибки если запрос уже обработан
    try:
        await query.answer()
    except Exception as e:
        logger.warning(f"Ошибка при ответе на callback query: {e}")
        # Продолжаем выполнение, даже если не удалось ответить
    
    data = query.data
    
    if data == "admin_panel":
        keyboard = [
            [InlineKeyboardButton("📢 Управление каналами", callback_data="admin_channels")],
            [InlineKeyboardButton("🔗 Управление ссылками", callback_data="admin_links")],
            [InlineKeyboardButton("📁 Управление файлами", callback_data="admin_files")],
            [InlineKeyboardButton("👥 Управление админами", callback_data="admin_admins")],
            [InlineKeyboardButton("📨 Рассылка", callback_data="admin_broadcast")],
            [InlineKeyboardButton("🔙 Главное меню", callback_data="main_menu")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        text = "🔐 <b>Админ-панель</b>\n\nВыберите действие:"
        await query.message.edit_text(text, reply_markup=reply_markup, parse_mode=ParseMode.HTML)
    
    elif data == "admin_channels":
        await admin_channels_menu(update, context)
    
    elif data == "admin_links":
        await admin_links_menu(update, context)
    
    elif data == "admin_files":
        await admin_files_menu(update, context)
    
    elif data == "admin_admins":
        await admin_admins_menu(update, context)
    
    elif data == "admin_broadcast":
        await admin_broadcast_menu(update, context)
    
    elif data.startswith("admin_channel_add"):
        admin_states[user_id] = "add_channel"
        await query.message.edit_text(
            "➕ <b>Добавление канала</b>\n\n"
            "Отправьте ID канала (например: -1001234567890):",
            parse_mode=ParseMode.HTML
        )
    
    elif data.startswith("admin_link_edit_"):
        link_index = int(data.split("_")[-1]) - 1
        data_obj = load_data()
        links = data_obj.get('channel_links', [])
        if 0 <= link_index < len(links):
            admin_states[user_id] = f"edit_link_{link_index}"
            await query.message.edit_text(
                f"✏️ <b>Редактирование ссылки</b>\n\n"
                f"Текущая ссылка: {links[link_index]}\n\n"
                f"Отправьте новую ссылку или 'удалить' для удаления:",
                parse_mode=ParseMode.HTML
            )
    
    elif data.startswith("admin_link_add"):
        admin_states[user_id] = "add_link"
        await query.message.edit_text(
            "➕ <b>Добавление ссылки</b>\n\n"
            "Отправьте ссылку на канал (например: https://t.me/channel):",
            parse_mode=ParseMode.HTML
        )
    
    elif data.startswith("admin_file_edit"):
        admin_states[user_id] = "edit_file_url"
        await query.message.edit_text(
            "📝 <b>Изменение ссылки на файл</b>\n\n"
            "Отправьте новую ссылку на файл:",
            parse_mode=ParseMode.HTML
        )
    
    elif data.startswith("admin_file_upload"):
        admin_states[user_id] = "upload_file"
        await query.message.edit_text(
            "📤 <b>Загрузка файла</b>\n\n"
            "Отправьте файл, который хотите использовать:",
            parse_mode=ParseMode.HTML
        )
    
    elif data.startswith("admin_add"):
        admin_states[user_id] = "add_admin"
        try:
            await query.message.edit_text(
                "➕ <b>Добавление администратора</b>\n\n"
                "Отправьте одним из способов:\n"
                "• ID пользователя (число)\n"
                "• Переслать сообщение от пользователя\n"
                "• Ответить на сообщение пользователя\n\n"
                "Для отмены отправьте /admin",
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            logger.warning(f"Не удалось обновить сообщение: {e}")
            try:
                sent_msg = await query.message.reply_text(
                    "➕ <b>Добавление администратора</b>\n\n"
                    "Отправьте одним из способов:\n"
                    "• ID пользователя (число)\n"
                    "• Переслать сообщение от пользователя\n"
                    "• Ответить на сообщение пользователя\n\n"
                    "Для отмены отправьте /admin",
                    parse_mode=ParseMode.HTML
                )
                try:
                    await query.message.delete()
                except:
                    pass
            except:
                pass
    
    elif data.startswith("admin_remove_"):
        admin_id = int(data.split("_")[-1])
        
        # Нельзя удалить самого себя
        if admin_id == user_id:
            try:
                await query.answer("❌ Вы не можете удалить самого себя", show_alert=True)
            except:
                pass
            return
        
        if remove_admin(admin_id):
            try:
                await query.answer("✅ Администратор удален", show_alert=True)
            except:
                pass
            await admin_admins_menu(update, context)
        else:
            try:
                await query.answer("❌ Ошибка при удалении", show_alert=True)
            except:
                pass
    
    elif data.startswith("admin_channel_edit_"):
        channel_index = int(data.split("_")[-1]) - 1
        data_obj = load_data()
        channels = data_obj.get('channel_ids', [])
        if 0 <= channel_index < len(channels):
            admin_states[user_id] = f"edit_channel_{channel_index}"
            await query.message.edit_text(
                f"✏️ <b>Редактирование канала</b>\n\n"
                f"Текущий ID: {channels[channel_index]}\n\n"
                f"Отправьте новый ID канала или 'удалить' для удаления:",
                parse_mode=ParseMode.HTML
            )
    
    elif data.startswith("admin_broadcast_start"):
        admin_states[user_id] = "broadcast"
        await query.message.edit_text(
            "📨 <b>Рассылка</b>\n\n"
            "Отправьте сообщение, которое хотите разослать всем пользователям:",
            parse_mode=ParseMode.HTML
        )


async def handle_admin_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик сообщений для админ-панели"""
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id
    
    if not is_admin(user_id):
        return
    
    state = admin_states.get(user_id)
    
    if not state:
        return
    
    message = update.message
    
    if state == "add_channel":
        try:
            channel_id = int(message.text)
            data = load_data()
            channels = data.get('channel_ids', [])
            if channel_id not in channels:
                channels.append(channel_id)
                data['channel_ids'] = channels
                if save_data(data):
                    admin_states[user_id] = None
                    await message.reply_text(f"✅ Канал {channel_id} добавлен!")
                    await admin_channels_menu(update, context)
                else:
                    await message.reply_text("❌ Ошибка при сохранении")
            else:
                await message.reply_text("❌ Этот канал уже добавлен")
        except ValueError:
            await message.reply_text("❌ Неверный формат ID канала")
    
    elif state.startswith("edit_channel_"):
        try:
            channel_index = int(state.split("_")[-1])
            text = message.text.lower()
            if text == "удалить":
                data = load_data()
                channels = data.get('channel_ids', [])
                if 0 <= channel_index < len(channels):
                    removed = channels.pop(channel_index)
                    data['channel_ids'] = channels
                    if save_data(data):
                        admin_states[user_id] = None
                        await message.reply_text(f"✅ Канал {removed} удален!")
                        await admin_channels_menu(update, context)
                    else:
                        await message.reply_text("❌ Ошибка при сохранении")
            else:
                channel_id = int(message.text)
                data = load_data()
                channels = data.get('channel_ids', [])
                if 0 <= channel_index < len(channels):
                    channels[channel_index] = channel_id
                    data['channel_ids'] = channels
                    if save_data(data):
                        admin_states[user_id] = None
                        await message.reply_text(f"✅ Канал обновлен на {channel_id}!")
                        await admin_channels_menu(update, context)
                    else:
                        await message.reply_text("❌ Ошибка при сохранении")
        except ValueError:
            await message.reply_text("❌ Неверный формат ID канала")
    
    elif state.startswith("edit_link_"):
        link_index = int(state.split("_")[-1])
        text = message.text.lower()
        if text == "удалить":
            data = load_data()
            links = data.get('channel_links', [])
            if 0 <= link_index < len(links):
                removed = links.pop(link_index)
                data['channel_links'] = links
                if save_data(data):
                    admin_states[user_id] = None
                    await message.reply_text(f"✅ Ссылка удалена!")
                    await admin_links_menu(update, context)
                else:
                    await message.reply_text("❌ Ошибка при сохранении")
        else:
            link = message.text
            if link.startswith("http"):
                data = load_data()
                links = data.get('channel_links', [])
                if 0 <= link_index < len(links):
                    links[link_index] = link
                    data['channel_links'] = links
                    if save_data(data):
                        admin_states[user_id] = None
                        await message.reply_text(f"✅ Ссылка обновлена!")
                        await admin_links_menu(update, context)
                    else:
                        await message.reply_text("❌ Ошибка при сохранении")
            else:
                await message.reply_text("❌ Неверный формат ссылки")
    
    elif state == "add_link":
        link = message.text
        if link.startswith("http"):
            data = load_data()
            links = data.get('channel_links', [])
            if link not in links:
                links.append(link)
                data['channel_links'] = links
                if save_data(data):
                    admin_states[user_id] = None
                    await message.reply_text(f"✅ Ссылка добавлена!")
                    await admin_links_menu(update, context)
                else:
                    await message.reply_text("❌ Ошибка при сохранении")
            else:
                await message.reply_text("❌ Эта ссылка уже добавлена")
        else:
            await message.reply_text("❌ Неверный формат ссылки")
    
    elif state == "edit_file_url":
        file_url = message.text
        if file_url.startswith("http"):
            data = load_data()
            data['file_url'] = file_url
            if save_data(data):
                admin_states[user_id] = None
                await message.reply_text("✅ Ссылка на файл обновлена!")
                await admin_files_menu(update, context)
            else:
                await message.reply_text("❌ Ошибка при сохранении")
        else:
            await message.reply_text("❌ Неверный формат ссылки")
    
    elif state == "add_admin":
        try:
            admin_id = None
            
            # Проверяем пересланное сообщение
            if hasattr(message, 'forward_from') and message.forward_from:
                admin_id = message.forward_from.id
            elif hasattr(message, 'forward_from_chat') and message.forward_from_chat:
                # Если переслано из канала/группы, берем отправителя оригинального сообщения
                if message.forward_from_chat.type in ['channel', 'group']:
                    await message.reply_text("❌ Нельзя добавить канал или группу как администратора. Отправьте ID пользователя или перешлите сообщение от пользователя.")
                    return
            elif hasattr(message, 'reply_to_message') and message.reply_to_message:
                # Если ответ на сообщение, берем ID отправителя
                if hasattr(message.reply_to_message, 'from_user') and message.reply_to_message.from_user:
                    admin_id = message.reply_to_message.from_user.id
            
            # Если не нашли через пересылку, пытаемся получить из текста
            if admin_id is None:
                if hasattr(message, 'text') and message.text and message.text.strip().isdigit():
                    admin_id = int(message.text.strip())
                else:
                    await message.reply_text(
                        "❌ <b>Неверный формат</b>\n\n"
                        "Отправьте:\n"
                        "• ID пользователя (число)\n"
                        "• Переслать сообщение от пользователя\n"
                        "• Ответить на сообщение пользователя",
                        parse_mode=ParseMode.HTML
                    )
                    return
            
            if add_admin(admin_id):
                admin_states[user_id] = None
                try:
                    user_info = await context.bot.get_chat(admin_id)
                    username = user_info.username if user_info.username else f"ID: {admin_id}"
                    await message.reply_text(f"✅ Администратор <b>{username}</b> (ID: {admin_id}) добавлен!", parse_mode=ParseMode.HTML)
                except:
                    await message.reply_text(f"✅ Администратор (ID: {admin_id}) добавлен!")
                await admin_admins_menu(update, context)
            else:
                await message.reply_text("❌ Этот пользователь уже является администратором")
        except ValueError:
            await message.reply_text(
                "❌ <b>Неверный формат ID</b>\n\n"
                "Отправьте:\n"
                "• ID пользователя (число)\n"
                "• Переслать сообщение от пользователя\n"
                "• Ответить на сообщение пользователя",
                parse_mode=ParseMode.HTML
            )
        except Exception as e:
            logger.error(f"Ошибка при добавлении администратора: {e}")
            await message.reply_text(
                f"❌ <b>Ошибка при добавлении администратора</b>\n\n"
                f"Попробуйте отправить ID пользователя числом.\n\n"
                f"Детали: {str(e)}",
                parse_mode=ParseMode.HTML
            )
    
    elif state == "upload_file":
        if message.document:
            file = await context.bot.get_file(message.document.file_id)
            # Сохраняем информацию о файле
            data = load_data()
            data['file_id'] = message.document.file_id
            data['file_name'] = message.document.file_name
            if save_data(data):
                admin_states[user_id] = None
                await message.reply_text("✅ Файл загружен и сохранен!")
                await admin_files_menu(update, context)
            else:
                await message.reply_text("❌ Ошибка при сохранении")
        else:
            await message.reply_text("❌ Пожалуйста, отправьте файл")
    
    elif state == "broadcast":
        admin_states[user_id] = None
        
        # Получаем всех пользователей
        users = get_all_users()
        
        if not users:
            await message.reply_text(
                "❌ <b>Нет пользователей для рассылки</b>\n\n"
                "Пока нет пользователей, которые взаимодействовали с ботом.",
                parse_mode=ParseMode.HTML
            )
            await admin_broadcast_menu(update, context)
            return
        
        # Отправляем сообщение о начале рассылки
        status_msg = await message.reply_text(
            f"📨 <b>Рассылка начата</b>\n\n"
            f"Пользователей для рассылки: {len(users)}\n"
            f"Отправка сообщений...",
            parse_mode=ParseMode.HTML
        )
        
        sent_count = 0
        failed_count = 0
        
        # Копируем сообщение для рассылки
        broadcast_text = message.text or message.caption or ""
        broadcast_photo = None
        broadcast_document = None
        
        if message.photo:
            broadcast_photo = message.photo[-1].file_id
        elif message.document:
            broadcast_document = message.document.file_id
        
        # Отправляем сообщение всем пользователям
        for user_id_target in users:
            try:
                if broadcast_photo:
                    # Отправляем фото
                    await context.bot.send_photo(
                        chat_id=user_id_target,
                        photo=broadcast_photo,
                        caption=broadcast_text,
                        parse_mode=ParseMode.HTML if broadcast_text else None
                    )
                elif broadcast_document:
                    # Отправляем документ
                    await context.bot.send_document(
                        chat_id=user_id_target,
                        document=broadcast_document,
                        caption=broadcast_text,
                        parse_mode=ParseMode.HTML if broadcast_text else None
                    )
                else:
                    # Отправляем текстовое сообщение
                    await context.bot.send_message(
                        chat_id=user_id_target,
                        text=broadcast_text,
                        parse_mode=ParseMode.HTML
                    )
                sent_count += 1
            except Exception as e:
                failed_count += 1
                logger.warning(f"Не удалось отправить сообщение пользователю {user_id_target}: {e}")
                # Удаляем пользователя из списка, если он заблокировал бота
                if "blocked" in str(e).lower() or "chat not found" in str(e).lower():
                    data = load_data()
                    users_list = data.get('users', [])
                    if user_id_target in users_list:
                        users_list.remove(user_id_target)
                        data['users'] = users_list
                        save_data(data)
        
        # Обновляем статус рассылки
        await status_msg.edit_text(
            f"✅ <b>Рассылка завершена!</b>\n\n"
            f"📊 Статистика:\n"
            f"✅ Отправлено: {sent_count}\n"
            f"❌ Ошибок: {failed_count}\n"
            f"👥 Всего пользователей: {len(users)}",
            parse_mode=ParseMode.HTML
        )
        
        # Возвращаемся в меню рассылки через 3 секунды
        await asyncio.sleep(3)
        await admin_broadcast_menu(update, context)


def main():
    """Основная функция запуска бота"""
    # Получаем токен из переменной окружения
    token = os.getenv("BOT_TOKEN")
    
    # Запасной вариант - токен из кода (если .env файл не создан)
    if not token:
        token = "7543353125:AAGfUk46smYTL6cfNFt2iuexEJaVBWNXGDI"
        logger.warning("BOT_TOKEN не найден в .env файле. Используется токен из кода.")
        logger.info("Рекомендуется создать файл .env с токеном для безопасности.")
    
    if not token:
        logger.error("BOT_TOKEN не установлен! Установите переменную окружения BOT_TOKEN.")
        return
    
    # Создаем приложение с установкой меню команд
    async def post_init(app: Application) -> None:
        """Устанавливает меню команд после инициализации"""
        commands = [
            BotCommand("start", "🚀 Запустить бота"),
            BotCommand("admin", "🔐 Админ-панель (только для администраторов)")
        ]
        await app.bot.set_my_commands(commands)
        logger.info("Меню команд установлено")
    
    application = Application.builder().token(token).post_init(post_init).build()
    
    # Регистрируем обработчики
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("admin", admin_panel))
    application.add_handler(CallbackQueryHandler(button_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_handler(MessageHandler(filters.Document.ALL | filters.PHOTO, handle_admin_message))
    
    # Запускаем бота
    logger.info("Бот запущен...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()

