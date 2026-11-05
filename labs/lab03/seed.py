import json
import sqlite3
from pathlib import Path

# Імпортуємо функцію з'єднання з нашого попереднього файлу
from .database import get_connection

BASE_DIR = Path(__file__).resolve().parent
SEED_FILE = BASE_DIR / "data" / "seed.json"

def seed_database() -> None:
    """Читає JSON і заповнює базу даних в одній транзакції."""
    # 1. Зчитування даних
    with open(SEED_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 2. Отримання з'єднання з базою
    connection = get_connection()
    try:
        # 3. Контекстний менеджер транзакції
        with connection:
            # Підготовка даних для категорій (список кортежів)
            categories_data = [(c["id"], c["name"]) for c in data["categories"]]
            # Виконання параметризованого SQL-запиту для всіх категорій одразу
            connection.executemany(
                "INSERT INTO categories (id, name) VALUES (?, ?)", 
                categories_data
            )
            
            # Підготовка даних для записів
            records_data = [
                (r["code"], r["title"], r["category_id"], r["value"], r["status"])
                for r in data["records"]
            ]
            # Виконання параметризованого SQL-запиту для записів
            connection.executemany(
                "INSERT INTO records (code, title, category_id, value, status) VALUES (?, ?, ?, ?, ?)",
                records_data
            )
        
        # Якщо все пройшло без помилок
        print("Базу даних успішно заповнено початковими даними.")
    
    # 4. Обробка помилки дублювання або порушення обмежень
    except sqlite3.IntegrityError:
        print("Заповнення скасовано: дані вже існують або порушено обмеження (IntegrityError).")
    finally:
        # 5. Обов'язкове закриття з'єднання
        connection.close()

if __name__ == "__main__":
    seed_database()