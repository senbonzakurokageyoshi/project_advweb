"""Middleware: count SQL queries per request, expose as X-SQL-Queries header."""

from fastapi import FastAPI, Request
from sqlalchemy import event

from db import engine


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def count_queries(request: Request, call_next):
        count = 0

        def _before(conn, cursor, statement, parameters, context, executemany):
            nonlocal count
            count += 1

        target = engine
        event.listen(target, "before_cursor_execute", _before)
        try:
            response = await call_next(request)
        finally:
            event.remove(target, "before_cursor_execute", _before)

        response.headers["X-SQL-Queries"] = str(count)
        return response
