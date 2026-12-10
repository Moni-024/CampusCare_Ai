import mysql.connector
from datetime import date, timedelta

from classification_agent import classify_complaint


def run_classification():

    connection = None
    cursor = None

    try:
        # Connect to CampusCare AI database
        connection = mysql.connector.connect(
            host="localhost",
            user="campuscare_app",
            password="AKLM@AIML",
            database="campuscare_ai"
        )

        cursor = connection.cursor(dictionary=True)

        print("Connected to CampusCare AI database!")

        # Get department names and IDs
        cursor.execute(
            "SELECT department_id, department_name FROM departments"
        )

        departments = {
            row["department_name"]: row["department_id"]
            for row in cursor.fetchall()
        }

        # Fetch complaints awaiting classification
        cursor.execute("""
            SELECT complaint_id, complaint_title, complaint_description
            FROM complaints
            WHERE status = 'submitted'
            AND ai_classified=FALSE
        """)

        complaints = cursor.fetchall()

        if not complaints:
            print("No submitted complaints found.")
            return

        print(f"\nFound {len(complaints)} complaints to analyze.")

        for complaint in complaints:

            complaint_id = complaint["complaint_id"]

            # Combine title and description
            complaint_text = (
                complaint["complaint_title"] + " " +
                complaint["complaint_description"]
            )

            # Run Agent 1
            result = classify_complaint(complaint_text)

            category = result["category"]
            severity = result["severity"]
            department = result["department"]
            deadline_days = result["suggested_deadline_days"]

            # Find matching department ID
            department_id = departments.get(department)

            if department_id is None:
                print(
                    f"Complaint {complaint_id}: "
                    f"Department '{department}' not found. Skipped."
                )
                continue

            # Calculate suggested deadline
            deadline = date.today() + timedelta(days=deadline_days)

            # Update complaint in MySQL
            cursor.execute("""
                UPDATE complaints
                SET category = %s,
                    severity = %s,
                    department_id = %s,
                    deadline = %s,
                    ai_classified=TRUE
                WHERE complaint_id = %s
                  AND status = 'submitted'
            """, (
                category,
                severity,
                department_id,
                deadline,
                complaint_id
            ))

            print(f"\nComplaint ID: {complaint_id}")
            print("Category:", category)
            print("Severity:", severity)
            print("Department:", department)
            print("Suggested deadline:", deadline)

            if deadline_days == 0:
                print("SAFETY ALERT: Immediate attention required!")

        # Save all successful updates
        connection.commit()

        print("\nAll classification updates saved successfully!")

    except mysql.connector.Error as error:
        if connection and connection.is_connected():
            connection.rollback()

        print("Database error:", error)

    except Exception as error:
        if connection and connection.is_connected():
            connection.rollback()

        print("Error:", error)

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

        print("\nDatabase connection closed.")


if __name__ == "__main__":
    run_classification()