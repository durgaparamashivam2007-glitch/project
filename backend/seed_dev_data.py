"""
Development Database Seeder (Day 1)
-----------------------------------
Populates up to 3 participating schools and development-only sample user accounts
for the 4 roles (Platform Admin, School Admin, Teacher, HOD) using bcrypt password hashing.

IMPORTANT: These accounts are strictly for local development and demonstration.
Never deploy these sample credentials to a production environment.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.config import MAX_PARTICIPATING_SCHOOLS  # noqa: E402
from app.database import SessionLocal, init_db  # noqa: E402
from app.models import School, SchoolSharingPolicy, User  # noqa: E402
from app.services.auth_service import hash_password  # noqa: E402

DEV_SCHOOLS = [
    "Government Higher Secondary School, Chennai",
    "St. Xavier's Matriculation School, Madurai",
    "Bharathi Vidyalaya Senior Secondary School, Coimbatore",
]


def seed() -> None:
    init_db()
    db = SessionLocal()
    try:
        existing_schools = db.query(School).order_by(School.id.asc()).all()
        school_map = {s.school_name: s for s in existing_schools}

        for name in DEV_SCHOOLS[:MAX_PARTICIPATING_SCHOOLS]:
            if name not in school_map:
                if len(school_map) >= MAX_PARTICIPATING_SCHOOLS:
                    break
                school = School(school_name=name)
                db.add(school)
                db.flush()
                db.add(SchoolSharingPolicy(school_id=school.id, sharing_enabled=False))
                school_map[name] = school

        for school in school_map.values():
            existing_policy = (
                db.query(SchoolSharingPolicy)
                .filter(SchoolSharingPolicy.school_id == school.id)
                .first()
            )
            if existing_policy is None:
                db.add(SchoolSharingPolicy(school_id=school.id, sharing_enabled=False))

        school_1 = school_map[DEV_SCHOOLS[0]]
        school_2 = school_map[DEV_SCHOOLS[1]]

        default_dev_pw = os.getenv("DEV_SEED_PASSWORD", "DevPass@2026")

        dev_users = [
            {
                "name": "System Administrator",
                "email": "sysadmin@ps07.edu.in",
                "role": "System Administrator",
                "school_id": None,
                "password": os.getenv("DEV_SYSADMIN_PASSWORD", default_dev_pw),
            },
            {
                "name": "Platform Administrator",
                "email": "platform.admin@ps07.edu.in",
                "role": "Platform Admin",
                "school_id": None,
                "password": os.getenv("DEV_PLATFORM_ADMIN_PASSWORD", default_dev_pw),
            },
            {
                "name": "Chennai School Admin",
                "email": "school.admin@ghss-chennai.edu.in",
                "role": "School Admin",
                "school_id": school_1.id,
                "password": os.getenv("DEV_SCHOOL_ADMIN_PASSWORD", default_dev_pw),
            },
            {
                "name": "Priya Nair (Teacher)",
                "email": "teacher@ghss-chennai.edu.in",
                "role": "Teacher",
                "school_id": school_1.id,
                "password": os.getenv("DEV_TEACHER_PASSWORD", default_dev_pw),
            },
            {
                "name": "Dr. Rajesh Kumar (HOD)",
                "email": "hod@ghss-chennai.edu.in",
                "role": "HOD",
                "school_id": school_1.id,
                "password": os.getenv("DEV_HOD_PASSWORD", default_dev_pw),
            },
            {
                "name": "Madurai School Admin",
                "email": "school.admin@stxaviers-madurai.edu.in",
                "role": "School Admin",
                "school_id": school_2.id,
                "password": os.getenv("DEV_SCHOOL2_ADMIN_PASSWORD", default_dev_pw),
            },
        ]

        created_count = 0
        for item in dev_users:
            existing_user = db.query(User).filter(User.email == item["email"]).first()
            if existing_user is None:
                db.add(
                    User(
                        name=item["name"],
                        email=item["email"],
                        password_hash=hash_password(item["password"]),
                        role=item["role"],
                        school_id=item["school_id"],
                    )
                )
                created_count += 1

        db.commit()
        print(f"Database seeded successfully. Schools in DB: {len(school_map)}, new users created: {created_count}")
        print("Development-only login accounts (do not use in production):")
        for item in dev_users:
            print(f"  - [{item['role']}] {item['email']} / {item['password']}")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
