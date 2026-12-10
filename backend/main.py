from fastapi import FastAPI
from backend.database import get_db_connection
from backend.auth import router as auth_router
from backend.complaint_routes import router as complaint_router
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(
    title="AI Powered Smart Campus Complaint Management System",
    description="Backend API for campus complaint management",
    version="1.0.0"
)
app.include_router(auth_router)
app.include_router(complaint_router)

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")

app.mount(
    "/static",
    StaticFiles(directory=str(FRONTEND_DIR)),
    name="static"
)                              

@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }
@app.get("/db-health")
def database_health():
    connection = get_db_connection()

    if connection is None:
        return {
            "status": "error",
            "message": "Database connection failed"
        }

    try:
        cursor = connection.cursor()
        cursor.execute("SELECT DATABASE()")
        database_name = cursor.fetchone()[0]

        cursor.close()
        connection.close()

        return {
            "status": "connected",
            "database": database_name
        }

    except Exception as error:
        connection.close()
        return {
            "status": "error",
            "message": str(error)
        }