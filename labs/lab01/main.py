import os
import sys
import task1, task2, task3

sys.path.append(os.path.abspath(os.path.dirname(__file__)))
from shared.student import STUDENT_NAME, GROUP_NAME, VARIANT_NUMBER

def main():
    print("-" * 40)
    print(f"Студент: {STUDENT_NAME}")
    print(f"Група: {GROUP_NAME}")
    print(f"Варіант: {VARIANT_NUMBER}")
    print("-" * 40)

    print("\n" + " " * 15 + " ЗАВДАННЯ 1 " + " " * 15)
    task1.main()

    print("\n" + " " * 15 + " ЗАВДАННЯ 2 " + " " * 15)
    task2.main()

    print("\n" + " " * 15 + " ЗАВДАННЯ 3 " + " " * 15)
    task3.main()

if __name__ == "__main__":
    main()