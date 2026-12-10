import mysql.connector

connection = mysql.connector.connect(
    host="localhost",
    user="campuscare_app",
    password="AKLM@AIML",
    database="campuscare_ai"
)

cursor = connection.cursor()

sample_complaints = [
    (
        1,
        "Classroom fan not working",
        "The ceiling fan in the classroom is not working properly.",
        "Block A, Room 101",
        "Electrical",
        "minor",
        1
    ),
    (
        1,
        "Water leakage near washroom",
        "Water is continuously leaking from a tap near the washroom.",
        "Block B, Ground Floor",
        "Plumbing",
        "moderate",
        2
    ),
    (
        1,
        "Broken classroom window",
        "One of the classroom windows is broken and needs repair.",
        "Block A, Room 205",
        "Infrastructure",
        "major",
        4
    ),
    (
        2,
        "Wi-Fi not working",
        "The campus Wi-Fi connection is unavailable in the library.",
        "Central Library",
        "IT Support",
        "moderate",
        5
    ),
    (
        2,
        "Classroom cleaning required",
        "The classroom needs proper cleaning before the next session.",
        "Block C, Room 103",
        "Housekeeping",
        "minor",
        3
    )
]

try:
    inserted_count = 0

    for complaint in sample_complaints:
        user_id, title, description, location, category, severity, department_id = complaint

        cursor.execute("""
            SELECT complaint_id
            FROM complaints
            WHERE user_id = %s
              AND complaint_title = %s
              AND location = %s
        """, (user_id, title, location))

        if cursor.fetchone():
            print("Already exists:", title)
            continue

        cursor.execute("""
            INSERT INTO complaints (
                user_id,
                complaint_title,
                complaint_description,
                location,
                category,
                severity,
                department_id,
                status
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            user_id,
            title,
            description,
            location,
            category,
            severity,
            department_id,
            "submitted"
        ))

        inserted_count += 1

    connection.commit()

    print(f"\n{inserted_count} sample complaints inserted!")

    cursor.execute("""
        SELECT complaint_id, complaint_title, category, severity, status
        FROM complaints
    """)

    print("\nComplaints in CampusCare AI:")
    for row in cursor.fetchall():
        print(row)

except mysql.connector.Error as error:
    connection.rollback()
    print("Database error:", error)

finally:
    cursor.close()
    connection.close()