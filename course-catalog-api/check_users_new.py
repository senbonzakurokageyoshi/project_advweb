from db import SessionLocal
from models import User
from sqlalchemy import select

with SessionLocal() as db:
    users = db.scalars(select(User)).all()
    for u in users:
        print(f"email={u.email!r}  role={u.role}  student_id={u.student_id}")
