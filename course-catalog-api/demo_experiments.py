"""
demo_experiments.py — интерактивная демонстрация всех 8 экспериментов из Лаб 7.

Запуск:  python demo_experiments.py
Каждый эксперимент ломает одну вещь, показывает результат и восстанавливает всё обратно.
Сервер НЕ нужен для экспериментов 1–4 и 6–8.
Для эксперимента 5 нужен запущенный alembic (запускается отсюда через subprocess).
"""

import subprocess
import sys
import textwrap

# ── цвета для терминала ──────────────────────────────────────────────────────
RED    = "\033[91m"
GREEN  = "\033[92m"
YELLOW = "\033[93m"
CYAN   = "\033[96m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

def header(n, title):
    print(f"\n{'='*60}")
    print(f"{BOLD}{CYAN}  ЭКСПЕРИМЕНТ {n}: {title}{RESET}")
    print(f"{'='*60}")

def step(msg):
    print(f"\n{YELLOW}▶ {msg}{RESET}")

def result(msg):
    print(f"{GREEN}✔ РЕЗУЛЬТАТ: {msg}{RESET}")

def broken(msg):
    print(f"{RED}✘ СЛОМАНО:  {msg}{RESET}")

def pause():
    input(f"\n{BOLD}  [Enter — следующий шаг]{RESET}")


# ════════════════════════════════════════════════════════════════════════════
# ЭКСПЕРИМЕНТ 1 — naming_convention: неправильный шаблон uq
# ════════════════════════════════════════════════════════════════════════════
def exp1():
    header(1, "naming_convention — неправильный шаблон для UNIQUE")

    print(textwrap.dedent("""
    Что делаем:
      В db.py заменяем шаблон "uq" с правильного на неправильный,
      потом запускаем check_models.py и смотрим, что он видит.

    Правильный шаблон:  "%(table_name)s_%(column_0_N_name)s_key"
    Неправильный:       "%(table_name)s_%(column_0_name)s_unique"
    """))

    pause()

    # читаем db.py
    with open("db.py", encoding="utf-8") as f:
        original = f.read()

    # ломаем
    broken_content = original.replace(
        '"uq": "%(table_name)s_%(column_0_N_name)s_key"',
        '"uq": "%(table_name)s_%(column_0_name)s_unique"',
    )
    with open("db.py", "w", encoding="utf-8") as f:
        f.write(broken_content)

    step("Запускаем check_models.py с неправильным шаблоном:")
    r = subprocess.run(
        [sys.executable, "check_models.py"],
        capture_output=True, text=True
    )
    # показываем только последние строки без INFO
    lines = [l for l in (r.stdout + r.stderr).splitlines() if "INFO" not in l]
    for line in lines:
        if "only in" in line:
            print(f"  {RED}{line}{RESET}")
        else:
            print(f"  {line}")

    broken("модели называют students_email_unique, база — students_email_key → расхождение!")

    pause()

    # восстанавливаем
    with open("db.py", "w", encoding="utf-8") as f:
        f.write(original)

    step("Восстановили правильный шаблон. Проверяем снова:")
    r = subprocess.run(
        [sys.executable, "check_models.py"],
        capture_output=True, text=True
    )
    lines = [l for l in (r.stdout + r.stderr).splitlines() if "INFO" not in l]
    for line in lines:
        print(f"  {line}")

    result("names only in models: none  /  names only in database: none")


