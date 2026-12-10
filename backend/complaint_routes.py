import uuid
from backend.insight_agent import generate_campus_insights
from pathlib import Path
from datetime import date, timedelta

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError

from backend.database import get_db_connection
from backend.auth import SECRET_KEY, ALGORITHM
from backend.classification_agent import classify_complaint
from backend.chatbot_agent import answer_question


router = APIRouter(
    prefix="/complaints",
    tags=["Complaints"]
)

security = HTTPBearer()

UPLOAD_DIR = Path(__file__).resolve().parent / "uploads" / "complaints"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 5 * 1024 * 1024

ALLOWED_IMAGES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp"
}


# ------------------------------------------
# AUTHENTICATION
# ------------------------------------------

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")
        role = payload.get("role")

        if not user_id or not role:
            raise HTTPException(
                status_code=401,
                detail="Invalid login token"
            )

        return {
            "user_id": int(user_id),
            "role": role
        }

    except (JWTError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )


# ------------------------------------------
# IMAGE VALIDATION
# ------------------------------------------

def validate_image(content_type, data):

    if content_type not in ALLOWED_IMAGES:
        raise HTTPException(
            status_code=400,
            detail="Only JPG, PNG and WEBP images are allowed"
        )

    valid_signature = (
        (
            content_type == "image/jpeg"
            and data.startswith(b"\xff\xd8\xff")
        )
        or (
            content_type == "image/png"
            and data.startswith(b"\x89PNG\r\n\x1a\n")
        )
        or (
            content_type == "image/webp"
            and len(data) >= 12
            and data.startswith(b"RIFF")
            and data[8:12] == b"WEBP"
        )
    )

    if not valid_signature:
        raise HTTPException(
            status_code=400,
            detail="Uploaded file is not a valid image"
        )


# ------------------------------------------
# CREATE COMPLAINT
# ------------------------------------------

