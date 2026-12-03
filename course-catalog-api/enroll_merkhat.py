"""Enroll the merkhat user on courses with video lessons."""
from sqlalchemy import select
from db import SessionLocal
from models import Course, Enrollment, Student, User

COURSES_TO_ENROLL = ["modern-frontend", "web-security", "backend-fastapi"]

with SessionLocal() as db:
    # Find user by email pattern
    user = db.scalar(select(User).where(User.email.like("%merkhat%")))
    if user is None:
        # Try to find any recent student user
        users = db.scalars(select(User).where(User.role == "student").order_by(User.id.desc())).all()
        print("Available student users:")
        for u in users:
            print(f"  id={u.id} email={u.email} student_id={u.student_id}")
    else:
        print(f"Found user: {user.email}, student_id={user.student_id}")
        if user.student_id is None:
            print("No student profile linked!")
        else:
            added = 0
            for course_id in COURSES_TO_ENROLL:
                course = db.get(Course, course_id)
                if course is None:
                    print(f"  Course {course_id} not found, skip")
                    continue
                existing = db.scalar(select(Enrollment).where(
                    Enrollment.course_id == course_id,
                    Enrollment.student_id == user.student_id,
                ))
                if existing:
                    print(f"  Already enrolled in {course_id}")
                else:
                    db.add(Enrollment(course_id=course_id, student_id=user.student_id))
                    added += 1
                    print(f"  Enrolled in {course_id}")
            db.commit()
            print(f"Added {added} enrollments")
