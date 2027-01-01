"""Local-only account approval. Run from the backend directory."""
import argparse

from sqlalchemy import inspect, select

from app.core.database import engine, SessionLocal
from app.models.user import User


def migrate_roles(bind):
    # SQLite adds the column and upgrades legacy rows in one transaction.
    with bind.begin() as conn:
        if "role" not in {c["name"] for c in inspect(conn).get_columns("users")}:
            conn.exec_driver_sql("BEGIN IMMEDIATE")
            conn.exec_driver_sql(
                "ALTER TABLE users ADD COLUMN role VARCHAR NOT NULL DEFAULT 'pending'"
            )
            conn.exec_driver_sql("UPDATE users SET role = 'employee'")


def main():
    parser = argparse.ArgumentParser(description="Approve or suspend an existing account")
    parser.add_argument("email")
    parser.add_argument("role", choices=("pending", "employee", "admin"))
    args = parser.parse_args()
    migrate_roles(engine)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == args.email))
        if not user:
            parser.error("Account not found")
        user.role = args.role
        db.commit()
        print("Account role updated")


if __name__ == "__main__":
    main()