# ════════════════════════════════════════════════════════════════════════════
# ЭКСПЕРИМЕНТ 2 — убрать min_length из StudentIn → CHECK в базе
# ════════════════════════════════════════════════════════════════════════════
def exp2():
    header(2, "Убрать min_length=2 из StudentIn → база кидает CheckViolation → 500")

    print(textwrap.dedent("""
    Что делаем:
      В schemas.py убираем Field(min_length=2) у поля name.
      Pydantic перестаёт проверять длину имени.
      Запрос с именем "N" доходит до базы.
      База кидает CheckViolation по students_name_check.
      Это имя НЕ в словаре CONSTRAINT_ERRORS → raise_http_error делает re-raise → 500.

    Нужен запущенный сервер: fastapi dev main.py
    """))

    pause()

    with open("schemas.py", encoding="utf-8") as f:
        original = f.read()

    broken_content = original.replace(
        "    name: str = Field(min_length=2)",
        "    name: str",
    )
    with open("schemas.py", "w", encoding="utf-8") as f:
        f.write(broken_content)

    step("schemas.py изменён. Сервер должен перезагрузиться автоматически (fastapi dev).")
    step("Теперь отправь запрос вручную через /docs или второй терминал:")
    print(textwrap.dedent("""
      POST /students
      Body: {"name": "N", "email": "n@example.com"}

      Ожидаемый результат: 500 Internal Server Error
      В окне сервера увидишь:
        sqlalchemy.exc.IntegrityError: ... students_name_check
    """))

    pause()

    with open("schemas.py", "w", encoding="utf-8") as f:
        f.write(original)

    result("Восстановили Field(min_length=2). Теперь Pydantic проверяет РАНЬШЕ базы → 422.")
    print("  Вывод: CHECK в базе — вторая линия обороны, Pydantic — первая.")


# ════════════════════════════════════════════════════════════════════════════
# ЭКСПЕРИМЕНТ 3 — опечатка в ключе словаря CONSTRAINT_ERRORS
# ════════════════════════════════════════════════════════════════════════════
def exp3():
    header(3, "Опечатка в ключе словаря CONSTRAINT_ERRORS → 500 вместо 409")

    print(textwrap.dedent("""
    Что делаем:
      В main.py меняем ключ "students_email_key" на "students_email_uniq".
      Отправляем дублирующий email.
      raise_http_error не находит имя в словаре → re-raise → 500.

    Нужен запущенный сервер.
    """))

    pause()

    with open("main.py", encoding="utf-8") as f:
        original = f.read()

    broken_content = original.replace(
        '"students_email_key": (409, "Student with this email already exists")',
        '"students_email_uniq": (409, "Student with this email already exists")',
    )
    with open("main.py", "w", encoding="utf-8") as f:
        f.write(broken_content)

    step("main.py изменён. Сервер перезагрузится.")
    step("Отправь через /docs:")
    print(textwrap.dedent("""
      POST /students
      Body: {"name": "Aigerim Two", "email": "aigerim@example.com"}
        (этот email уже есть в базе от seed.sql)

      Ожидаемый результат: 500
      В окне сервера:
        duplicate key value violates unique constraint "students_email_key"
        ↑ реальное имя — именно это должно быть в словаре
    """))

    pause()

    with open("main.py", "w", encoding="utf-8") as f:
        f.write(original)

    result("Восстановили правильный ключ. Теперь POST с дублем даёт 409.")


