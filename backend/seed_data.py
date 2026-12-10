import mysql.connector
import hashlib
import os

# Connect to CampusCare AI database
connection = mysql.connector.connect(
    host="localhost",
    user="campuscare_app",
    password="AKLM@AIML",
    database="campuscare_ai"
)

cursor = connection.cursor()

# Demo password hashing
def hash_password(password):
    salt = os.urandom(16)
    hashed = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), salt, 100000
    )
    return salt.hex() + ":" + hashed.hex()


# Sample campus users (synthetic testing data)
users = [
    ("Aarav Sharma", "aarav@example.com", "STU001", "student"),
    ("Priya Rao", "priya@example.com", "FAC001", "teacher"),
    ("Campus Admin", "admin@example.com", "ADM001", "admin"),
    ("Ravi Kumar", "ravi@example.com", "EMP001", "maintenance")
]

demo_password = "Demo@12345"

try:
    for name, email, campus_id, role in users:
        password_hash = hash_password(demo_password)

        cursor.execute("""
            INSERT IGNORE INTO users
            (full_name, email, password_hash, role, campus_id)
            VALUES (%s, %s, %s, %s, %s)
        """, (name, email, password_hash, role, campus_id))

    connection.commit()

    print("Sample users inserted successfully!")

    cursor.execute("""
        SELECT user_id, full_name, email, role, campus_id
        FROM users
    """)

    print("\nUsers in CampusCare AI:")
    for user in cursor.fetchall():
        print(user)

except mysql.connector.Error as error:
    print("Database error:", error)

finally:
    cursor.close()
    connection.close()