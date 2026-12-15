import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session

from app.auth.password import hash_password
from app.config import get_settings
from app.db.models import RefreshToken, RoleEnum, User
from app.services.auth_service import validate_new_password


def main() -> None:
    parser = argparse.ArgumentParser(description="Safely reset admin account password and revoke sessions")
    parser.add_argument("--email", default="admin@example.com", help="Admin user email address")
    parser.add_argument("--password", default=None, help="New password (>=12 chars; prompts securely if omitted)")
    args = parser.parse_args()

    new_password = args.password or getpass.getpass("Enter new admin password (>=12 chars): ")
    validate_new_password(new_password, email=args.email)

    s = get_settings()
    url = s.database_url.replace("+asyncpg", "+psycopg2")
    engine = create_engine(url)

    try:
        with Session(engine) as db:
            user = db.scalar(select(User).where(User.email == args.email.strip().lower()))
            if not user:
                print(f"Admin user not found: {args.email}")
                sys.exit(1)

            print("Current role:", user.role.value)
            print("Active:", user.is_active)
            user.hashed_password = hash_password(new_password)
            user.role = RoleEnum.admin
            user.is_active = True
            user.token_version = (user.token_version or 0) + 1
            db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
            db.commit()
            print("Admin account updated and existing refresh/JWT sessions revoked.")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
