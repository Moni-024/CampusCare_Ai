from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext
from jose import jwt
from datetime import datetime, timedelta
from backend.database import get_db_connection
import hashlib
import hmac

router = APIRouter(prefix="/auth", tags=["Authentication"])

pwd_context = CryptContext(
    schemes=["bcrypt","scrypt"],
    deprecated="auto"
)

SECRET_KEY = "CHANGE_THIS_TO_A_LONG_RANDOM_SECRET"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


def verify_password(plain_password, hashed_password):
    if not hashed_password:
        return False

    try:
        # Check PBKDF2-SHA256 format
        if ":" in hashed_password:
            salt_hex, stored_hash = hashed_password.split(":", 1)

            salt = bytes.fromhex(salt_hex)

            calculated_hash = hashlib.pbkdf2_hmac(
                "sha256",
                plain_password.encode(),
                salt,
                100000
            ).hex()

            return hmac.compare_digest(
                calculated_hash,
                stored_hash
            )

        # Support existing bcrypt/scrypt hashes too
        return pwd_context.verify(
            plain_password,
            hashed_password
        )

    except Exception:
        return False

def create_access_token(data: dict):
    payload = data.copy()
    payload["exp"] = datetime.utcnow() + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
@router.post("/login")
def login(request: LoginRequest):

    connection = get_db_connection()

    if connection is None:
        raise HTTPException(
            status_code=500,
            detail="Database connection failed"
        )

    cursor = None

    try:
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT user_id, full_name, email,
                   password_hash, role, campus_id
            FROM users
            WHERE email = %s
            """,
            (request.email,)
        )

        user = cursor.fetchone()

        print("ADMIN USER FOUND:", bool(user))

        if user:
           print("PASSWORD MATCH:", verify_password(
             request.password,
             user["password_hash"]
           ))

        if not user:
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )

        if not verify_password(
            request.password,
            user["password_hash"]
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )

        access_token = create_access_token({
            "sub": str(user["user_id"]),
            "role": user["role"]
        })

        return {
            "message": "Login successful",
            "access_token": access_token,
            "token_type": "bearer",
            "user": {
                "user_id": user["user_id"],
                "full_name": user["full_name"],
                "email": user["email"],
                "role": user["role"],
                "campus_id": user["campus_id"]
            }
        }

    finally:
        if cursor:
            cursor.close()
        connection.close()