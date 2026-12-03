from db import SessionLocal
from sqlalchemy import text
with SessionLocal() as db:
    result = db.execute(text(
        "SELECT table_name FROM information_schema.tables WHERE table_name IN ('favorites', 'course_likes')"
    )).fetchall()
    if result:
        for r in result:
            print("Table exists:", r[0])
    else:
        print("Tables not found — running migration...")
