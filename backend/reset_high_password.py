import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from backend.database import get_db_connection
from backend.auth import pwd_context

accounts = {
    "campuscare09+hod@gmail.com": "Hod@12345",
    "campuscare09+vp@gmail.com": "Vice@12345",
    "campuscare09+principal@gmail.com": "Principal@12345"
}

connection = get_db_connection()
cursor = connection.cursor()

try:
    for email, password in accounts.items():
        hashed = pwd_context.hash(password)

        cursor.execute(
            "UPDATE users SET password_hash = %s WHERE email = %s",
            (hashed, email)
        )

        print(email, "updated:", cursor.rowcount)

    connection.commit()
    print("Authority password reset completed!")

finally:
    cursor.close()
    connection.close()