import logging
import asyncio
from datetime import datetime

from telegram import Update, ReplyKeyboardRemove
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, ContextTypes, filters
)

from config import BOT_TOKEN, ADMIN_ID, CASE_PRICE, COOLDOWN_SECONDS
from database import db
from keyboards import (
    get_main_menu, get_inventory_keyboard, get_item_actions_keyboard,
    get_confirmation_keyboard, get_channel_keyboard, get_support_keyboard,
    get_admin_keyboard, get_withdrawal_actions_keyboard
)
from utils import (
    validate_username, open_case, format_profile,
    format_inventory_item, format_withdrawal_request, check_cooldown
)

# Настройка логирования
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояния для ConversationHandler
REGISTER_NAME = 1

# Команда /start
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик команды /start"""
    user = update.effective_user
    user_id = user.id
    
    logger.info(f"Пользователь {user_id} запустил бота")
    
    # Проверяем, зарегистрирован ли пользователь
    if db.user_exists(user_id):
        # Пользователь уже зарегистрирован
        await update.message.reply_text(
            f"👋 С возвращением, {user.first_name}!\n"
            f"Добро пожаловать в <b>Ghost FluX Casino</b>! 🌌\n\n"
            f"Используйте кнопки меню для игры.",
            reply_markup=get_main_menu(),
            parse_mode="HTML"
        )
        
        # Реклама канала (раз в 5 запусков)
        if user_id % 5 == 0:
            await update.message.reply_text(
                "📢 <b>Подпишитесь на наш канал!</b>\n"
                "Там самые свежие новости и обновления бота!",
                reply_markup=get_channel_keyboard(),
                parse_mode="HTML"
            )
    else:
        # Новый пользователь - регистрация
        await update.message.reply_text(
            f"👋 Привет, {user.first_name}!\n"
            f"Добро пожаловать в <b>Ghost FluX Casino</b>! 🌌\n\n"
            f"📝 Для начала игры нужно пройти быструю регистрацию.\n"
            f"<b>Придумайте уникальное имя:</b>\n"
            f"• От 4 до 10 символов\n"
            f"• Только английские буквы\n"
            f"• Только нижний регистр\n\n"
            f"Пример: <code>ghost</code>, <code>fluxer</code>, <code>casinoking</code>\n\n"
            f"<i>Введите ваше уникальное имя:</i>",
            parse_mode="HTML",
            reply_markup=ReplyKeyboardRemove()
        )
        return REGISTER_NAME

async def register_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка ввода уникального имени"""
    user = update.effective_user
    username_input = update.message.text.strip().lower()
    
    # Валидация имени
    is_valid, message = validate_username(username_input)
    
    if not is_valid:
        await update.message.reply_text(
            f"❌ {message}\n\n"
            f"Попробуйте еще раз. Пример: <code>ghost123</code>",
            parse_mode="HTML"
        )
        return REGISTER_NAME
    
    # Регистрация пользователя
    success = db.register_user(
        user_id=user.id,
        tg_username=user.username,
        unique_name=username_input
    )
    
    if success:
        await update.message.reply_text(
            f"✅ <b>Регистрация успешна!</b>\n\n"
            f"Ваше уникальное имя: <code>{username_input}</code>\n\n"
            f"⚠️ <b>Запомните это имя!</b> По нему администратор будет "
            f"пополнять ваш баланс.\n\n"
            f"Теперь вы можете играть в казино Ghost FluX! 🎰\n\n"
            f"📢 <b>Обязательно подпишитесь на наш канал:</b>",
            parse_mode="HTML",
            reply_markup=get_channel_keyboard()
        )
        
        # Основное меню
        await asyncio.sleep(2)
        await update.message.reply_text(
            "👇 Используйте кнопки меню для игры:",
            reply_markup=get_main_menu()
        )
        
        # Логируем регистрация
        logger.info(f"Зарегистрирован новый пользователь: {user.id} - {username_input}")
        
        # Уведомляем админа
        try:
            await context.bot.send_message(
                ADMIN_ID,
                f"👤 Новый пользователь!\n"
                f"ID: {user.id}\n"
                f"TG: @{user.username}\n"
                f"Unique: {username_input}"
            )
        except:
            pass
        
        return ConversationHandler.END
    else:
        await update.message.reply_text(
            f"❌ Имя <code>{username_input}</code> уже занято!\n"
            f"Пожалуйста, придумайте другое уникальное имя:",
            parse_mode="HTML"
        )
        return REGISTER_NAME

