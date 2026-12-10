import os
import time
import json
import hmac
import base64
import hashlib
from datetime import datetime, date
from typing import Optional

import bcrypt
import psycopg2
from psycopg2.extras import RealDictCursor
from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response, HTTPException, Depends
from pydantic import BaseModel, Field

load_dotenv()

app = FastAPI(title="Klinik Sehat Sentosa Internal API", docs_url=None, redoc_url=None)

SECRET_KEY = os.getenv("SESSION_SECRET", "klinik-kel01-secret-key-ubah-di-env").encode()
MOCK_DB = os.getenv("MOCK_DB", "true").lower() == "true"

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "dbname": os.getenv("DB_NAME", "app_klinik"),
    "user": os.getenv("DB_USER", "app_klinik"),
    "password": os.getenv("DB_PASSWORD", ""),
}

# ==================== DATA DUMMY UNTUK MOCK_DB=true ====================
MOCK_STORE = {
    "users": [
        {
            "id": 1,
            "username": "staf1",
            "password_hash": bcrypt.hashpw(b"klinik123", bcrypt.gensalt()).decode(),
            "full_name": "Rina Puspita (Pendaftaran)",
            "role": "pendaftaran",
        },
        {
            "id": 2,
            "username": "dokter1",
            "password_hash": bcrypt.hashpw(b"klinik123", bcrypt.gensalt()).decode(),
            "full_name": "dr. Anjani Putri (Medis)",
            "role": "medis",
        },
    ],
    "patients": [
        {
            "id": 1,
            "medical_record_no": "RM-2026-0001",
            "nik": "3404011205980001",
            "full_name": "Ahmad Fauzan",
            "birth_date": "1998-05-12",
            "gender": "Laki-laki",
            "phone": "081234567801",
            "address": "Condongcatur, Depok, Sleman",
        },
        {
            "id": 2,
            "medical_record_no": "RM-2026-0002",
            "nik": "3404026408010002",
            "full_name": "Siti Nurhaliza",
            "birth_date": "2001-08-24",
            "gender": "Perempuan",
            "phone": "081234567802",
            "address": "Maguwoharjo, Depok, Sleman",
        },
    ],
    "visits": [
        {
            "id": 1,
            "patient_id": 1,
            "doctor_name": "dr. Anjani Putri",
            "poly": "Poli Umum",
            "complaint": "Demam ringan dan sakit kepala sejak kemarin malam",
            "diagnosis": None,
            "status": "Menunggu",
            "visit_date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "created_by": 1,
        }
    ],
}


# ==================== DATABASE HELPER ====================
def get_db_conn():
    return psycopg2.connect(**DB_CONFIG, cursor_factory=RealDictCursor, connect_timeout=3)


