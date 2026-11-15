import os
import sys
import getpass
import mysql.connector
from werkzeug.security import generate_password_hash
from dotenv import load_dotenv

load_dotenv()

DB = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "root"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "staff_register"),
}

if len(sys.argv) != 2 or sys.argv[1] != "create-admin":
    print("Usage: python manage.py create-admin")
    raise SystemExit(2)

username = input("Admin username: ").strip()
password = getpass.getpass("Admin password: ")
confirm = getpass.getpass("Confirm password: ")
if not username or len(password) < 10 or password != confirm:
    print("Username is required, password must be at least 10 characters, and passwords must match.")
    raise SystemExit(1)

conn = mysql.connector.connect(**DB)
cur = conn.cursor()
cur.execute("""
INSERT INTO users (username, password_hash, role, active)
VALUES (%s, %s, 'admin', 1)
ON DUPLICATE KEY UPDATE password_hash=VALUES(password_hash), role='admin', active=1
""", (username, generate_password_hash(password)))
conn.commit()
cur.close(); conn.close()
print(f"Admin user '{username}' is ready.")