# ════════════════════════════════════════════════════════════════════════════
# ЭКСПЕРИМЕНТ 4 — изменить схему в psql, alembic check замечает
# ════════════════════════════════════════════════════════════════════════════
def exp4():
    header(4, "Ручное изменение базы → alembic check замечает расхождение")

    print(textwrap.dedent("""
    Что делаем:
      1. Убираем NOT NULL у колонки title через psql
      2. Запускаем alembic check → FAILED
      3. Возвращаем NOT NULL → alembic check чистый
      4. Меняем тип на varchar(100) → FAILED
      5. Возвращаем text → чистый

    Команды для psql (подключись как catalog_app):
      psql -h localhost -U catalog_app -d course_catalog
    """))

    pause()

    step("ШАГ А — убираем NOT NULL:")
    print("  Выполни в psql:")
    print(f"  {CYAN}ALTER TABLE courses ALTER COLUMN title DROP NOT NULL;{RESET}")

    step("Потом запусти alembic check здесь (Ctrl+C прерывает psql):")
    input("  [Enter когда выполнил ALTER в psql]")

    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "check"],
        capture_output=True, text=True
    )
    output = r.stdout + r.stderr
    for line in output.splitlines():
        if "FAILED" in line or "modify_nullable" in line:
            print(f"  {RED}{line}{RESET}")
        elif "No new" in line:
            print(f"  {GREEN}{line}{RESET}")
        elif "INFO" not in line:
            print(f"  {line}")

    broken("modify_nullable — Alembic видит: модель требует NOT NULL, база — нет")

    pause()

    step("ШАГ Б — возвращаем NOT NULL:")
    print("  Выполни в psql:")
    print(f"  {CYAN}ALTER TABLE courses ALTER COLUMN title SET NOT NULL;{RESET}")
    input("  [Enter когда выполнил]")

    step("ШАГ В — меняем тип на varchar(100):")
    print("  Выполни в psql:")
    print(f"  {CYAN}ALTER TABLE courses ALTER COLUMN title TYPE varchar(100);{RESET}")
    input("  [Enter когда выполнил]")

    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "check"],
        capture_output=True, text=True
    )
    output = r.stdout + r.stderr
    for line in output.splitlines():
        if "FAILED" in line or "modify_type" in line:
            print(f"  {RED}{line}{RESET}")
        elif "No new" in line:
            print(f"  {GREEN}{line}{RESET}")
        elif "INFO" not in line:
            print(f"  {line}")

    broken("modify_type — varchar(100) против Text() в модели")

    pause()

    step("ШАГ Г — возвращаем text:")
    print("  Выполни в psql:")
    print(f"  {CYAN}ALTER TABLE courses ALTER COLUMN title TYPE text;{RESET}")
    input("  [Enter когда выполнил]")

    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "check"],
        capture_output=True, text=True
    )
    output = r.stdout + r.stderr
    for line in output.splitlines():
        if "No new" in line:
            print(f"  {GREEN}{line}{RESET}")
        elif "INFO" not in line:
            print(f"  {line}")

    result("alembic check чистый — модели и база снова совпадают")


# ════════════════════════════════════════════════════════════════════════════
# ЭКСПЕРИМЕНТ 5 — автомиграция NOT NULL на непустой таблице
# ════════════════════════════════════════════════════════════════════════════
def exp5():
    header(5, "Автомиграция добавляет NOT NULL колонку → NotNullViolation")

    print(textwrap.dedent("""
    Что делаем:
      Добавляем колонку "difficulty" в модель Course (Mapped[str], без Optional).
      Просим Alembic сгенерировать миграцию автоматически.
      Пробуем применить — получаем ошибку: в таблице уже 6 строк без этого значения.
      Удаляем файл, убираем поле из модели.
    """))

    pause()

    with open("models.py", encoding="utf-8") as f:
        original_models = f.read()

    # добавляем поле после level
    broken_models = original_models.replace(
        "    level: Mapped[str]",
        "    level: Mapped[str]\n    difficulty: Mapped[str]",
    )
    with open("models.py", "w", encoding="utf-8") as f:
        f.write(broken_models)

    step("models.py обновлён: добавлено поле difficulty: Mapped[str]")
    step("Генерируем миграцию автоматически:")

    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "revision",
         "--autogenerate", "-m", "add difficulty", "--rev-id", "0003exp"],
        capture_output=True, text=True
    )
    output = r.stdout + r.stderr
    for line in output.splitlines():
        if "Detected added" in line or "Generating" in line:
            print(f"  {YELLOW}{line}{RESET}")
        elif "INFO" not in line:
            print(f"  {line}")

    step("Пробуем применить — ожидаем ошибку:")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "upgrade", "head"],
        capture_output=True, text=True
    )
    output = r.stdout + r.stderr
    for line in output.splitlines():
        if "NotNullViolation" in line or "null values" in line or "IntegrityError" in line:
            print(f"  {RED}{line}{RESET}")
        elif "Running upgrade" in line:
            print(f"  {YELLOW}{line}{RESET}")
        elif "INFO" not in line and line.strip():
            print(f"  {line}")

    broken("column 'difficulty' contains null values — нельзя добавить NOT NULL в непустую таблицу")

    step("Проверяем текущую версию (должна остаться 0002):")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "current"],
        capture_output=True, text=True
    )
    for line in (r.stdout + r.stderr).splitlines():
        if "INFO" not in line and line.strip():
            print(f"  {GREEN}{line}{RESET}")

    pause()

    # удаляем файл миграции
    import glob, os
    for f in glob.glob("alembic/versions/0003exp*.py"):
        os.remove(f)
        print(f"  Удалён: {f}")

    # восстанавливаем models.py
    with open("models.py", "w", encoding="utf-8") as f:
        f.write(original_models)

    result("Файл удалён, models.py восстановлен. Правильное решение — 3 шага: nullable→UPDATE→NOT NULL")


