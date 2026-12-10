import mysql.connector
from werkzeug.security import generate_password_hash
from getpass import getpass

# Connect to CampusCare AI database
connection = mysql.connector.connect(
    host="localhost",
    user="campuscare_app",
    password="AKLM@AIML",
    database="campuscare_ai"
)

cursor = connection.cursor()

# Sample authority accounts
authorities = [
    ("Department HOD", "hod@campuscare.test", "hod", "HOD001"),
    ("Vice Principal", "vp@campuscare.test", "vice_principal", "VP001"),
    ("Principal", "principal@campuscare.test", "principal", "PRI001")
]

try:
    for name, email, role, campus_id in authorities:
        print(f"\nCreate password for {name}")
        password = getpass("Enter password: ")

        if len(password) < 10:
            print("Password must contain at least 10 characters.")
            continue

        password_hash = generate_password_hash(password)

        cursor.execute(
            """
            INSERT INTO users
            (full_name, email, password_hash, role, campus_id)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (name, email, password_hash, role, campus_id)
        )

        print(f"{role} account created successfully!")

    connection.commit()

except mysql.connector.Error as error:
    connection.rollback()
    print("Database error:", error)

finally:
    cursor.close()
    connection.close()
    print("\nDatabase connection closed.")