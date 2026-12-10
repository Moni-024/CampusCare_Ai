import os
import hashlib

from backend.database import get_db_connection

# Choose a new admin password
new_password = "Admin@2026"

# Generate password hash in the same format as seed_data.py
salt = os.urandom(16)
hashed = hashlib.pbkdf2_hmac(
    "sha256",
    new_password.encode(),
    salt,
    100000
)

password_hash = salt.hex() + ":" + hashed.hex()

connection = get_db_connection()
cursor = connection.cursor()

try:
    cursor.execute(
        """
        UPDATE users
        SET password_hash = %s
        WHERE email = %s AND role = 'admin'
        """,
        (password_hash, "admin@example.com")
    )

    connection.commit()

    print("Admin password updated successfully!")
    print("Updated accounts:", cursor.rowcount)

finally:
    cursor.close()
    connection.close()