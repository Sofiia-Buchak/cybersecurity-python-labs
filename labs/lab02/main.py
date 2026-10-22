import sys
from datetime import timedelta

from labs.lab02.task1 import Admin, AuditLog, UserAccount


def demo():
    print("=== Демонстрація ООП Моделі (Завдання 1) ===")

    # Створення об'єктів
    audit = AuditLog()
    admin = Admin("admin_root", "root@corp.ua")
    admin.set_password("SecurePass123!")
    admin.grant_permission("READ_LOGS")
    account = UserAccount(admin, audit)

    print("\n--- 1. Валідація email ---")
    try:
        admin.email = "1invalid_email@com"
    except ValueError as e:
        print(f"Спрацював захист (очікувана помилка): {e}")
    admin.email = "new_admin@corp.ua"
    print(f"Встановлено правильний email: {admin.email}")

    print("\n--- 2. Авторизація ---")
    account.login("admin_root", "WrongPass", "192.168.1.10")
    print(f"Вхід з неправильним паролем. У системі? -> {account.is_authenticated()}")

    account.login("admin_root", "SecurePass123!", "192.168.1.10")
    print(f"Вхід з правильним паролем. У системі? -> {account.is_authenticated()}")

    print("\n--- 3. Права адміністратора ---")
    print(f"Чи має право 'READ_LOGS'? -> {admin.has_permission('READ_LOGS')}")

    print("\n--- 4. Таймаут сесії ---")
    if account["session"]:
        account["session"].last_activity -= timedelta(minutes=20)
    print(
        f"Пройшло 20 хвилин бездіяльності. У системі? -> {account.is_authenticated()}"
    )

    print("\n--- 5. Вихід (Logout) ---")
    account.logout()
    print("Користувач вийшов із системи.")

    print("\n=== Журнал аудиту (AuditLog) ===")
    audit.show_all()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "demo":
        demo()
    else:
        print("Для запуску використайте команду: python -m labs.lab02.main demo")
