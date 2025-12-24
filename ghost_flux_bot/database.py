import sqlite3
import logging
from config import ADMIN_ID

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class Database:
    def __init__(self, db_name="ghost_flux.db"):
        self.connection = sqlite3.connect(db_name, check_same_thread=False)
        self.cursor = self.connection.cursor()
        self.create_tables()
        self.populate_items()
        logger.info("База данных инициализирована")
    
    def create_tables(self):
        """Создание всех таблиц базы данных"""
        
        # Пользователи
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                tg_username TEXT,
                unique_name TEXT UNIQUE,
                balance INTEGER DEFAULT 0,
                reg_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_case_time TIMESTAMP DEFAULT 0
            )
        ''')
        
        # Предметы (справочник)
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT UNIQUE,
                emoji TEXT,
                base_price INTEGER,
                win_chance REAL
            )
        ''')
        
        # Инвентарь пользователей
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS user_inventory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                item_id INTEGER,
                status TEXT DEFAULT 'inventory', -- inventory, withdrawal, sold
                win_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                nft_final_price INTEGER,
                FOREIGN KEY (user_id) REFERENCES users (user_id),
                FOREIGN KEY (item_id) REFERENCES items (id)
            )
        ''')
        
        # Транзакции
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                type TEXT, -- case_open, sell, admin_add, withdrawal
                amount INTEGER,
                details TEXT,
                date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Заявки на вывод (альтернативный вариант)
        self.cursor.execute('''
            CREATE TABLE IF NOT EXISTS withdrawal_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                inventory_id INTEGER,
                status TEXT DEFAULT 'pending', -- pending, completed, cancelled
                request_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                admin_notes TEXT,
                FOREIGN KEY (inventory_id) REFERENCES user_inventory (id)
            )
        ''')
        
        self.connection.commit()
    
    def populate_items(self):
        """Заполнение таблицы предметов из конфига"""
        from config import CASE_REWARDS
        
        items = []
        for name, (emoji, price, chance) in CASE_REWARDS.items():
            display_name = name.replace('_', ' ').title()
            items.append((display_name, emoji, price, chance))
        
        self.cursor.executemany('''
            INSERT OR IGNORE INTO items (name, emoji, base_price, win_chance)
            VALUES (?, ?, ?, ?)
        ''', items)
        self.connection.commit()
    
    # --- Методы для работы с пользователями ---
    
    def user_exists(self, user_id):
        """Проверка существования пользователя"""
        self.cursor.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,))
        return self.cursor.fetchone() is not None
    
    def register_user(self, user_id, tg_username, unique_name):
        """Регистрация нового пользователя"""
        try:
            self.cursor.execute('''
                INSERT INTO users (user_id, tg_username, unique_name, balance)
                VALUES (?, ?, ?, 0)
            ''', (user_id, tg_username, unique_name))
            self.connection.commit()
            return True
        except sqlite3.IntegrityError:
            return False  # unique_name уже занят
    
    def get_user(self, user_id):
        """Получение данных пользователя"""
        self.cursor.execute('''
            SELECT user_id, tg_username, unique_name, balance 
            FROM users WHERE user_id = ?
        ''', (user_id,))
        return self.cursor.fetchone()
    
    def update_balance(self, user_id, amount):
        """Изменение баланс пользователя"""
        self.cursor.execute('''
            UPDATE users SET balance = balance + ? WHERE user_id = ?
        ''', (amount, user_id))
        self.connection.commit()
    
    def get_balance(self, user_id):
        """Получение баланса пользователя"""
        self.cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
        result = self.cursor.fetchone()
        return result[0] if result else 0
    
    def check_cooldown(self, user_id):
        """Проверка задержки между открытиями кейсов"""
        self.cursor.execute('''
            SELECT last_case_time FROM users WHERE user_id = ?
        ''', (user_id,))
        result = self.cursor.fetchone()
        return result[0] if result else 0
    
    def update_cooldown(self, user_id):
        """Обновление времени последнего открытия кейса"""
        self.cursor.execute('''
            UPDATE users SET last_case_time = strftime('%s', 'now')
            WHERE user_id = ?
        ''', (user_id,))
        self.connection.commit()
    
    # --- Методы для работы с инвентарем ---
    
    def add_to_inventory(self, user_id, item_name):
        """Добавление выигранного предмета в инвентарь"""
        self.cursor.execute('''
            SELECT id FROM items WHERE name = ?
        ''', (item_name,))
        item_result = self.cursor.fetchone()
        
        if item_result:
            item_id = item_result[0]
            self.cursor.execute('''
                INSERT INTO user_inventory (user_id, item_id, status)
                VALUES (?, ?, 'inventory')
            ''', (user_id, item_id))
            self.connection.commit()
            return self.cursor.lastrowid
        return None
    
    def get_inventory(self, user_id):
        """Получение инвентаря пользователя"""
        self.cursor.execute('''
            SELECT ui.id, i.name, i.emoji, i.base_price, ui.status, ui.nft_final_price
            FROM user_inventory ui
            JOIN items i ON ui.item_id = i.id
            WHERE ui.user_id = ? AND ui.status = 'inventory'
            ORDER BY ui.win_date DESC
        ''', (user_id,))
        return self.cursor.fetchall()
    
    def sell_item(self, inventory_id):
        """Продажа предмета из инвентаря (ПО РОВНОЙ ЦЕНЕ)"""
        # Получаем данные предмета
        self.cursor.execute('''
            SELECT ui.user_id, i.base_price
            FROM user_inventory ui
            JOIN items i ON ui.item_id = i.id
            WHERE ui.id = ?
        ''', (inventory_id,))
        
        item_data = self.cursor.fetchone()
        
        if not item_data:
            return None
        
        user_id, base_price = item_data
        sell_price = base_price  # ПРОДАЖА ПО РОВНОЙ ЦЕНЕ
        
        # Обновляем статус предмета
        self.cursor.execute('''
            UPDATE user_inventory SET status = 'sold' WHERE id = ?
        ''', (inventory_id,))
        
        # Пополняем баланс пользователя
        self.update_balance(user_id, sell_price)
        
        # Записываем транзакцию
        self.cursor.execute('''
            INSERT INTO transactions (user_id, type, amount, details)
            VALUES (?, 'sell', ?, ?)
        ''', (user_id, sell_price, f"Sold item #{inventory_id}"))
        
        self.connection.commit()
        return sell_price
    
    def create_withdrawal_request(self, inventory_id):
        """Создание заявки на вывод предмета"""
        # Проверяем, что предмет в инвентаре
        self.cursor.execute('''
            SELECT user_id FROM user_inventory 
            WHERE id = ? AND status = 'inventory'
        ''', (inventory_id,))
        result = self.cursor.fetchone()
        
        if not result:
            return False
        
        user_id = result[0]
        
        # Меняем статус предмета
        self.cursor.execute('''
            UPDATE user_inventory SET status = 'withdrawal' WHERE id = ?
        ''', (inventory_id,))
        
        # Создаем заявку
        self.cursor.execute('''
            INSERT INTO withdrawal_requests (user_id, inventory_id, status)
            VALUES (?, ?, 'pending')
        ''', (user_id, inventory_id))
        
        self.connection.commit()
        return True
    
    def complete_withdrawal(self, request_id, nft_price=None):
        """Завершение заявки на вывод (админ)"""
        self.cursor.execute('''
            SELECT wr.inventory_id, i.name, ui.user_id
            FROM withdrawal_requests wr
            JOIN user_inventory ui ON wr.inventory_id = ui.id
            JOIN items i ON ui.item_id = i.id
            WHERE wr.id = ?
        ''', (request_id,))
        result = self.cursor.fetchone()
        
        if not result:
            return False
        
        inventory_id, item_name, user_id = result
        
        # Если это NFT и указана цена - обновляем
        if item_name == "Nft Gift" and nft_price:
            self.cursor.execute('''
                UPDATE user_inventory SET nft_final_price = ? WHERE id = ?
            ''', (nft_price, inventory_id))
        
        # Удаляем предмет из инвентаря
        self.cursor.execute('''
            DELETE FROM user_inventory WHERE id = ?
        ''', (inventory_id,))
        
        # Обновляем статус заявки
        self.cursor.execute('''
            UPDATE withdrawal_requests 
            SET status = 'completed', admin_notes = ?
            WHERE id = ?
        ''', (f"NFT price: {nft_price}" if nft_price else "Completed", request_id))
        
        self.connection.commit()
        return True
    
    def get_pending_withdrawals(self):
        """Получение всех ожидающих заявок на вывод"""
        self.cursor.execute('''
            SELECT wr.id, u.unique_name, u.tg_username, i.name, i.emoji, 
                   i.base_price, wr.request_date
            FROM withdrawal_requests wr
            JOIN users u ON wr.user_id = u.user_id
            JOIN user_inventory ui ON wr.inventory_id = ui.id
            JOIN items i ON ui.item_id = i.id
            WHERE wr.status = 'pending'
            ORDER BY wr.request_date
        ''')
        return self.cursor.fetchall()
    
    # --- Админ методы ---
    
    def admin_add_stars(self, unique_name, amount):
        """Админ: пополнение баланса по уникальному имени"""
        self.cursor.execute('''
            UPDATE users SET balance = balance + ? WHERE unique_name = ?
        ''', (amount, unique_name))
        
        if self.cursor.rowcount > 0:
            self.cursor.execute('''
                SELECT user_id FROM users WHERE unique_name = ?
            ''', (unique_name,))
            user_result = self.cursor.fetchone()
            
            if user_result:
                user_id = user_result[0]
                self.cursor.execute('''
                    INSERT INTO transactions (user_id, type, amount, details)
                    VALUES (?, 'admin_add', ?, ?)
                ''', (user_id, amount, f"Admin add via {unique_name}"))
            
            self.connection.commit()
            return True
        return False
    
    # --- Метод для закрытия соединения ---
    
    def close(self):
        """Закрытие соединения с базой данных"""
        self.connection.close()

# Создаем глобальный экземпляр базы данных
db = Database()