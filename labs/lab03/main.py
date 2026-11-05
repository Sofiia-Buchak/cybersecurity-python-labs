from contextlib import asynccontextmanager
from fastapi import FastAPI

from shared import student
from labs.lab03.database import initialize_database
from labs.lab03.routers import categories, records

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ініціалізація бази під час запуску (створює таблиці, якщо їх немає)
    initialize_database()
    yield
    # Тут можна було б закрити глобальні пули з'єднань, але ми їх не маємо

app = FastAPI(
    title="Реєстр вразливостей робочих станцій",
    description="API для обліку знахідок аудиту налаштувань робочих станцій. Одиниця вимірювання: score (навчальна оцінка небезпеки, 0-10).",
    version="1.0.0",
    lifespan=lifespan
)

# Підключення модулів маршрутизації
app.include_router(categories.router)
app.include_router(records.router)

@app.get("/ping")
def ping():
    return {"status": "ok"}

@app.get("/student")
def get_student_info():
    return {
        "student_name": student.STUDENT_NAME,
        "group_name": student.GROUP_NAME,
        "variant_number": student.VARIANT_NUMBER
    }