@router.post("/create")
async def create_complaint(

    complaint_title: str = Form(...),
    complaint_description: str = Form(...),
    location: str = Form(...),
    photo: UploadFile | None = File(default=None),

    current_user: dict = Depends(get_current_user)

):

    # Check user role
    if current_user["role"] not in ("student", "teacher"):
        raise HTTPException(
            status_code=403,
            detail="Only students and teachers can submit complaints"
        )

    # Clean input values
    complaint_title = complaint_title.strip()
    complaint_description = complaint_description.strip()
    location = location.strip()

    if not complaint_title or not complaint_description or not location:
        raise HTTPException(
            status_code=400,
            detail="Title, description and location are required"
        )

    if len(complaint_title) > 150 or len(location) > 150:
        raise HTTPException(
            status_code=400,
            detail="Title or location exceeds the allowed length"
        )

    saved_path = None
    connection = None
    cursor = None

    try:

        # ----------------------------------
        # IMAGE UPLOAD
        # ----------------------------------

        photo_path = None

        if photo is not None and photo.filename:

            content_type = photo.content_type

            if content_type not in ALLOWED_IMAGES:
                raise HTTPException(
                    status_code=400,
                    detail="Only JPG, PNG and WEBP images are allowed"
                )

            image_data = await photo.read(MAX_FILE_SIZE + 1)

            if len(image_data) > MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=400,
                    detail="Image must be 5 MB or smaller"
                )

            validate_image(content_type, image_data)

            extension = ALLOWED_IMAGES[content_type]
            filename = f"{uuid.uuid4().hex}{extension}"

            saved_path = UPLOAD_DIR / filename
            saved_path.write_bytes(image_data)

            photo_path = f"uploads/complaints/{filename}"

        # ----------------------------------
        # DATABASE CONNECTION
        # ----------------------------------

        connection = get_db_connection()

        if connection is None:
            raise HTTPException(
                status_code=500,
                detail="Database connection failed"
            )

        cursor = connection.cursor()

        # ----------------------------------
        # AI COMPLAINT CLASSIFICATION
        # ----------------------------------

        ai_result = classify_complaint(
            complaint_title + " " + complaint_description
        )

        # ----------------------------------
        # FIND DEPARTMENT ID
        # ----------------------------------

        cursor.execute(
            """
            SELECT department_id
            FROM departments
            WHERE department_name = %s
            """,
            (ai_result["department"],)
        )

        department = cursor.fetchone()

        if department is None:
            raise HTTPException(
                status_code=500,
                detail="AI department mapping not found"
            )

        department_id = department[0]

        # ----------------------------------
        # CALCULATE SUGGESTED DEADLINE
        # ----------------------------------

        deadline = date.today() + timedelta(
            days=ai_result["suggested_deadline_days"]
        )

        # ----------------------------------
        # SAVE COMPLAINT WITH AI RESULTS
        # ----------------------------------

        cursor.execute(
            """
            INSERT INTO complaints
            (
                user_id,
                complaint_title,
                complaint_description,
                location,
                photo_path,
                category,
                severity,
                department_id,
                deadline,
                ai_classified
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                current_user["user_id"],
                complaint_title,
                complaint_description,
                location,
                photo_path,
                ai_result["category"],
                ai_result["severity"],
                department_id,
                deadline,
                1
            )
        )

        complaint_id = cursor.lastrowid

        connection.commit()

        return {
            "message": "Complaint submitted successfully",
            "complaint_id": complaint_id,
            "status": "submitted",
            "ai_analysis": {
                "category": ai_result["category"],
                "severity": ai_result["severity"],
                "department": ai_result["department"],
                "suggested_deadline_days": ai_result["suggested_deadline_days"],
                "deadline": deadline.isoformat()
            }
        }

    # --------------------------------------
    # ERROR HANDLING
    # --------------------------------------

    except HTTPException:

        if connection:
            connection.rollback()

        if saved_path and saved_path.exists():
            saved_path.unlink()

        raise

    except Exception as error:

        print("Complaint submission error:", error)

        if connection:
            connection.rollback()

        if saved_path and saved_path.exists():
            saved_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="Unable to submit complaint"
        )

    # --------------------------------------
    # CLOSE DATABASE CONNECTION
    # --------------------------------------

    finally:

        if cursor:
            cursor.close()

        if connection:
            connection.close()

        if photo:
            await photo.close()

# ------------------------------------------
# CAMPUSCARE AI CHATBOT
# ------------------------------------------

@router.post("/chatbot")
async def campuscare_chatbot(
    question: str = Form(...),
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] not in ("student", "teacher"):
        raise HTTPException(
            status_code=403,
            detail="Chatbot access is not allowed for this role"
        )

    if not question.strip():
        raise HTTPException(
            status_code=400,
            detail="Please enter a question"
        )

    answer = answer_question(
        current_user["user_id"],
        current_user["role"],
        question
    )

    return {
        "question": question,
        "answer": answer
    }
# ------------------------------------------
# STUDENT - VIEW MY COMPLAINTS
# ------------------------------------------

@router.get("/my-complaints")
def get_my_complaints(
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] not in ("student", "teacher"):
        raise HTTPException(
            status_code=403,
            detail="Access not allowed"
        )

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Database connection failed"
        )

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                c.complaint_id,
                c.complaint_title,
                c.complaint_description,
                c.location,
                c.category,
                c.severity,
                d.department_name,
                c.status,
                c.deadline,
                c.created_at
            FROM complaints c
            LEFT JOIN departments d
                ON c.department_id = d.department_id
            WHERE c.user_id = %s
            ORDER BY c.created_at DESC
        """, (current_user["user_id"],))

        complaints = cursor.fetchall()

        return {
            "total_complaints": len(complaints),
            "complaints": complaints
        }

    except Exception as error:
        print("My complaints error:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve complaints"
        )

    finally:
        cursor.close()
        connection.close()

# ------------------------------------------
# ADMIN / AUTHORITIES - VIEW COMPLAINTS
# ------------------------------------------

@router.get("/admin/all")
def get_all_complaints(
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] not in [
        "admin", "hod", "vice_principal", "principal"
    ]:
        raise HTTPException(
            status_code=403,
            detail="You are not authorized to view complaints"
        )

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Database connection failed"
        )

    cursor = connection.cursor(dictionary=True)

    try:
        if current_user["role"] == "admin":
            cursor.execute("""
                SELECT
                    c.complaint_id,
                    c.complaint_title,
                    c.complaint_description,
                    c.location,
                    c.category,
                    c.severity,
                    d.department_name,
                    c.status,
                    c.deadline,
                    c.created_at,
                    u.full_name AS submitted_by,
                    u.role AS submitted_by_role
                FROM complaints c
                LEFT JOIN departments d
                    ON c.department_id = d.department_id
                LEFT JOIN users u
                    ON c.user_id = u.user_id
                ORDER BY c.created_at DESC
            """)
        else:
            cursor.execute("""
                SELECT
                    c.complaint_id,
                    c.complaint_title,
                    c.complaint_description,
                    c.location,
                    c.category,
                    c.severity,
                    d.department_name,
                    c.status,
                    c.deadline,
                    c.created_at,
                    u.full_name AS submitted_by,
                    u.role AS submitted_by_role
                FROM complaints c
                LEFT JOIN departments d
                    ON c.department_id = d.department_id
                LEFT JOIN users u
                    ON c.user_id = u.user_id
                INNER JOIN escalation_history eh
                    ON eh.complaint_id = c.complaint_id
                WHERE eh.escalated_to = %s
                AND eh.escalation_id = (
                    SELECT MAX(eh2.escalation_id)
                    FROM escalation_history eh2
                    WHERE eh2.complaint_id = c.complaint_id
                )
                ORDER BY c.created_at DESC
            """, (current_user["user_id"],))

        complaints = cursor.fetchall()

        return {
            "total_complaints": len(complaints),
            "complaints": complaints
        }

    except Exception as error:
        print("Admin complaints error:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve all complaints"
        )

    finally:
        cursor.close()
        connection.close()

