from datetime import datetime, timezone
import re
import socket
from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator
from app.config import settings
from app.db import get_db_connection
from app.security import (
    create_access_token,
    decrypt_phone,
    decode_access_token,
    encrypt_phone,
    hash_password,
    verify_password,
)

ALLOWED_CATEGORIES = {"plumbing", "electrical", "furniture", "cleaning", "internet", "other"}
ALLOWED_PRIORITIES = {"low", "medium", "high"}
ALLOWED_STATUSES = {"pending", "in_progress", "fixed"}

app = FastAPI(title="FixFit Hostel Maintenance API", version="1.0.0")


def ok(data, http_status: int = 200) -> JSONResponse:
    return JSONResponse(status_code=http_status, content={"success": True, "data": data})


def fail(message: str, http_status: int = 400) -> JSONResponse:
    return JSONResponse(status_code=http_status, content={"success": False, "error": message})


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return fail(detail, exc.status_code)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    first_err = exc.errors()[0] if exc.errors() else None
    msg = first_err.get("msg", "Invalid input.") if first_err else "Invalid input."
    return fail(msg, 400)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception):
    return fail("Internal server error.", 500)


# --- Pydantic Schemas ---

class RegisterIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=30)
    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3 or len(v) > 30:
            raise ValueError("Username must be 3 to 30 characters.")
        return v

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        v = v.strip()
        if "@" not in v or "." not in v.split("@")[-1]:
            raise ValueError("Enter a valid email address.")
        return v


class LoginIn(BaseModel):
    username: str
    password: str


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)


