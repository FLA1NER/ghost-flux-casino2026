import random
import time
from datetime import datetime
from config import CASE_REWARDS, CASE_PRICE, STAR_PRICES

def validate_username(username):
    """
    Валидация уникального имени пользователя
    Правила: 4-10 символов, только английские буквы
    """
    if len(username) < 4 or len(username) > 10:
        return False, "Имя должно содержать от 4 до 10 символов"
    
    if not username.isalpha():
        return False, "Имя должно содержать только английские буквы"
    
    if not username.islower():
        return False, "Имя должно быть в нижнем регистре"
    
    return True, "OK"

def open_case():
    """
    Открытие кейса с ТОЧНЫМИ вероятностями
    Возвращает (название предмета, эмодзи, цена)
    """
    # Точные вероятности в процентах
    rewards = [
        ("5_stars", "⭐️", 5, 30.0),      # 30%
        ("10_stars", "⭐️", 10, 25.0),    # 25%
        ("Мишка", "🧸", 15, 12.0),       # 12%
        ("Сердечко", "💝", 15, 12.0),    # 12%
        ("Роза", "🌹", 25, 5.5),         # 5.5%
        ("Подарок", "🎁", 25, 5.5),      # 5.5%
        ("Ракета", "🚀", 50, 2.5),       # 2.5%
        ("Шампанское", "🍾", 50, 2.5),   # 2.5%
        ("Торт", "🎂", 50, 2.5),         # 2.5%
        ("Кубок", "🏆", 100, 0.77),      # 0.77%
        ("Кольцо", "💍", 100, 0.77),     # 0.77%
        ("Алмаз", "💎", 100, 0.76),      # 0.76%
        ("NFT_GIFT", "🧿", 0, 0.2)       # 0.2%
    ]
    
    # Генерируем случайное число от 0 до 100
    rand = random.uniform(0, 100)
    cumulative = 0
    
    # Выбираем приз по вероятности
    for name, emoji, price, chance in rewards:
        cumulative += chance
        if rand <= cumulative:
            return (name, emoji, price)
    
    # Если что-то пошло не так (крайне маловероятно), возвращаем 5 звезд
    return ("5_stars", "⭐️", 5)

def format_profile(user_data):
    """Форматирование профиля пользователя для отображения"""
    user_id, tg_username, unique_name, balance = user_data
    profile_text = (
        f"👤 <b>Ваш профиль</b>\n\n"
        f"🆔 ID: <code>{user_id}</code>\n"
        f"📛 Ваше имя: <code>{unique_name}</code>\n"
        f"⭐ Баланс: <b>{balance} звезд</b>\n"
        f"📊 Всего открыто кейсов: <i>скоро будет</i>\n\n"
        f"💎 <b>Пополнение баланса:</b>\n"
    )
    
    # Добавляем цены пополнения
    for stars, rubles in STAR_PRICES.items():
        profile_text += f"• {stars}⭐ = {rubles}₽\n"
    
    profile_text += f"\nДля пополнения напишите: {tg_username or 'администратору'}"
    return profile_text

def format_inventory_item(item):
    """Форматирование предмета для отображения"""
    item_id, name, emoji, base_price, status, nft_price = item
    
    if name == "Nft Gift":
        if nft_price:
            price_text = f"Цена: {nft_price}⭐"
        else:
            price_text = "Цена: 300-1000⭐ (определится при выводе)"
    else:
        price_text = f"Цена: {base_price}⭐"
    
    text = (
        f"{emoji} <b>{name}</b>\n"
        f"{price_text}\n"
        f"ID предмета: <code>{item_id}</code>"
    )
    return text

def format_withdrawal_request(req):
    """Форматирование заявки на вывод для админа"""
    (req_id, unique_name, tg_username, item_name, 
     emoji, base_price, request_date) = req
    
    # Преобразуем timestamp в читаемую дату
    try:
        # Пробуем преобразовать в число (timestamp)
        timestamp = float(request_date)
        date_str = datetime.fromtimestamp(timestamp).strftime("%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        # Если не получается, просто показываем как есть
        date_str = str(request_date)
    
    text = (
        f"📋 <b>Заявка #{req_id}</b>\n"
        f"👤 Пользователь: @{tg_username or 'нет'}\n"
        f"📛 Уникальное имя: <code>{unique_name}</code>\n"
        f"🎁 Предмет: {emoji} {item_name}\n"
        f"💰 Базовая цена: {base_price}⭐\n"
        f"📅 Дата заявки: {date_str}\n"
    )
    
    if item_name == "Nft Gift":
        text += f"\n⚠️ <b>Это NFT GIFT!</b>\nНужно установить цену (300-1000⭐) при подтверждении."
    
    return text

def check_cooldown(last_time):
    """Проверка задержки между действиями"""
    current_time = time.time()
    if current_time - last_time < 2:  # 2 секунды
        return False, 2 - int(current_time - last_time)
    return True, 0