# ════════════════════════════════════════════════════════════════════════════
# ЭКСПЕРИМЕНТ 6 — забытый import models в env.py
# ════════════════════════════════════════════════════════════════════════════
def exp6():
    header(6, "Забытый 'import models' в env.py → Alembic предлагает удалить все таблицы")

    print(textwrap.dedent("""
    Что делаем:
      Комментируем строку "import models" в alembic/env.py.
      Base.metadata становится пустым.
      Alembic думает: "в моделях нет таблиц, а в базе есть → удалить их".
      Запускаем --autogenerate и видим drop_table для всех трёх таблиц.
    """))

    pause()

    with open("alembic/env.py", encoding="utf-8") as f:
        original_env = f.read()

    broken_env = original_env.replace(
        "import models  # noqa: F401",
        "# import models  # noqa: F401   ← ЗАКОММЕНТИРОВАНО (эксперимент 6)",
    )
    with open("alembic/env.py", "w", encoding="utf-8") as f:
        f.write(broken_env)

    step("alembic/env.py: import models закомментирован")
    step("Генерируем миграцию (НЕ применяем!):")

    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "revision",
         "--autogenerate", "-m", "oops", "--rev-id", "0003oops"],
        capture_output=True, text=True
    )
    output = r.stdout + r.stderr
    for line in output.splitlines():
        if "Detected removed" in line or "Generating" in line:
            print(f"  {RED}{line}{RESET}")
        elif "INFO" not in line and line.strip():
            print(f"  {line}")

    # показываем тело файла
    import glob
    files = glob.glob("alembic/versions/0003oops*.py")
    if files:
        step(f"Содержимое {files[0]} (функция upgrade):")
        with open(files[0], encoding="utf-8") as f:
            content = f.read()
        in_upgrade = False
        for line in content.splitlines():
            if "def upgrade" in line:
                in_upgrade = True
            if "def downgrade" in line:
                in_upgrade = False
            if in_upgrade:
                print(f"  {RED if 'drop_table' in line or 'drop_index' in line else ''}{line}{RESET}")

    broken("upgrade() содержит drop_table для ВСЕХ таблиц — применение уничтожило бы все данные!")

    pause()

    # удаляем файл
    import os
    for f in glob.glob("alembic/versions/0003oops*.py"):
        os.remove(f)
        print(f"  Удалён: {f}")

    # восстанавливаем env.py
    with open("alembic/env.py", "w", encoding="utf-8") as f:
        f.write(original_env)

    result("env.py восстановлен. Вывод: всегда читай миграцию перед запуском — drop_table это стоп-сигнал.")


# ════════════════════════════════════════════════════════════════════════════
# ЭКСПЕРИМЕНТ 7 — модель опередила базу (нет миграции)
# ════════════════════════════════════════════════════════════════════════════
def exp7():
    header(7, "Поле в модели без миграции → alembic check FAILED")

    print(textwrap.dedent("""
    Что делаем:
      Добавляем необязательное поле phone в Student.
      Запускаем alembic check — он замечает расхождение.
      Удаляем поле.
    """))

    pause()

    with open("models.py", encoding="utf-8") as f:
        original = f.read()

    broken_content = original.replace(
        "    email: Mapped[str] = mapped_column(unique=True)",
        "    email: Mapped[str] = mapped_column(unique=True)\n    phone: Mapped[str | None]",
    )
    with open("models.py", "w", encoding="utf-8") as f:
        f.write(broken_content)

    step("models.py: добавлено phone: Mapped[str | None]")
    step("Запускаем alembic check:")

    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "check"],
        capture_output=True, text=True
    )
    output = r.stdout + r.stderr
    for line in output.splitlines():
        if "FAILED" in line or "added column" in line:
            print(f"  {RED}{line}{RESET}")
        elif "No new" in line:
            print(f"  {GREEN}{line}{RESET}")
        elif "INFO" not in line and line.strip():
            print(f"  {line}")

    broken("Detected added column 'students.phone' — модель есть, в базе нет")
    print("  В реальном проекте здесь нужно: alembic revision --autogenerate -m 'add phone'")

    pause()

    with open("models.py", "w", encoding="utf-8") as f:
        f.write(original)

    step("Убрали phone из модели. Проверяем:")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "check"],
        capture_output=True, text=True
    )
    for line in (r.stdout + r.stderr).splitlines():
        if "No new" in line:
            print(f"  {GREEN}{line}{RESET}")
        elif "INFO" not in line and line.strip():
            print(f"  {line}")

    result("alembic check чистый.")


