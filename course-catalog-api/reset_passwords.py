"""Reset demo user passwords to match seed_users.py values."""
from sqlalchemy import select
from db import SessionLocal
from models import User
from security import password_hash

PASSWORDS = {
    "admin@example.com":   "admin-demo-password-123",
    "aigerim@example.com": "aigerim-demo-pass-123",
    "daniyar@example.com": "daniyar-demo-pass-123",
    "asel@example.com":    "asel-demo-password-123",
}

with SessionLocal() as db:
    for email, pwd in PASSWORDS.items():
        user = db.scalar(select(User).where(User.email == email))
        if user:
            user.password_hash = password_hash.hash(pwd)
            print(f"Updated: {email}")
    db.commit()
print("Done.")
