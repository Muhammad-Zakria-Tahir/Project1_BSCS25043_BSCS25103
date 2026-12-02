import sys
from app.db import get_db_connection
from app.security import hash_password


def seed_admin(username: str, email: str, plain_password: str) -> None:
    if len(username) < 3 or len(username) > 30:
        raise ValueError("Username must be between 3 and 30 characters.")
    if "@" not in email:
        raise ValueError("Email must be valid.")
    if len(plain_password) < 8:
        raise ValueError("Password must be at least 8 characters.")

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id, role FROM users WHERE username = %s", (username,))
            existing = cur.fetchone()
            if existing:
                print(f"User '{username}' already exists (role={existing['role']}). Nothing changed.")
                return

            pwd_hash = hash_password(plain_password)
            cur.execute(
                "INSERT INTO users (username, email, password_hash, role) VALUES (%s, %s, %s, 'admin')",
                (username, email, pwd_hash),
            )
        conn.commit()
        print(f"Admin user '{username}' created successfully.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python3 -m app.seed_admin <username> <email> <password>")
        sys.exit(1)
    seed_admin(sys.argv[1], sys.argv[2], sys.argv[3])