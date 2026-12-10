"""
CampusCare AI
Agent 2: Smart Escalation Agent
Gmail SMTP Integration
"""

import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

from dotenv import load_dotenv
from backend.database import get_db_connection


# Load Gmail credentials
ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(ENV_PATH)

EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
EMAIL_APP_PASSWORD = os.getenv("EMAIL_APP_PASSWORD", "").replace(" ", "")

ESCALATION_LEVELS = [
    ("hod", 5, "HOD"),
    ("vice_principal", 6, "Vice Principal"),
    ("principal", 7, "Principal")
]

ESCALATION_WAIT_DAYS = 3


def send_email(to_email, subject, body):
    """Send an email using Gmail SMTP."""

    if not EMAIL_ADDRESS or not EMAIL_APP_PASSWORD:
        raise RuntimeError("Gmail credentials missing in backend/.env")

    message = EmailMessage()
    message["From"] = EMAIL_ADDRESS
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP("smtp.gmail.com", 587, timeout=30) as server:
        server.starttls()
        server.login(EMAIL_ADDRESS, EMAIL_APP_PASSWORD)
        server.send_message(message)


def find_overdue_complaints():
    connection = get_db_connection()

    if connection is None:
        raise RuntimeError("Database connection failed")

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT complaint_id, complaint_title, status, deadline
            FROM complaints
            WHERE deadline < CURDATE()
              AND status <> 'resolved'
              AND deadline IS NOT NULL
            ORDER BY deadline ASC
        """)
        return cursor.fetchall()

    finally:
        cursor.close()
        connection.close()


def get_next_authority(cursor, complaint_id):

    cursor.execute("""
        SELECT escalation_level, escalated_at
        FROM escalation_history
        WHERE complaint_id = %s
        ORDER BY escalated_at DESC, escalation_id DESC
        LIMIT 1
    """, (complaint_id,))

    previous = cursor.fetchone()

    if previous is None:
        return ESCALATION_LEVELS[0]

    previous_level = previous["escalation_level"]

    previous_index = next(
        (
            i for i, level in enumerate(ESCALATION_LEVELS)
            if level[2].lower() == previous_level.lower()
        ),
        None
    )

    if previous_index is None:
        return None

    if previous_index >= len(ESCALATION_LEVELS) - 1:
        return None

    cursor.execute("""
        SELECT
            CASE
                WHEN escalated_at <=
                    DATE_SUB(NOW(), INTERVAL %s DAY)
                THEN 1
                ELSE 0
            END AS can_escalate
        FROM escalation_history
        WHERE complaint_id = %s
        ORDER BY escalated_at DESC, escalation_id DESC
        LIMIT 1
    """, (ESCALATION_WAIT_DAYS, complaint_id))

    waiting = cursor.fetchone()

    if not waiting or not waiting["can_escalate"]:
        return None

    return ESCALATION_LEVELS[previous_index + 1]


def process_escalations():
    """Create escalation records for overdue complaints."""

    connection = get_db_connection()

    if connection is None:
        raise RuntimeError("Database connection failed")

    cursor = connection.cursor(dictionary=True)
    escalated_complaints = []

    try:
        cursor.execute("""
            SELECT complaint_id, complaint_title, status, deadline
            FROM complaints
            WHERE deadline < CURDATE()
              AND status <> 'resolved'
              AND deadline IS NOT NULL
            ORDER BY deadline ASC
        """)

        overdue_complaints = cursor.fetchall()

        print("\n--- CampusCare AI: Smart Escalation Agent ---")

        for complaint in overdue_complaints:

            complaint_id = complaint["complaint_id"]

            next_authority = get_next_authority(cursor, complaint_id)

            if next_authority is None:
                continue

            role, authority_id, authority_name = next_authority

            cursor.execute("""
                SELECT user_id
                FROM users
                WHERE user_id = %s
                  AND role = %s
                  AND is_active = 1
            """, (authority_id, role))

            if cursor.fetchone() is None:
                print(f"{authority_name} account unavailable.")
                continue

            reason = (
                f"Complaint deadline {complaint['deadline']} has passed. "
                f"Current status: {complaint['status']}."
            )

            cursor.execute("""
                INSERT INTO escalation_history
                (
                    complaint_id,
                    escalated_to,
                    escalation_level,
                    reason,
                    notification_status
                )
                VALUES (%s, %s, %s, %s, 'pending')
            """, (
                complaint_id,
                authority_id,
                authority_name,
                reason
            ))

            escalated_complaints.append(complaint_id)

            print(
                f"Complaint {complaint_id} escalated to "
                f"{authority_name}."
            )

        connection.commit()

        print("New escalation records:", len(escalated_complaints))
        return escalated_complaints

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()


def send_pending_escalation_emails():
    """Send emails for pending escalation records."""

    connection = get_db_connection()

    if connection is None:
        raise RuntimeError("Database connection failed")

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                eh.escalation_id,
                eh.complaint_id,
                eh.escalation_level,
                eh.reason,
                c.complaint_title,
                c.location,
                c.status,
                c.deadline,
                u.full_name,
                u.email
            FROM escalation_history eh
            JOIN complaints c
                ON c.complaint_id = eh.complaint_id
            JOIN users u
                ON u.user_id = eh.escalated_to
            WHERE eh.notification_status = 'pending'
            ORDER BY eh.escalated_at ASC
        """)

        pending_records = cursor.fetchall()

        print("\n--- Sending escalation emails ---")

        if not pending_records:
            print("No pending escalation emails.")
            return

        for record in pending_records:

            escalation_id = record["escalation_id"]

            try:
                if not record["email"]:
                    raise ValueError("Authority email address is missing")

                subject = (
                    f"CampusCare AI: Complaint #{record['complaint_id']} "
                    f"Escalated to {record['escalation_level']}"
                )

                body = f"""
Dear {record['full_name']},

A campus complaint has been escalated to you.

Complaint ID: {record['complaint_id']}
Complaint Title: {record['complaint_title']}
Location: {record['location']}
Current Status: {record['status']}
Deadline: {record['deadline']}

Escalation Level: {record['escalation_level']}

Reason:
{record['reason']}

Please review this complaint and take the necessary action.

Regards,
CampusCare AI
Smart Campus Complaint Management System
"""

                send_email(record["email"], subject, body)

                cursor.execute("""
                    UPDATE escalation_history
                    SET notification_status = 'sent'
                    WHERE escalation_id = %s
                """, (escalation_id,))

                connection.commit()

                print(
                    f"Email sent for complaint "
                    f"{record['complaint_id']} to "
                    f"{record['email']}"
                )

            except Exception as error:

                connection.rollback()

                cursor.execute("""
                    UPDATE escalation_history
                    SET notification_status = 'failed'
                    WHERE escalation_id = %s
                """, (escalation_id,))

                connection.commit()

                print(
                    f"Email failed for escalation {escalation_id}: "
                    f"{error}"
                )

    finally:
        cursor.close()
        connection.close()


if __name__ == "__main__":

    process_escalations()
    send_pending_escalation_emails()