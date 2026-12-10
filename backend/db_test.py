import mysql.connector

try:
    connection = mysql.connector.connect(
        host="localhost",
        user="campuscare_app",
        password="AKLM@AIML",
        database="campuscare_ai"
    )

    if connection.is_connected():
        print("Successfully connected to CampusCare AI database!")

        cursor = connection.cursor()
        cursor.execute("SHOW TABLES")

        print("\nTables in our database:")
        for table in cursor.fetchall():
            print(table[0])

        cursor.close()
        connection.close()

except mysql.connector.Error as error:
    print("Database connection failed:", error)