# ==================== SIGNED HTTPONLY COOKIE SESSION ====================
def sign_session(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode()
    b64 = base64.urlsafe_b64encode(raw).decode()
    sig = hmac.new(SECRET_KEY, b64.encode(), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_session(token: Optional[str]) -> Optional[dict]:
    if not token or "." not in token:
        return None
    b64, sig = token.rsplit(".", 1)
    expected = hmac.new(SECRET_KEY, b64.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    try:
        return json.loads(base64.urlsafe_b64decode(b64.encode()).decode())
    except Exception:
        return None


def get_current_user(request: Request) -> dict:
    token = request.cookies.get("klinik_session")
    user = verify_session(token)
    if not user:
        raise HTTPException(status_code=401, detail="Sesi berakhir, silakan login ulang")
    return user


def require_role(role: str):
    def checker(user: dict = Depends(get_current_user)):
        if user.get("role") != role:
            raise HTTPException(status_code=403, detail=f"Akses ditolak: khusus role {role}")
        return user
    return checker


# ==================== SCHEMAS ====================
class LoginIn(BaseModel):
    username: str
    password: str


class RegisterIn(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    password: str = Field(..., min_length=6, max_length=100)
    full_name: str = Field(..., min_length=2, max_length=100)
    role: str


class PatientIn(BaseModel):
    medical_record_no: str = Field(..., min_length=3, max_length=20)
    nik: str = Field(..., min_length=16, max_length=16)
    full_name: str = Field(..., min_length=2, max_length=100)
    birth_date: str
    gender: str
    phone: Optional[str] = ""
    address: Optional[str] = ""


class VisitIn(BaseModel):
    patient_id: int
    doctor_name: str = Field(..., min_length=2, max_length=100)
    poly: str = Field(..., min_length=2, max_length=50)
    complaint: str = Field(..., min_length=2)


class DiagnosisIn(BaseModel):
    diagnosis: str = Field(..., min_length=2)


# ==================== ENDPOINTS: AUTH ====================
@app.post("/api/register")
def register(body: RegisterIn):
    username = body.username.strip()
    full_name = body.full_name.strip()
    role = body.role.strip()

    if not username or not full_name:
        raise HTTPException(status_code=400, detail="Username dan nama lengkap wajib diisi")
    if role not in ("pendaftaran", "medis"):
        raise HTTPException(status_code=400, detail="Role harus 'pendaftaran' atau 'medis'")

    password_hash = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()

    if MOCK_DB:
        if any(u["username"] == username for u in MOCK_STORE["users"]):
            raise HTTPException(status_code=400, detail="Username sudah terdaftar")
        new_id = max([u["id"] for u in MOCK_STORE["users"]], default=0) + 1
        new_user = {
            "id": new_id,
            "username": username,
            "password_hash": password_hash,
            "full_name": full_name,
            "role": role,
        }
        MOCK_STORE["users"].append(new_user)
        return {
            "user": {
                "id": new_user["id"],
                "username": new_user["username"],
                "full_name": new_user["full_name"],
                "role": new_user["role"],
            }
        }

    try:
        with get_db_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO users (username, password_hash, full_name, role)
                VALUES (%s, %s, %s, %s)
                RETURNING id, username, full_name, role
                """,
                (username, password_hash, full_name, role),
            )
            created = cur.fetchone()
            conn.commit()
            return {"user": dict(created)}
    except psycopg2.errors.UniqueViolation:
        raise HTTPException(status_code=400, detail="Username sudah terdaftar")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gagal mendaftarkan akun: {e}")


@app.post("/api/login")
def login(body: LoginIn, response: Response):
    username = body.username.strip()
    user_row = None
    if MOCK_DB:
        user_row = next((u for u in MOCK_STORE["users"] if u["username"] == username), None)
    else:
        try:
            with get_db_conn() as conn, conn.cursor() as cur:
                cur.execute(
                    "SELECT id, username, password_hash, full_name, role FROM users WHERE username = %s",
                    (username,),
                )
                user_row = cur.fetchone()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Koneksi PostgreSQL gagal: {e}")

    if not user_row:
        raise HTTPException(status_code=401, detail="Username atau password salah")

    stored_hash = user_row["password_hash"]
    valid = False
    if stored_hash.startswith("$2"):
        valid = bcrypt.checkpw(body.password.encode(), stored_hash.encode())
    else:
        valid = hmac.compare_digest(body.password, stored_hash)

    if not valid:
        raise HTTPException(status_code=401, detail="Username atau password salah")

    session_user = {
        "id": user_row["id"],
        "username": user_row["username"],
        "full_name": user_row["full_name"],
        "role": user_row["role"],
    }
    response.set_cookie(
        key="klinik_session",
        value=sign_session(session_user),
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 8,
    )
    return {"user": session_user}


@app.get("/api/me")
def me(user: dict = Depends(get_current_user)):
    return user


@app.post("/api/logout")
def logout(response: Response):
    response.delete_cookie("klinik_session")
    return {"ok": True}


# ==================== ENDPOINTS: STATS ====================
@app.get("/api/stats")
def stats(user: dict = Depends(get_current_user)):
    if MOCK_DB:
        waiting = sum(1 for v in MOCK_STORE["visits"] if v["status"] == "Menunggu")
        return {
            "db_connected": True,
            "db_mode": "MOCK",
            "db_host": "in-memory (MOCK_DB=true)",
            "latency_ms": 0.2,
            "total_patients": len(MOCK_STORE["patients"]),
            "visits_today": len(MOCK_STORE["visits"]),
            "visits_waiting": waiting,
        }

    t0 = time.perf_counter()
    try:
        with get_db_conn() as conn, conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) AS c FROM patients")
            total_patients = cur.fetchone()["c"]

            cur.execute("SELECT COUNT(*) AS c FROM visits WHERE visit_date::date = CURRENT_DATE")
            visits_today = cur.fetchone()["c"]

            cur.execute("SELECT COUNT(*) AS c FROM visits WHERE status = 'Menunggu'")
            visits_waiting = cur.fetchone()["c"]

        latency = round((time.perf_counter() - t0) * 1000, 1)
        return {
            "db_connected": True,
            "db_mode": "POSTGRES",
            "db_host": f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['dbname']}",
            "latency_ms": latency,
            "total_patients": total_patients,
            "visits_today": visits_today,
            "visits_waiting": visits_waiting,
        }
    except Exception as e:
        return {
            "db_connected": False,
            "db_mode": "POSTGRES",
            "db_host": f"{DB_CONFIG['host']}:{DB_CONFIG['port']}",
            "latency_ms": 0,
            "total_patients": 0,
            "visits_today": 0,
            "visits_waiting": 0,
            "error": str(e),
        }


# ==================== ENDPOINTS: PATIENTS ====================
@app.get("/api/patients")
def list_patients(q: str = "", user: dict = Depends(get_current_user)):
    if MOCK_DB:
        ql = q.lower()
        rows = [
            p for p in MOCK_STORE["patients"]
            if ql in p["full_name"].lower() or ql in p["medical_record_no"].lower()
        ]
        return {"patients": rows}

    with get_db_conn() as conn, conn.cursor() as cur:
        if q:
            like = f"%{q}%"
            cur.execute(
                """
                SELECT id, medical_record_no, nik, full_name,
                       TO_CHAR(birth_date, 'YYYY-MM-DD') AS birth_date,
                       gender, phone, address
                FROM patients
                WHERE full_name ILIKE %s OR medical_record_no ILIKE %s
                ORDER BY id DESC
                """,
                (like, like),
            )
        else:
            cur.execute(
                """
                SELECT id, medical_record_no, nik, full_name,
                       TO_CHAR(birth_date, 'YYYY-MM-DD') AS birth_date,
                       gender, phone, address
                FROM patients
                ORDER BY id DESC
                """
            )
        return {"patients": cur.fetchall()}


@app.post("/api/patients")
def create_patient(body: PatientIn, user: dict = Depends(require_role("pendaftaran"))):
    if MOCK_DB:
        if any(p["medical_record_no"] == body.medical_record_no or p["nik"] == body.nik for p in MOCK_STORE["patients"]):
            raise HTTPException(status_code=400, detail="No. RM atau NIK sudah terdaftar")
        new_id = max([p["id"] for p in MOCK_STORE["patients"]], default=0) + 1
        row = {"id": new_id, **body.model_dump()}
        MOCK_STORE["patients"].insert(0, row)
        return {"patient": row}

    try:
        with get_db_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO patients (medical_record_no, nik, full_name, birth_date, gender, phone, address)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    body.medical_record_no,
                    body.nik,
                    body.full_name,
                    body.birth_date,
                    body.gender,
                    body.phone,
                    body.address,
                ),
            )
            new_id = cur.fetchone()["id"]
            conn.commit()
            return {"id": new_id}
    except psycopg2.errors.UniqueViolation:
        raise HTTPException(status_code=400, detail="No. Rekam Medis atau NIK sudah terdaftar di database")


@app.put("/api/patients/{patient_id}")
def update_patient(patient_id: int, body: PatientIn, user: dict = Depends(require_role("pendaftaran"))):
    if MOCK_DB:
        for p in MOCK_STORE["patients"]:
            if p["id"] == patient_id:
                p.update(body.model_dump())
                return {"patient": p}
        raise HTTPException(status_code=404, detail="Pasien tidak ditemukan")

    try:
        with get_db_conn() as conn, conn.cursor() as cur:
            cur.execute(
                """
                UPDATE patients
                SET medical_record_no = %s, nik = %s, full_name = %s,
                    birth_date = %s, gender = %s, phone = %s, address = %s
                WHERE id = %s
                """,
                (
                    body.medical_record_no,
                    body.nik,
                    body.full_name,
                    body.birth_date,
                    body.gender,
                    body.phone,
                    body.address,
                    patient_id,
                ),
            )
            conn.commit()
            return {"ok": True}
    except psycopg2.errors.UniqueViolation:
        raise HTTPException(status_code=400, detail="No. Rekam Medis atau NIK bentrok dengan pasien lain")


# ==================== ENDPOINTS: VISITS ====================
@app.get("/api/visits")
def list_visits(user: dict = Depends(get_current_user)):
    if MOCK_DB:
        pmap = {p["id"]: p for p in MOCK_STORE["patients"]}
        enriched = []
        for v in MOCK_STORE["visits"]:
            p = pmap.get(v["patient_id"], {})
            enriched.append({
                **v,
                "patient_name": p.get("full_name", "Unknown"),
                "medical_record_no": p.get("medical_record_no", "-"),
                "visit_time": v["visit_date"],
            })
        return {"visits": enriched}

    with get_db_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT v.id, v.patient_id, p.full_name AS patient_name, p.medical_record_no,
                   v.doctor_name, v.poly, v.complaint, v.diagnosis, v.status,
                   TO_CHAR(v.visit_date AT TIME ZONE 'Asia/Jakarta', 'DD/MM HH24:MI') AS visit_time
            FROM visits v
            JOIN patients p ON p.id = v.patient_id
            ORDER BY (v.status = 'Selesai') ASC, v.visit_date DESC
            """
        )
        return {"visits": cur.fetchall()}


@app.post("/api/visits")
def create_visit(body: VisitIn, user: dict = Depends(require_role("pendaftaran"))):
    if MOCK_DB:
        new_id = max([v["id"] for v in MOCK_STORE["visits"]], default=0) + 1
        row = {
            "id": new_id,
            **body.model_dump(),
            "diagnosis": None,
            "status": "Menunggu",
            "visit_date": datetime.now().strftime("%d/%m %H:%M"),
            "created_by": user["id"],
        }
        MOCK_STORE["visits"].insert(0, row)
        return {"visit": row}

    with get_db_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO visits (patient_id, doctor_name, poly, complaint, created_by)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id
            """,
            (body.patient_id, body.doctor_name, body.poly, body.complaint, user["id"]),
        )
        new_id = cur.fetchone()["id"]
        conn.commit()
        return {"id": new_id}


@app.patch("/api/visits/{visit_id}/diagnosis")
def update_diagnosis(visit_id: int, body: DiagnosisIn, user: dict = Depends(require_role("medis"))):
    if MOCK_DB:
        for v in MOCK_STORE["visits"]:
            if v["id"] == visitId if False else v["id"] == visit_id:
                v["diagnosis"] = body.diagnosis
                v["status"] = "Selesai"
                return {"visit": v}
        raise HTTPException(status_code=404, detail="Kunjungan tidak ditemukan")

    with get_db_conn() as conn, conn.cursor() as cur:
        cur.execute(
            """
            UPDATE visits
            SET diagnosis = %s, status = 'Selesai'
            WHERE id = %s
            """,
            (body.diagnosis, visit_id),
        )
        conn.commit()
        return {"ok": True}