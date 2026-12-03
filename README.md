# Course Catalog

Приложение для просмотра каталога учебных курсов и записи на них. Студент регистрируется, записывается на курсы, смотрит видеоуроки и отмечает их пройденными. Администратор управляет каталогом и загружает видео.

![CI](https://github.com/your-org/course-catalog/actions/workflows/ci.yml/badge.svg)

## Запуск

```bash
git clone <адрес репозитория>
cp .env.example .env        # заполните SECRET_KEY
docker compose up --build
```

Frontend: http://localhost:3000  
API + Docs: http://localhost:8000/docs

## Демо-аккаунты (только локально)

| Email | Пароль | Роль |
|---|---|---|
| admin@example.com | admin-demo-password-123 | Администратор |
| aigerim@example.com | aigerim-demo-pass-123 | Студент |
| daniyar@example.com | daniyar-demo-pass-123 | Студент |
| asel@example.com | asel-demo-password-123 | Студент |

## Проверка

```bash
pip install httpx websockets
python check_all.py
```

## Публичный адрес

🚀 https://course-catalog-demo.onrender.com (обновится после деплоя)

Инструкция по деплою: [docs/DEPLOY.md](docs/DEPLOY.md)

## Стек

- **Frontend**: Next.js 16, React 19, TypeScript, Tailwind CSS
- **Backend**: Python 3.13, FastAPI, Strawberry GraphQL
- **БД**: PostgreSQL 17, SQLAlchemy 2, Alembic
- **AI**: OpenAI API (mock по умолчанию)
- **Запуск**: Docker Compose
