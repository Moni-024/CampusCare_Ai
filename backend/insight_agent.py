from backend.database import get_db_connection


def generate_campus_insights():

    connection = get_db_connection()

    if connection is None:
        return {"error": "Database connection failed"}

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                COUNT(*) AS total,
                SUM(status = 'resolved') AS resolved,
                SUM(status <> 'resolved') AS unresolved
            FROM complaints
        """)

        summary = cursor.fetchone()

        cursor.execute("""
            SELECT category, COUNT(*) AS total
            FROM complaints
            WHERE category IS NOT NULL
            GROUP BY category
            ORDER BY total DESC
        """)

        categories = cursor.fetchall()

        cursor.execute("""
            SELECT location, COUNT(*) AS total
            FROM complaints
            GROUP BY location
            ORDER BY total DESC
            LIMIT 5
        """)

        locations = cursor.fetchall()

        return {
            "total_complaints": summary["total"] or 0,
            "resolved_complaints": summary["resolved"] or 0,
            "unresolved_complaints": summary["unresolved"] or 0,
            "complaints_by_category": categories,
            "frequently_reported_locations": locations
        }

    finally:
        cursor.close()
        connection.close()