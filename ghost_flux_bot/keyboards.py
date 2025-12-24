from telegram import InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, ReplyKeyboardMarkup
from config import CHANNEL_URL, CASE_PRICE

def get_main_menu():
    """Главное меню бота"""
    keyboard = [
        [KeyboardButton(f"🎰 Открыть кейс ({CASE_PRICE}⭐)")],
        [KeyboardButton("👤 Мой профиль"), KeyboardButton("🎒 Мой инвентарь")],
        [KeyboardButton("📢 Наш канал"), KeyboardButton("🆘 Помощь")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def get_inventory_keyboard(items):
    """Клавиатура для предметов в инвентаре"""
    keyboard = []
    for item_id, name, emoji, base_price, status, _ in items:
        # Форматируем имя для отображения
        display_name = f"{emoji} {name}"
        if name == "Nft Gift":
            display_name = f"{emoji} NFT GIFT 🧿"
        
        # Кнопки для каждого предмета
        row = [
            InlineKeyboardButton(
                f"{display_name} ({base_price}⭐)",
                callback_data=f"view_{item_id}"
            )
        ]
        keyboard.append(row)
    
    # Кнопка возврата в меню
    keyboard.append([InlineKeyboardButton("🔙 Назад в меню", callback_data="back_to_menu")])
    
    return InlineKeyboardMarkup(keyboard)

def get_item_actions_keyboard(item_id, item_name):
    """Кнопки действий для предмета (Продать/Вывести)"""
    keyboard = []
    
    if item_name == "Nft Gift":
        # Для NFT только вывод
        keyboard.append([
            InlineKeyboardButton("🚀 Вывести NFT", callback_data=f"withdraw_{item_id}")
        ])
    else:
        # Для обычных предметов две кнопки
        keyboard.append([
            InlineKeyboardButton("💰 Продать", callback_data=f"sell_{item_id}"),
            InlineKeyboardButton("🚀 Вывести", callback_data=f"withdraw_{item_id}")
        ])
    
    keyboard.append([
        InlineKeyboardButton("🔙 Назад к инвентарю", callback_data="back_to_inventory")
    ])
    
    return InlineKeyboardMarkup(keyboard)

def get_confirmation_keyboard(action, item_id):
    """Клавиатура подтверждения действия"""
    keyboard = [
        [
            InlineKeyboardButton("✅ Да", callback_data=f"confirm_{action}_{item_id}"),
            InlineKeyboardButton("❌ Нет", callback_data=f"cancel_{action}_{item_id}")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_channel_keyboard():
    """Кнопка для перехода в канал"""
    keyboard = [[
        InlineKeyboardButton("📢 Перейти в канал Ghost FluX", url=CHANNEL_URL)
    ]]
    return InlineKeyboardMarkup(keyboard)

def get_support_keyboard():
    """Кнопка для связи с поддержкой"""
    keyboard = [[
        InlineKeyboardButton("💬 Написать поддержке", url="https://t.me/KXKXKXKXKXKXKXKXKXKXK")
    ]]
    return InlineKeyboardMarkup(keyboard)

def get_admin_keyboard():
    """Клавиатура для админа"""
    keyboard = [
        [InlineKeyboardButton("📋 Заявки на вывод", callback_data="admin_withdrawals")],
        [InlineKeyboardButton("📊 Статистика", callback_data="admin_stats")],
        [InlineKeyboardButton("🔙 В меню", callback_data="admin_back")]
    ]
    return InlineKeyboardMarkup(keyboard)

def get_withdrawal_actions_keyboard(withdrawal_id):
    """Кнопки для админа для обработки заявки"""
    keyboard = [
        [
            InlineKeyboardButton("✅ Подтвердить", callback_data=f"admin_approve_{withdrawal_id}"),
            InlineKeyboardButton("❌ Отклонить", callback_data=f"admin_reject_{withdrawal_id}")
        ],
        [InlineKeyboardButton("🔙 Назад к заявкам", callback_data="admin_withdrawals")]
    ]
    return InlineKeyboardMarkup(keyboard)