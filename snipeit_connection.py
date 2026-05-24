import os

import mysql.connector
from mysql.connector import Error

# ================= CONFIG =================
HOST = os.environ.get("SNIPEIT_DB_HOST", "")
USER = os.environ.get("SNIPEIT_DB_USER", "")
PASSWORD = os.environ.get("SNIPEIT_DB_PASSWORD", "")

# Optional
DATABASE = None  # Example: "testdb"

# ================= MYSQL CONNECTION TEST =================
try:
    connection = mysql.connector.connect(
        host=HOST,
        user=USER,
        password=PASSWORD,
        database=DATABASE
    )

    if connection.is_connected():
        db_info = connection.get_server_info()
        print("[SUCCESS] Connected to MySQL Server")
        print(f"MySQL Server Version: {db_info}")

        cursor = connection.cursor()
        cursor.execute("SELECT DATABASE();")
        record = cursor.fetchone()

        print(f"Current Database: {record}")

except Error as e:
    print(f"[ERROR] {e}")

finally:
    if 'connection' in locals() and connection.is_connected():
        cursor.close()
        connection.close()
        print("MySQL connection closed.")