# ------------------------------------------
# ADMIN - ASSIGN COMPLAINT TO MAINTENANCE STAFF
# ------------------------------------------

@router.post("/admin/assign")
def assign_complaint(
    complaint_id: int = Form(...),
    assigned_staff_id: int = Form(...),
    task_description: str = Form(...),
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only admin can assign complaints"
        )

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Database connection failed"
        )

    cursor = connection.cursor(dictionary=True)

    try:
        # Check whether complaint exists
        cursor.execute(
            "SELECT complaint_id FROM complaints WHERE complaint_id = %s",
            (complaint_id,)
        )

        complaint = cursor.fetchone()

        if not complaint:
            raise HTTPException(
                status_code=404,
                detail="Complaint not found"
            )

        # Check whether assigned staff exists
        cursor.execute(
            """
            SELECT user_id, full_name
            FROM users
            WHERE user_id = %s
              AND role = 'maintenance'
              AND is_active = 1
            """,
            (assigned_staff_id,)
        )

        staff = cursor.fetchone()

        if not staff:
            raise HTTPException(
                status_code=404,
                detail="Active maintenance staff not found"
            )

        # Create maintenance task
        cursor.execute(
            """
            INSERT INTO maintenance_tasks
            (
                complaint_id,
                assigned_staff_id,
                assigned_by,
                task_description,
                task_status
            )
            VALUES (%s, %s, %s, %s, 'assigned')
            """,
            (
                complaint_id,
                assigned_staff_id,
                current_user["user_id"],
                task_description.strip()
            )
        )

        task_id = cursor.lastrowid

        # Update complaint status
        cursor.execute(
            """
            UPDATE complaints
            SET status = 'assigned'
            WHERE complaint_id = %s
            """,
            (complaint_id,)
        )

        connection.commit()

        return {
            "message": "Complaint assigned successfully",
            "task_id": task_id,
            "complaint_id": complaint_id,
            "assigned_staff": staff["full_name"],
            "assigned_staff_id": assigned_staff_id,
            "task_status": "assigned"
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception as error:
        connection.rollback()
        print("Assignment error:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to assign complaint"
        )

    finally:
        cursor.close()
        connection.close()

# ------------------------------------------
# MAINTENANCE STAFF - VIEW MY TASKS
# ------------------------------------------

@router.get("/maintenance/my-tasks")
def get_my_maintenance_tasks(
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "maintenance":
        raise HTTPException(
            status_code=403,
            detail="Only maintenance staff can view these tasks"
        )

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Database connection failed"
        )

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute(
            """
            SELECT
                mt.task_id,
                mt.complaint_id,
                mt.task_description,
                mt.task_status,
                mt.assigned_at,
                mt.completed_at,
                c.complaint_title,
                c.complaint_description,
                c.location,
                c.category,
                c.severity,
                c.deadline
            FROM maintenance_tasks mt
            JOIN complaints c
                ON mt.complaint_id = c.complaint_id
            WHERE mt.assigned_staff_id = %s
            ORDER BY mt.assigned_at DESC
            """,
            (current_user["user_id"],)
        )

        tasks = cursor.fetchall()

        return {
            "total_tasks": len(tasks),
            "tasks": tasks
        }

    except Exception as error:
        print("Maintenance tasks error:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve maintenance tasks"
        )

    finally:
        cursor.close()
        connection.close()

# ------------------------------------------
# MAINTENANCE STAFF - UPDATE TASK STATUS
# ------------------------------------------

@router.post("/maintenance/update-task")
async def update_maintenance_task(
    task_id: int = Form(...),
    task_status: str = Form(...),
    photo: UploadFile | None = File(default=None),
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "maintenance":
        raise HTTPException(
            status_code=403,
            detail="Only maintenance staff can update tasks"
        )

    if task_status not in ("in_progress", "completed"):
        raise HTTPException(
            status_code=400,
            detail="Status must be in_progress or completed"
        )

    if task_status == "completed" and (
        photo is None or not photo.filename
    ):
        raise HTTPException(
            status_code=400,
            detail="Upload a resolution photo before completing the task"
        )

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Database connection failed"
        )

    cursor = connection.cursor(dictionary=True)
    saved_path = None

    try:
        cursor.execute(
            """
            SELECT task_id, complaint_id
            FROM maintenance_tasks
            WHERE task_id = %s
              AND assigned_staff_id = %s
            """,
            (task_id, current_user["user_id"])
        )

        task = cursor.fetchone()

        if not task:
            raise HTTPException(
                status_code=404,
                detail="Assigned task not found"
            )

        resolution_photo_path = None

        if photo is not None and photo.filename:
            if photo.content_type not in ALLOWED_IMAGES:
                raise HTTPException(
                    status_code=400,
                    detail="Only JPG, PNG and WEBP images are allowed"
                )

            image_data = await photo.read(MAX_FILE_SIZE + 1)

            if len(image_data) > MAX_FILE_SIZE:
                raise HTTPException(
                    status_code=400,
                    detail="Image must be 5 MB or smaller"
                )

            validate_image(photo.content_type, image_data)

            resolution_dir = (
                Path(__file__).resolve().parent
                / "uploads"
                / "resolutions"
            )
            resolution_dir.mkdir(parents=True, exist_ok=True)

            extension = ALLOWED_IMAGES[photo.content_type]
            filename = f"{uuid.uuid4().hex}{extension}"

            saved_path = resolution_dir / filename
            saved_path.write_bytes(image_data)

            resolution_photo_path = f"uploads/resolutions/{filename}"

        if task_status == "completed":
            cursor.execute(
                """
                UPDATE maintenance_tasks
                SET task_status = 'completed',
                    completed_at = CURRENT_TIMESTAMP,
                    resolution_photo_path = %s
                WHERE task_id = %s
                  AND assigned_staff_id = %s
                """,
                (
                    resolution_photo_path,
                    task_id,
                    current_user["user_id"]
                )
            )

            cursor.execute(
                """
                UPDATE complaints
                SET status = 'work_completed'
                WHERE complaint_id = %s
                """,
                (task["complaint_id"],)
            )

        else:
            cursor.execute(
                """
                UPDATE maintenance_tasks
                SET task_status = 'in_progress'
                WHERE task_id = %s
                  AND assigned_staff_id = %s
                """,
                (task_id, current_user["user_id"])
            )

            cursor.execute(
                """
                UPDATE complaints
                SET status = 'in_progress'
                WHERE complaint_id = %s
                """,
                (task["complaint_id"],)
            )

        connection.commit()

        return {
            "message": "Maintenance task updated successfully",
            "task_id": task_id,
            "task_status": task_status
        }

    except HTTPException:
        connection.rollback()
        if saved_path and saved_path.exists():
            saved_path.unlink()
        raise

    except Exception as error:
        connection.rollback()
        if saved_path and saved_path.exists():
            saved_path.unlink()
        print("Task update error:", error)
        raise HTTPException(
            status_code=500,
            detail="Unable to update maintenance task"
        )

    finally:
        cursor.close()
        connection.close()
        if photo:
            await photo.close()

# ------------------------------------------
# ADMIN - VERIFY COMPLETED MAINTENANCE WORK
# ------------------------------------------

@router.post("/admin/verify-task")
def verify_maintenance_task(
    task_id: int = Form(...),
    decision: str = Form(...),
    current_user: dict = Depends(get_current_user)
):

    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only admin can verify maintenance work"
        )

    if decision not in ("approve", "reject"):
        raise HTTPException(
            status_code=400,
            detail="Decision must be approve or reject"
        )

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Database connection failed"
        )

    cursor = connection.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT task_id, complaint_id, task_status
            FROM maintenance_tasks
            WHERE task_id = %s
        """, (task_id,))

        task = cursor.fetchone()

        if not task:
            raise HTTPException(
                status_code=404,
                detail="Maintenance task not found"
            )

        if task["task_status"] != "completed":
            raise HTTPException(
                status_code=400,
                detail="Only completed tasks can be verified"
            )

        new_complaint_status = (
            "resolved" if decision == "approve" else "reopened"
        )

        new_task_status = (
            "completed" if decision == "approve" else "rejected"
        )

        cursor.execute("""
            UPDATE complaints
            SET status = %s
            WHERE complaint_id = %s
        """, (new_complaint_status, task["complaint_id"]))

        cursor.execute("""
            UPDATE maintenance_tasks
            SET task_status = %s
            WHERE task_id = %s
        """, (new_task_status, task_id))

        connection.commit()

        return {
            "message": "Maintenance work verified successfully",
            "task_id": task_id,
            "complaint_id": task["complaint_id"],
            "decision": decision,
            "complaint_status": new_complaint_status
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception as error:
        connection.rollback()
        print("Task verification error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to verify maintenance work"
        )

    finally:
        cursor.close()
        connection.close()

@router.get("/admin/insights")
def get_campus_insights(current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=403,
            detail="Only admin can view campus insights"
        )

    insights = generate_campus_insights()

    if "error" in insights:
        raise HTTPException(status_code=500, detail=insights["error"])

    return insights