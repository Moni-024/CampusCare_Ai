import mysql.connector
from mysql.connector import Error

def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="campuscare_app",
            password="AKLM@AIML",
            database="campuscare_ai"
        )

        return connection

    except Error as error:
        print("Database connection error:", error)
        return None