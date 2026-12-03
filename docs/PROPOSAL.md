# Project Proposal

## Выбранные фишки

### 1. Похожие курсы (1 очко)
Блок "Похожие курсы" на странице курса на основе эмбеддингов (AI-05).  
`GET /courses/{id}/similar?limit=4` — для всех, без вызова OpenAI.

### 2. Избранное (1 очко)
Студент добавляет курс в избранное. Страница `/favorites`.  
Таблица `favorites(student_id, course_id)`, уникальный ключ.

## ER-диаграмма новых таблиц

```
courses ──── course_likes (user_id, course_id) PK
         ──── favorites (student_id, course_id) PK
         ──── course_embeddings (course_id) PK
```

## Маршруты фишек

| Маршрут | Метод | Доступ |
|---|---|---|
| GET /courses/{id}/similar | GET | все |
| POST /favorites | POST | студент |
| DELETE /favorites/{id} | DELETE | владелец |
| GET /favorites | GET | вошедший (свои) |

## Риски

- OpenAI API: mock режим покрывает все проверки, live опционален
- Видео файлы: используем реальный тестовый MP4

## План по неделям

| Неделя | Задача |
|---|---|
| 10 | Auth, безопасность, права |
| 11 | Docker, видео, admin |
| 12 | WebSocket, прогресс, фишки-каркас |
| 13 | AI рекомендации |
| 14 | AI поиск + RAG, документация |
| 15 | Деплой, защита |
