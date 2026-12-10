from difflib import get_close_matches
from backend.database import get_db_connection


# Correct common typing mistakes and similar words
KEYWORDS = [
    "hello", "hi", "hey", "help",
    "how", "many", "total", "count",
    "complaint", "complaints", "status",
    "progress", "deadline", "due",
    "date", "list", "show", "my",
    "what", "when", "where", "submitted",
    "track", "details"
]


def correct_question(question):
    """Correct words that closely match chatbot keywords."""

    corrected_words = []

    for word in question.lower().split():

        # Preserve complaint IDs
        if word.isdigit():
            corrected_words.append(word)
            continue

        # Match only words with at least 3 characters
        if len(word) >= 3:
            match = get_close_matches(
                word,
                KEYWORDS,
                n=1,
                cutoff=0.78
            )

            if match:
                word = match[0]

        corrected_words.append(word)

    return " ".join(corrected_words)


def answer_question(user_id, role, question):
    """
    CampusCare AI - Improved Database-powered Chatbot.
    Handles common spelling mistakes and retrieves actual records.
    """

    original_question = question.strip().lower()

    if not original_question:
        return "Please enter a question so I can help you."

    # Handle greetings before checking the database
    greetings = ["hi", "hello", "hey", "good morning",
                 "good afternoon", "good evening"]

    if original_question in greetings:
        return (
            "Hello! Welcome to CampusCare AI. "
            "How can I help you with your campus complaints today?"
        )

    # Correct common spelling mistakes
    question = correct_question(original_question)

    connection = get_db_connection()

    if connection is None:
        return "Unable to connect to the complaint database."

    cursor = connection.cursor(dictionary=True)

    try:
        # Retrieve only this user's complaints
        cursor.execute("""
            SELECT
                complaint_id,
                complaint_title,
                category,
                severity,
                status,
                location,
                deadline,
                created_at
            FROM complaints
            WHERE user_id = %s
            ORDER BY created_at DESC
        """, (user_id,))

        complaints = cursor.fetchall()

        # Count complaints
        if "how many" in question or "total" in question or "count" in question:
            return f"You have submitted {len(complaints)} complaints."

        # Find complaint ID
        complaint_id = None

        for word in question.replace("#", " ").split():
            if word.isdigit():
                complaint_id = int(word)
                break

        if complaint_id is not None:

            selected = next(
                (c for c in complaints
                 if c["complaint_id"] == complaint_id),
                None
            )

            if selected is None:
                return "That complaint was not found in your records."

            if "deadline" in question or "due" in question:
                return (
                    f"Complaint #{complaint_id} deadline is "
                    f"{selected['deadline']}."
                )

            if "status" in question or "progress" in question:
                return (
                    f"Complaint #{complaint_id} is currently "
                    f"{selected['status']}."
                )

            return (
                f"Complaint #{complaint_id}: "
                f"{selected['complaint_title']}. "
                f"Category: {selected['category']}. "
                f"Severity: {selected['severity']}. "
                f"Status: {selected['status']}. "
                f"Deadline: {selected['deadline']}."
            )

        # No complaints available
        if not complaints:
            return "You have not submitted any complaints yet."

        # General status question
        if "status" in question or "progress" in question:
            return "\n".join(
                f"Complaint #{c['complaint_id']}: {c['status']}"
                for c in complaints
            )

        # Deadline question
        if "deadline" in question or "due date" in question:
            return "\n".join(
                f"Complaint #{c['complaint_id']}: Deadline {c['deadline']}"
                for c in complaints
            )

        # List complaints
        if "list" in question or "my complaint" in question or "show" in question:
            return "\n".join(
                f"#{c['complaint_id']} - "
                f"{c['complaint_title']} ({c['status']})"
                for c in complaints
            )

        # Unclear or unrelated question
        return (
            "Sorry, I couldn't understand your question. "
            "Please try asking in a different way.\n\n"
            "You can ask:\n"
            "1. How many complaints have I submitted?\n"
            "2. What is the status of complaint 7?\n"
            "3. What is my complaint deadline?\n"
            "4. List my complaints."
        )

    except Exception as error:
        print("Chatbot error:", error)
        return "Sorry, I could not retrieve your complaint information."

    finally:
        cursor.close()
        connection.close()