# ════════════════════════════════════════════════════════════════════════════
# ЭКСПЕРИМЕНТ 8 — два head, merge
# ════════════════════════════════════════════════════════════════════════════
def exp8():
    header(8, "Два head в истории → alembic upgrade head отказывает → merge")

    print(textwrap.dedent("""
    Что делаем:
      Создаём два пустых файла миграций, оба ветвятся от 0002.
      alembic heads показывает два head.
      alembic upgrade head отказывает.
      alembic merge heads создаёт merge-миграцию.
      Удаляем все три экспериментальных файла.
    """))

    pause()

    step("Создаём миграцию 0003 (обычная от head=0002):")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "revision",
         "-m", "add student phone", "--rev-id", "0003exp8"],
        capture_output=True, text=True
    )
    for line in (r.stdout + r.stderr).splitlines():
        if "Generating" in line or "INFO" not in line and line.strip():
            print(f"  {line}")

    step("Создаём миграцию 0004 (ветвь от 0002, а не от 0003):")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "revision",
         "-m", "add course language", "--rev-id", "0004exp8",
         "--head", "0002", "--splice"],
        capture_output=True, text=True
    )
    for line in (r.stdout + r.stderr).splitlines():
        if "Generating" in line or "INFO" not in line and line.strip():
            print(f"  {line}")

    step("Смотрим сколько head:")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "heads"],
        capture_output=True, text=True
    )
    for line in (r.stdout + r.stderr).splitlines():
        if "head" in line.lower():
            print(f"  {RED if line.count('head') > 1 or '0003' in line or '0004' in line else ''}{line}{RESET}")
        elif "INFO" not in line and line.strip():
            print(f"  {line}")

    step("Пробуем upgrade head:")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "upgrade", "head"],
        capture_output=True, text=True
    )
    output = r.stdout + r.stderr
    for line in output.splitlines():
        if "Multiple head" in line or "FAILED" in line:
            print(f"  {RED}{line}{RESET}")
        elif "INFO" not in line and line.strip():
            print(f"  {line}")

    broken("Multiple head revisions are present — Alembic не знает какую ветку применять")

    pause()

    step("Создаём merge-миграцию:")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "merge", "heads",
         "-m", "merge phone and language", "--rev-id", "0005exp8"],
        capture_output=True, text=True
    )
    for line in (r.stdout + r.stderr).splitlines():
        if "Generating" in line or "INFO" not in line and line.strip():
            print(f"  {YELLOW}{line}{RESET}")

    step("Теперь один head:")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "heads"],
        capture_output=True, text=True
    )
    for line in (r.stdout + r.stderr).splitlines():
        if "head" in line.lower() and "INFO" not in line:
            print(f"  {GREEN}{line}{RESET}")

    step("История:")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "history"],
        capture_output=True, text=True
    )
    for line in (r.stdout + r.stderr).splitlines():
        if "INFO" not in line and line.strip():
            print(f"  {YELLOW}{line}{RESET}")

    pause()

    step("Удаляем экспериментальные файлы:")
    import glob, os
    for pattern in ["*0003exp8*", "*0004exp8*", "*0005exp8*"]:
        for f in glob.glob(f"alembic/versions/{pattern}"):
            os.remove(f)
            print(f"  Удалён: {f}")

    step("Проверяем что один head — 0002:")
    r = subprocess.run(
        [".venv\\Scripts\\alembic.exe", "heads"],
        capture_output=True, text=True
    )
    for line in (r.stdout + r.stderr).splitlines():
        if "INFO" not in line and line.strip():
            print(f"  {GREEN}{line}{RESET}")

    result("0002 (head) — история чистая, экспериментальные файлы удалены.")