class RequestCreateIn(BaseModel):
    room_number: str = Field(..., min_length=1, max_length=50)
    category: str
    description: str = Field(..., min_length=5, max_length=500)
    contact_phone: str
    priority: str

    @field_validator("room_number")
    @classmethod
    def check_room(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Room number is required.")
        return v

    @field_validator("category")
    @classmethod
    def check_category(cls, v: str) -> str:
        if v not in ALLOWED_CATEGORIES:
            raise ValueError("Invalid category.")
        return v

    @field_validator("description")
    @classmethod
    def check_desc(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 5 or len(v) > 500:
            raise ValueError("Description must be 5 to 500 characters.")
        return v

    @field_validator("contact_phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        cleaned = re.sub(r"[+\s\-]", "", v.strip())
        if not re.fullmatch(r"[0-9]{7,15}", cleaned):
            raise ValueError("Contact phone must be 7 to 15 digits.")
        return v.strip()

    @field_validator("priority")
    @classmethod
    def check_priority(cls, v: str) -> str:
        if v not in ALLOWED_PRIORITIES:
            raise ValueError("Invalid priority.")
        return v


class StatusUpdateIn(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def check_status(cls, v: str) -> str:
        if v not in ALLOWED_STATUSES:
            raise ValueError("Invalid status.")
        return v


# --- Auth Helpers ---

def get_current_user(request: Request) -> dict:
    token = request.cookies.get(settings.COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not logged in.")
    payload = decode_access_token(token)
    if not payload or "sub" not in payload or "username" not in payload or "role" not in payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session.")
    return {
        "id": int(payload["sub"]),
        "username": payload["username"],
        "role": payload["role"],
    }


def is_https_request(request: Request) -> bool:
    proto = request.headers.get("x-forwarded-proto", "").lower()
    return proto == "https" or request.url.scheme == "https"


def set_auth_cookie(response: Response, request: Request, token: str) -> None:
    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        max_age=settings.JWT_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=is_https_request(request),
        samesite="lax",
        path="/",
    )


def clear_auth_cookie(response: Response, request: Request) -> None:
    response.delete_cookie(
        key=settings.COOKIE_NAME,
        path="/",
        httponly=True,
        secure=is_https_request(request),
        samesite="lax",
    )


def format_timestamp(ts) -> str:
    if isinstance(ts, datetime):
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return ts.isoformat()
    return str(ts)


# --- Routes ---

@app.get("/api/v1/health")
def health():
    db_ok = False
    try:
        conn = get_db_connection()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
            db_ok = True
        finally:
            conn.close()
    except Exception:
        db_ok = False

    return ok({
        "hostname": socket.gethostname(),
        "ip": settings.VM_LAB_IP,
        "database": db_ok,
    })


@app.post("/api/v1/auth/register")
def register(body: RegisterIn):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM users WHERE username = %s OR email = %s",
                (body.username, body.email),
            )
            if cur.fetchone():
                return fail("Username or email is already registered.", 400)

            pwd_hash = hash_password(body.password)
            cur.execute(
                "INSERT INTO users (username, email, password_hash, role) VALUES (%s, %s, %s, 'user')",
                (body.username, body.email, pwd_hash),
            )
            user_id = cur.lastrowid
        conn.commit()
        return ok({"id": user_id, "username": body.username, "role": "user"}, 201)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.post("/api/v1/auth/login")
def login(body: LoginIn, request: Request):
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, username, password_hash, role FROM users WHERE username = %s",
                (body.username.strip(),),
            )
            user = cur.fetchone()
    finally:
        conn.close()

    if not user or not verify_password(body.password, user["password_hash"]):
        return fail("Invalid username or password.", 401)

    token = create_access_token(user["id"], user["username"], user["role"])
    resp = ok({"id": user["id"], "username": user["username"], "role": user["role"]}, 200)
    set_auth_cookie(resp, request, token)
    return resp


@app.post("/api/v1/auth/logout")
def logout(request: Request):
    get_current_user(request)
    resp = ok({}, 200)
    clear_auth_cookie(resp, request)
    return resp


@app.get("/api/v1/auth/me")
def me(request: Request):
    current = get_current_user(request)
    return ok(current, 200)


@app.put("/api/v1/auth/password")
def change_password(body: PasswordChangeIn, request: Request):
    current = get_current_user(request)
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT password_hash FROM users WHERE id = %s", (current["id"],))
            row = cur.fetchone()
            if not row or not verify_password(body.current_password, row["password_hash"]):
                return fail("Current password is incorrect.", 400)

            new_hash = hash_password(body.new_password)
            cur.execute(
                "UPDATE users SET password_hash = %s WHERE id = %s",
                (new_hash, current["id"]),
            )
        conn.commit()
        return ok({}, 200)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.get("/api/v1/requests")
def list_requests(request: Request):
    current = get_current_user(request)
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            if current["role"] == "admin":
                cur.execute(
                    """
                    SELECT r.id, r.room_number, r.category, r.description,
                           r.contact_phone_enc, r.priority, r.status,
                           r.created_at, u.username AS owner
                    FROM requests r
                    JOIN users u ON r.owner_id = u.id
                    ORDER BY r.id DESC
                    """
                )
            else:
                cur.execute(
                    """
                    SELECT r.id, r.room_number, r.category, r.description,
                           r.contact_phone_enc, r.priority, r.status,
                           r.created_at, u.username AS owner
                    FROM requests r
                    JOIN users u ON r.owner_id = u.id
                    WHERE r.owner_id = %s
                    ORDER BY r.id DESC
                    """,
                    (current["id"],),
                )
            rows = cur.fetchall()

        result = []
        for r in rows:
            result.append({
                "id": r["id"],
                "room_number": r["room_number"],
                "category": r["category"],
                "description": r["description"],
                "contact_phone": decrypt_phone(r["contact_phone_enc"]),
                "priority": r["priority"],
                "status": r["status"],
                "created_at": format_timestamp(r["created_at"]),
                "owner": r["owner"],
            })
        return ok(result, 200)
    finally:
        conn.close()


@app.post("/api/v1/requests")
def create_request(body: RequestCreateIn, request: Request):
    current = get_current_user(request)
    phone_enc = encrypt_phone(body.contact_phone)

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO requests
                    (room_number, category, description, contact_phone_enc, priority, status, owner_id)
                VALUES (%s, %s, %s, %s, %s, 'pending', %s)
                """,
                (
                    body.room_number,
                    body.category,
                    body.description,
                    phone_enc,
                    body.priority,
                    current["id"],
                ),
            )
            req_id = cur.lastrowid
            cur.execute(
                "SELECT created_at FROM requests WHERE id = %s",
                (req_id,),
            )
            created_row = cur.fetchone()
        conn.commit()

        return ok({
            "id": req_id,
            "room_number": body.room_number,
            "category": body.category,
            "description": body.description,
            "contact_phone": body.contact_phone,
            "priority": body.priority,
            "status": "pending",
            "created_at": format_timestamp(created_row["created_at"]) if created_row else datetime.now(timezone.utc).isoformat(),
            "owner": current["username"],
        }, 201)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.patch("/api/v1/requests/{req_id}")
def update_request_status(req_id: int, body: StatusUpdateIn, request: Request):
    current = get_current_user(request)
    if current["role"] != "admin":
        return fail("Admins only.", 403)

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.id, r.room_number, r.category, r.description,
                       r.contact_phone_enc, r.priority, r.status,
                       r.created_at, u.username AS owner
                FROM requests r
                JOIN users u ON r.owner_id = u.id
                WHERE r.id = %s
                """,
                (req_id,),
            )
            row = cur.fetchone()
            if not row:
                return fail("Request not found.", 404)

            cur.execute(
                "UPDATE requests SET status = %s WHERE id = %s",
                (body.status, req_id),
            )
        conn.commit()

        return ok({
            "id": row["id"],
            "room_number": row["room_number"],
            "category": row["category"],
            "description": row["description"],
            "contact_phone": decrypt_phone(row["contact_phone_enc"]),
            "priority": row["priority"],
            "status": body.status,
            "created_at": format_timestamp(row["created_at"]),
            "owner": row["owner"],
        }, 200)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@app.delete("/api/v1/requests/{req_id}")
def delete_request(req_id: int, request: Request):
    current = get_current_user(request)
    if current["role"] != "admin":
        return fail("Admins only.", 403)

    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM requests WHERE id = %s", (req_id,))
            if cur.rowcount == 0:
                conn.rollback()
                return fail("Request not found.", 404)
        conn.commit()
        return ok({}, 200)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()