async def cancel_registration(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена регистрации"""
    await update.message.reply_text(
        "Регистрация отменена. Используйте /start чтобы начать заново.",
        reply_markup=get_main_menu()
    )
    return ConversationHandler.END

# Обработчики кнопок главного меню
async def handle_open_case(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка кнопки 'Открыть кейс'"""
    user_id = update.effective_user.id
    
    # Проверяем зарегистрирован ли пользователь
    if not db.user_exists(user_id):
        await update.message.reply_text(
            "Сначала зарегистрируйтесь через /start",
            reply_markup=get_main_menu()
        )
        return
    
    # Проверяем баланс
    balance = db.get_balance(user_id)
    if balance < CASE_PRICE:
        await update.message.reply_text(
            f"❌ Недостаточно звезд!\n"
            f"Нужно: {CASE_PRICE}⭐\n"
            f"Ваш баланс: {balance}⭐\n\n"
            f"Для пополнения обратитесь к администратору.",
            reply_markup=get_main_menu()
        )
        return
    
    # Проверяем задержку
    last_time = db.check_cooldown(user_id)
    can_open, wait_time = check_cooldown(last_time)
    
    if not can_open:
        await update.message.reply_text(
            f"⏳ Подождите {wait_time} секунд перед следующим открытием!",
            reply_markup=get_main_menu()
        )
        return
    
    # Обновляем время последнего открытия
    db.update_cooldown(user_id)
    
    # Снимаем звезды за кейс
    db.update_balance(user_id, -CASE_PRICE)
    
    # Открываем кейс с правильными шансами
    item_name, emoji, price = open_case()
    
    # Форматируем название для отображения
    display_name = item_name.replace('_', ' ').title()
    if item_name == "NFT_GIFT":
        display_name = "NFT GIFT 🧿"
        emoji = "🧿"
    
    # Отправляем сообщение об открытии
    await update.message.reply_text(
        "🎰 Открываем кейс...",
        reply_markup=get_main_menu()
    )
    
    # Небольшая пауза для эффекта
    await asyncio.sleep(1)
    
    # Формируем результат
    result_text = (
        f"🎉 <b>Поздравляем!</b>\n\n"
        f"Вы выиграли: {emoji} <b>{display_name}</b>\n"
    )
    
    if "_stars" in item_name:
        # Если выиграли звезды
        stars_won = int(item_name.split('_')[0])
        db.update_balance(user_id, stars_won)
        new_balance = db.get_balance(user_id)
        
        result_text += (
            f"💰 +{stars_won} звезд\n"
            f"💎 Ваш баланс: {new_balance}⭐"
        )
        
        # Записываем транзакцию
        db.cursor.execute('''
            INSERT INTO transactions (user_id, type, amount, details)
            VALUES (?, 'case_open', ?, ?)
        ''', (user_id, stars_won - CASE_PRICE, f"Won {stars_won} stars from case"))
        db.connection.commit()
        
    else:
        # Если выиграли предмет
        inventory_id = db.add_to_inventory(user_id, display_name)
        new_balance = db.get_balance(user_id)
        
        result_text += (
            f"💰 Цена предмета: {price}⭐\n"
            f"💎 Ваш баланс: {new_balance}⭐\n\n"
            f"🎒 Предмет добавлен в ваш инвентарь!"
        )
        
        # Записываем транзакцию
        db.cursor.execute('''
            INSERT INTO transactions (user_id, type, amount, details)
            VALUES (?, 'case_open', ?, ?)
        ''', (user_id, -CASE_PRICE, f"Won {display_name} from case"))
        db.connection.commit()
    
    # Отправляем РЕЗУЛЬТАТ как НОВОЕ сообщение
    await update.message.reply_text(
        result_text,
        parse_mode="HTML",
        reply_markup=get_main_menu()
    )

async def handle_profile(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка кнопки 'Мой профиль'"""
    user_id = update.effective_user.id
    
    if not db.user_exists(user_id):
        await update.message.reply_text(
            "Сначала зарегистрируйтесь через /start",
            reply_markup=get_main_menu()
        )
        return
    
    user_data = db.get_user(user_id)
    if user_data:
        profile_text = format_profile(user_data)
        await update.message.reply_text(
            profile_text,
            parse_mode="HTML",
            reply_markup=get_main_menu()
        )

async def handle_inventory(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка кнопки 'Мой инвентарь'"""
    user_id = update.effective_user.id
    
    if not db.user_exists(user_id):
        await update.message.reply_text(
            "Сначала зарегистрируйтесь через /start",
            reply_markup=get_main_menu()
        )
        return
    
    items = db.get_inventory(user_id)
    
    if not items:
        await update.message.reply_text(
            "🎒 <b>Ваш инвентарь пуст</b>\n\n"
            "Открывайте кейсы, чтобы получить предметы!",
            parse_mode="HTML",
            reply_markup=get_main_menu()
        )
        return
    
    await update.message.reply_text(
        f"🎒 <b>Ваш инвентарь</b>\n"
        f"Всего предметов: {len(items)}\n\n"
        f"👇 Выберите предмет для действий:",
        parse_mode="HTML",
        reply_markup=get_inventory_keyboard(items)
    )

async def handle_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка кнопки 'Наш канал'"""
    await update.message.reply_text(
        "📢 <b>Ghost FluX Channel</b>\n\n"
        "Подпишитесь на наш канал, чтобы быть в курсе всех новостей "
        "и обновлений бота! 🌌",
        parse_mode="HTML",
        reply_markup=get_channel_keyboard()
    )

async def handle_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка кнопки 'Помощь'"""
    help_text = (
        "🆘 <b>Ghost FluX Casino - Помощь</b>\n\n"
        "🎰 <b>Как играть:</b>\n"
        "1. Зарегистрируйтесь через /start\n"
        "2. Пополните баланс у администратора\n"
        f"3. Открывайте кейсы за {CASE_PRICE}⭐\n"
        "4. Выигрывайте призы и предметы!\n\n"
        
        "💰 <b>Пополнение баланса:</b>\n"
        "50⭐ = 80₽\n"
        "100⭐ = 160₽\n"
        "200⭐ = 320₽\n\n"
        "Для пополнения напишите администратору @KXKXKXKXKXKXKXKXKXKXK\n\n"
        
        "🎁 <b>Что можно выиграть:</b>\n"
        "• Звезды (5⭐, 10⭐)\n"
        "• Подарки (от 15⭐ до 100⭐)\n"
        "• Редкий NFT GIFT (300-1000⭐)\n\n"
        
        "🎒 <b>Инвентарь:</b>\n"
        "• Продавайте предметы по базовой цене\n"
        "• Выводите предметы через заявку\n"
        "• NFT можно только вывести\n\n"
        
        "📢 <b>Наш канал:</b> @Ghost_FluX\n"
        "💬 <b>Поддержка:</b> @KXKXKXKXKXKXKXKXKXKXK"
    )
    
    await update.message.reply_text(
        help_text,
        parse_mode="HTML",
        reply_markup=get_main_menu()
    )

# Обработчики callback-запросов (кнопки в сообщениях)
async def handle_callback_query(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик нажатий на inline-кнопки"""
    query = update.callback_query
    await query.answer()
    
    user_id = update.effective_user.id
    data = query.data
    
    # Просмотр предмета
    if data.startswith("view_"):
        item_id = int(data.split("_")[1])
        await show_item_details(query, user_id, item_id)
    
    # Продажа предмета
    elif data.startswith("sell_"):
        item_id = int(data.split("_")[1])
        await confirm_sell_item(query, user_id, item_id)
    
    # Вывод предмета
    elif data.startswith("withdraw_"):
        item_id = int(data.split("_")[1])
        await confirm_withdraw_item(query, user_id, item_id)
    
    # Подтверждение действий
    elif data.startswith("confirm_"):
        parts = data.split("_")
        action = parts[1]
        item_id = int(parts[2])
        await execute_action(query, user_id, action, item_id, context)
    
    # Отмена действий
    elif data.startswith("cancel_"):
        await query.edit_message_text(
            "❌ Действие отменено",
            reply_markup=None  # Очищаем кнопки
        )
    
    # Навигация
    elif data == "back_to_inventory":
        await back_to_inventory(query, user_id)
    elif data == "back_to_menu":
        await query.edit_message_text(
            "Возвращаемся в меню...",
            reply_markup=None
        )
        # Отправляем новое сообщение с меню
        await query.message.reply_text(
            "👇 Главное меню:",
            reply_markup=get_main_menu()
        )
    
    # Админ-панель
    elif user_id == ADMIN_ID and data == "admin_panel":
        await show_admin_panel(query)
    elif user_id == ADMIN_ID and data == "admin_withdrawals":
        await show_admin_withdrawals(query, context)
    elif user_id == ADMIN_ID and data.startswith("admin_approve_"):
        withdrawal_id = int(data.split("_")[2])
        await approve_withdrawal(query, withdrawal_id, context)

async def show_item_details(query, user_id, item_id):
    """Показать детали предмета"""
    # Получаем данные предмета из инвентаря
    db.cursor.execute('''
        SELECT i.name, i.emoji, i.base_price, ui.status
        FROM user_inventory ui
        JOIN items i ON ui.item_id = i.id
        WHERE ui.id = ? AND ui.user_id = ? AND ui.status = 'inventory'
    ''', (item_id, user_id))
    
    item_data = db.cursor.fetchone()
    
    if not item_data:
        await query.edit_message_text(
            "❌ Предмет не найден или уже продан/выведен",
            reply_markup=None
        )
        return
    
    name, emoji, base_price, status = item_data
    
    # Форматируем текст
    item_text = format_inventory_item((item_id, name, emoji, base_price, status, None))
    item_text += "\n\n👇 Выберите действие:"
    
    await query.edit_message_text(
        item_text,
        parse_mode="HTML",
        reply_markup=get_item_actions_keyboard(item_id, name)
    )

async def confirm_sell_item(query, user_id, item_id):
    """Подтверждение продажи предмета"""
    # Получаем данные для расчета цены
    db.cursor.execute('''
        SELECT i.name, i.emoji, i.base_price
        FROM user_inventory ui
        JOIN items i ON ui.item_id = i.id
        WHERE ui.id = ? AND ui.user_id = ? AND ui.status = 'inventory'
    ''', (item_id, user_id))
    
    item_data = db.cursor.fetchone()
    
    if not item_data:
        await query.edit_message_text(
            "❌ Предмет не найден",
            reply_markup=None
        )
        return
    
    name, emoji, base_price = item_data
    # Продажа по ровной цене
    sell_price = base_price
    
    confirm_text = (
        f"💰 <b>Продажа предмета</b>\n\n"
        f"{emoji} {name}\n"
        f"Цена продажи: {sell_price}⭐\n\n"
        f"Вы уверены, что хотите продать этот предмет?"
    )
    
    await query.edit_message_text(
        confirm_text,
        parse_mode="HTML",
        reply_markup=get_confirmation_keyboard("sell", item_id)
    )

async def confirm_withdraw_item(query, user_id, item_id):
    """Подтверждение вывода предмета"""
    db.cursor.execute('''
        SELECT i.name, i.emoji, i.base_price
        FROM user_inventory ui
        JOIN items i ON ui.item_id = i.id
        WHERE ui.id = ? AND ui.user_id = ? AND ui.status = 'inventory'
    ''', (item_id, user_id))
    
    item_data = db.cursor.fetchone()
    
    if not item_data:
        await query.edit_message_text(
            "❌ Предмет не найден",
            reply_markup=None
        )
        return
    
    name, emoji, base_price = item_data
    
    if name == "Nft Gift":
        withdraw_text = (
            f"🚀 <b>Вывод NFT GIFT</b>\n\n"
            f"{emoji} {name}\n"
            f"Цена: 300-1000⭐ (определится при выводе)\n\n"
            f"⚠️ <b>Внимание!</b>\n"
            f"• NFT нельзя продать в боте\n"
            f"• Точную цену вы узнаете после вывода\n"
            f"• Вывод может занять до 24 часов\n\n"
            f"Создать заявку на вывод?"
        )
    else:
        withdraw_text = (
            f"🚀 <b>Вывод предмета</b>\n\n"
            f"{emoji} {name}\n"
            f"Цена: {base_price}⭐\n\n"
            f"⚠️ <b>Внимание!</b>\n"
            f"• После подтверждения предмет будет зарезервирован\n"
            f"• Вывод может занять до нескольких часов\n"
            f"• Администратор свяжется с вами\n\n"
            f"Создать заявку на вывод?"
        )
    
    await query.edit_message_text(
        withdraw_text,
        parse_mode="HTML",
        reply_markup=get_confirmation_keyboard("withdraw", item_id)
    )

async def execute_action(query, user_id, action, item_id, context):
    """Выполнение подтвержденного действия"""
    if action == "sell":
        # Продажа предмета
        sell_price = db.sell_item(item_id)
        
        if sell_price:
            new_balance = db.get_balance(user_id)
            # Важно: передаем reply_markup=None для очистки кнопок
            await query.edit_message_text(
                f"✅ <b>Предмет продан!</b>\n\n"
                f"💰 Вы получили: {sell_price}⭐\n"
                f"💎 Ваш баланс: {new_balance}⭐\n\n"
                f"Предмет удален из инвентаря.",
                parse_mode="HTML",
                reply_markup=None  # Очищаем кнопки
            )
        else:
            await query.edit_message_text(
                "❌ Ошибка при продаже предмета",
                parse_mode="HTML",
                reply_markup=None
            )
    
    elif action == "withdraw":
        # Создание заявки на вывод
        success = db.create_withdrawal_request(item_id)
        
        if success:
            # Уведомляем админа
            try:
                # Получаем данные для уведомления
                db.cursor.execute('''
                    SELECT u.unique_name, u.tg_username, i.name, i.emoji
                    FROM user_inventory ui
                    JOIN users u ON ui.user_id = u.user_id
                    JOIN items i ON ui.item_id = i.id
                    WHERE ui.id = ?
                ''', (item_id,))
                
                user_data = db.cursor.fetchone()
                if user_data:
                    unique_name, tg_username, item_name, emoji = user_data
                    
                    await context.bot.send_message(
                        ADMIN_ID,
                        f"🚨 <b>Новая заявка на вывод!</b>\n\n"
                        f"👤 Пользователь: @{tg_username or 'нет'}\n"
                        f"📛 Уникальное имя: <code>{unique_name}</code>\n"
                        f"🎁 Предмет: {emoji} {item_name}\n"
                        f"🆔 ID заявки: <code>{item_id}</code>\n\n"
                        f"Используйте /withdrawals для просмотра заявок",
                        parse_mode="HTML"
                    )
            except Exception as e:
                logger.error(f"Ошибка уведомления админа: {e}")
            
            # Важно: передаем reply_markup=None для очистки кнопок
            await query.edit_message_text(
                f"✅ <b>Заявка на вывод создана!</b>\n\n"
                f"📋 Ваша заявка принята в обработку.\n"
                f"⏳ Вывод может занять до нескольких часов.\n"
                f"📞 Администратор свяжется с вами.\n\n"
                f"Спасибо за игру! 🎰",
                parse_mode="HTML",
                reply_markup=None  # Очищаем кнопки
            )
        else:
            await query.edit_message_text(
                "❌ Ошибка при создании заявки",
                parse_mode="HTML",
                reply_markup=None
            )

async def back_to_inventory(query, user_id):
    """Возврат к списку инвентаря"""
    items = db.get_inventory(user_id)
    
    if not items:
        await query.edit_message_text(
            "🎒 <b>Ваш инвентарь пуст</b>",
            parse_mode="HTML",
            reply_markup=None
        )
        # Отправляем меню
        await query.message.reply_text(
            "👇 Главное меню:",
            reply_markup=get_main_menu()
        )
        return
    
    await query.edit_message_text(
        f"🎒 <b>Ваш инвентарь</b>\n"
        f"Всего предметов: {len(items)}\n\n"
        f"👇 Выберите предмет для действий:",
        parse_mode="HTML",
        reply_markup=get_inventory_keyboard(items)
    )

# Админ-команды
async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /admin для админа"""
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Доступ запрещен")
        return
    
    await update.message.reply_text(
        "⚙️ <b>Админ-панель Ghost FluX</b>\n\n"
        "Выберите действие:",
        parse_mode="HTML",
        reply_markup=get_admin_keyboard()
    )

async def admin_addstars_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /addstars для пополнения баланса"""
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Доступ запрещен")
        return
    
    if len(context.args) != 2:
        await update.message.reply_text(
            "Использование: /addstars <уникальное_имя> <количество_звезд>\n"
            "Пример: /addstars ghost 100"
        )
        return
    
    unique_name = context.args[0]
    try:
        amount = int(context.args[1])
    except ValueError:
        await update.message.reply_text("❌ Неверное количество звезд")
        return
    
    success = db.admin_add_stars(unique_name, amount)
    
    if success:
        # Получаем данные пользователя для уведомления
        db.cursor.execute('''
            SELECT user_id FROM users WHERE unique_name = ?
        ''', (unique_name,))
        user_result = db.cursor.fetchone()
        
        if user_result:
            user_id = user_result[0]
            try:
                await context.bot.send_message(
                    user_id,
                    f"💰 <b>Ваш баланс пополнен!</b>\n\n"
                    f"✅ Начислено: {amount}⭐\n"
                    f"💎 Новый баланс: {db.get_balance(user_id)}⭐\n\n"
                    f"Приятной игры! 🎰",
                    parse_mode="HTML"
                )
            except:
                pass  # Пользователь заблокировал бота
        
        await update.message.reply_text(
            f"✅ Баланс пользователя {unique_name} пополнен на {amount}⭐"
        )
    else:
        await update.message.reply_text(
            f"❌ Пользователь с именем {unique_name} не найден"
        )

async def admin_withdrawals_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /withdrawals для просмотра заявок"""
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Доступ запрещен")
        return
    
    withdrawals = db.get_pending_withdrawals()
    
    if not withdrawals:
        await update.message.reply_text("📭 Нет ожидающих заявок на вывод")
        return
    
    for withdrawal in withdrawals:
        withdrawal_text = format_withdrawal_request(withdrawal)
        withdrawal_id = withdrawal[0]
        
        await update.message.reply_text(
            withdrawal_text,
            parse_mode="HTML",
            reply_markup=get_withdrawal_actions_keyboard(withdrawal_id)
        )

async def show_admin_panel(query):
    """Показать админ-панель (для inline кнопок)"""
    await query.edit_message_text(
        "⚙️ <b>Админ-панель Ghost FluX</b>\n\n"
        "Выберите действие:",
        parse_mode="HTML",
        reply_markup=get_admin_keyboard()
    )

async def show_admin_withdrawals(query, context):
    """Показать заявки на вывод (админ)"""
    withdrawals = db.get_pending_withdrawals()
    
    if not withdrawals:
        await query.edit_message_text("📭 Нет ожидающих заявок на вывод")
        return
    
    for withdrawal in withdrawals:
        withdrawal_text = format_withdrawal_request(withdrawal)
        withdrawal_id = withdrawal[0]
        
        await context.bot.send_message(
            query.message.chat_id,
            withdrawal_text,
            parse_mode="HTML",
            reply_markup=get_withdrawal_actions_keyboard(withdrawal_id)
        )
    
    await query.edit_message_text(
        f"📋 Всего заявок: {len(withdrawals)}",
        reply_markup=get_admin_keyboard()
    )

async def approve_withdrawal(query, withdrawal_id, context):
    """Подтверждение вывода (админ)"""
    await query.edit_message_text(
        f"✅ Заявка #{withdrawal_id} обработана\n\n"
        f"Используйте команду /complete {withdrawal_id} <цена> "
        f"для завершения вывода (для NFT укажите цену).",
        reply_markup=get_admin_keyboard()
    )

async def complete_withdrawal_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /complete для завершения вывода"""
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Доступ запрещен")
        return
    
    if len(context.args) < 1:
        await update.message.reply_text(
            "Использование: /complete <id_заявки> [цена_для_nft]\n"
            "Пример: /complete 15 500"
        )
        return
    
    try:
        request_id = int(context.args[0])
        nft_price = int(context.args[1]) if len(context.args) > 1 else None
    except ValueError:
        await update.message.reply_text("❌ Неверный формат аргументов")
        return
    
    success = db.complete_withdrawal(request_id, nft_price)
    
    if success:
        await update.message.reply_text(f"✅ Заявка #{request_id} завершена")
    else:
        await update.message.reply_text(f"❌ Ошибка при завершении заявки #{request_id}")

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /stats для статистики"""
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("❌ Доступ запрещен")
        return
    
    # Получаем статистику из БД
    db.cursor.execute("SELECT COUNT(*) FROM users")
    total_users = db.cursor.fetchone()[0]
    
    db.cursor.execute("SELECT COUNT(*) FROM transactions WHERE type = 'case_open'")
    total_cases = db.cursor.fetchone()[0]
    
    db.cursor.execute("SELECT SUM(balance) FROM users")
    total_stars = db.cursor.fetchone()[0] or 0
    
    stats_text = (
        f"📊 <b>Статистика Ghost FluX</b>\n\n"
        f"👥 Всего пользователей: {total_users}\n"
        f"🎰 Открыто кейсов: {total_cases}\n"
        f"⭐ Всего звезд в системе: {total_stars}\n"
        f"📅 Дата: {datetime.now().strftime('%d.%m.%Y %H:%M')}"
    )
    
    await update.message.reply_text(stats_text, parse_mode="HTML")

# Обработка неизвестных сообщений
async def handle_unknown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработка неизвестных сообщений"""
    await update.message.reply_text(
        "Я не понимаю эту команду. Используйте кнопки меню.",
        reply_markup=get_main_menu()
    )

def main():
    """Основная функция запуска бота"""
    # Создаем приложение
    application = Application.builder().token(BOT_TOKEN).build()
    
    # Обработчик регистрации (ConversationHandler)
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start_command)],
        states={
            REGISTER_NAME: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, register_name)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel_registration)],
    )
    
    # Добавляем обработчики
    application.add_handler(conv_handler)
    
    # Админ-команды
    application.add_handler(CommandHandler("admin", admin_command))
    application.add_handler(CommandHandler("addstars", admin_addstars_command))
    application.add_handler(CommandHandler("withdrawals", admin_withdrawals_command))
    application.add_handler(CommandHandler("complete", complete_withdrawal_command))
    application.add_handler(CommandHandler("stats", stats_command))
    
    # Обработчики кнопок меню
    application.add_handler(MessageHandler(filters.Regex("^🎰 Открыть кейс"), handle_open_case))
    application.add_handler(MessageHandler(filters.Regex("^👤 Мой профиль"), handle_profile))
    application.add_handler(MessageHandler(filters.Regex("^🎒 Мой инвентарь"), handle_inventory))
    application.add_handler(MessageHandler(filters.Regex("^📢 Наш канал"), handle_channel))
    application.add_handler(MessageHandler(filters.Regex("^🆘 Помощь"), handle_help))
    
    # Обработчик inline-кнопок
    application.add_handler(CallbackQueryHandler(handle_callback_query))
    
    # Обработчик неизвестных сообщений
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_unknown))
    
    # Запуск бота
    print("🤖 Бот Ghost FluX запускается...")
    print(f"👑 Админ: {ADMIN_ID}")
    print("✅ База данных инициализирована")
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()