# ════════════════════════════════════════════════════════════════════════════
# ФИНАЛЬНАЯ ПРОВЕРКА
# ════════════════════════════════════════════════════════════════════════════
def final_check():
    print(f"\n{'='*60}")
    print(f"{BOLD}{GREEN}  ИТОГОВАЯ ПРОВЕРКА после всех экспериментов{RESET}")
    print(f"{'='*60}\n")

    checks = [
        ("check_models.py", [sys.executable, "check_models.py"]),
        ("alembic check",   [".venv\\Scripts\\alembic.exe", "check"]),
        ("alembic current", [".venv\\Scripts\\alembic.exe", "current"]),
        ("alembic heads",   [".venv\\Scripts\\alembic.exe", "heads"]),
    ]

    for name, cmd in checks:
        r = subprocess.run(cmd, capture_output=True, text=True)
        output = (r.stdout + r.stderr).strip()
        lines = [l for l in output.splitlines() if "INFO" not in l and l.strip()]
        last = lines[-1] if lines else "(пусто)"
        ok = (
            "none" in last.lower() or
            "no new" in last.lower() or
            "0002" in last or
            "head" in last.lower()
        ) and "FAILED" not in last and "FAIL" not in last
        mark = f"{GREEN}✔{RESET}" if ok else f"{RED}✘{RESET}"
        print(f"  {mark} {name:<20} → {last}")

    print(f"\n{BOLD}Все файлы проекта:{RESET}")
    import os
    core_files = [
        "config.py", "db.py", "models.py", "schemas.py",
        "main.py", ".env.example", ".gitignore",
        "alembic/env.py",
        "alembic/versions/0001_create_catalog_tables.py",
        "alembic/versions/0002_add_course_level.py",
    ]
    for f in core_files:
        exists = os.path.exists(f)
        mark = f"{GREEN}✔{RESET}" if exists else f"{RED}✗ ОТСУТСТВУЕТ{RESET}"
        print(f"  {mark} {f}")


# ════════════════════════════════════════════════════════════════════════════
# МЕНЮ
# ════════════════════════════════════════════════════════════════════════════
EXPERIMENTS = {
    "1": ("naming_convention — неправильный шаблон",         exp1),
    "2": ("убрать min_length → CHECK в базе → 500",          exp2),
    "3": ("опечатка в ключе словаря → 500 вместо 409",       exp3),
    "4": ("ручное изменение базы → alembic check FAILED",    exp4),
    "5": ("автомиграция NOT NULL на непустой таблице",        exp5),
    "6": ("забытый import models → drop_table всего",        exp6),
    "7": ("поле без миграции → alembic check FAILED",        exp7),
    "8": ("два head → merge",                                 exp8),
    "0": ("итоговая проверка",                               final_check),
}

if __name__ == "__main__":
    print(f"\n{BOLD}{CYAN}╔══════════════════════════════════════════╗")
    print(f"║  Демо экспериментов Лаб 7 — SQLAlchemy  ║")
    print(f"╚══════════════════════════════════════════╝{RESET}")
    print(f"\n  Запускай из папки course-catalog-api с активным .venv")
    print(f"  Эксперименты 2 и 3 требуют запущенного сервера (fastapi dev main.py)\n")

    while True:
        print(f"\n{BOLD}Выбери эксперимент:{RESET}")
        for key, (title, _) in EXPERIMENTS.items():
            print(f"  {CYAN}{key}{RESET} — {title}")
        print(f"  {CYAN}q{RESET} — выход")

        choice = input("\n> ").strip().lower()
        if choice == "q":
            print("Выход.")
            break
        if choice in EXPERIMENTS:
            EXPERIMENTS[choice][1]()
        else:
            print("Неверный выбор.")
