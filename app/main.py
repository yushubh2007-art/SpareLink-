
from pathlib import Path
import sqlite3
import hashlib
import secrets

from typing import Optional
from fastapi import FastAPI, HTTPException, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field


# ==============================
# APPLICATION CONFIGURATION
# ==============================

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "sparelink.db"

app = FastAPI(
    title="SpareLink API",
    version="0.2.0"
)

app.mount(
    "/static",
    StaticFiles(directory=BASE / "static"),
    name="static"
)


# ==============================
# DATABASE CONNECTION
# ==============================

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    return c


# ==============================
# DATABASE INITIALIZATION
# ==============================

def init_db():

    with conn() as c:

        c.executescript("""

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            organization TEXT NOT NULL,
            role TEXT NOT NULL,
            city TEXT NOT NULL,
            token TEXT
        );

        CREATE TABLE IF NOT EXISTS parts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            owner_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            part_number TEXT NOT NULL,
            category TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            condition TEXT NOT NULL,
            price REAL NOT NULL,
            city TEXT NOT NULL,
            description TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY(owner_id)
            REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            part_id INTEGER NOT NULL,
            requester_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            message TEXT DEFAULT '',
            status TEXT DEFAULT 'Pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY(part_id)
            REFERENCES parts(id),

            FOREIGN KEY(requester_id)
            REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS emergency_requests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            requester_id INTEGER NOT NULL,
            part_name TEXT NOT NULL,
            part_number TEXT DEFAULT '',
            quantity INTEGER NOT NULL,
            city TEXT NOT NULL,
            breakdown_description TEXT DEFAULT '',
            status TEXT DEFAULT 'Open',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY(requester_id)
            REFERENCES users(id)
        );

        """)

        count = c.execute(
            "SELECT COUNT(*) n FROM users"
        ).fetchone()["n"]

        if count == 0:

            demo = [
                (
                    "Amit Sharma",
                    "amit@demo.com",
                    "Factory Demo",
                    "Factory",
                    "Bhopal"
                ),
                (
                    "Neha Enterprises",
                    "neha@demo.com",
                    "Neha Industrial Supplies",
                    "Dealer",
                    "Mandideep"
                ),
                (
                    "Ravi Repairs",
                    "ravi@demo.com",
                    "Ravi Machine Repair",
                    "Repair Shop",
                    "Bhopal"
                )
            ]

            for name, email, org, role, city in demo:

                c.execute("""
                    INSERT INTO users
                    (name, email, password_hash,
                     organization, role, city)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    name,
                    email,
                    hashlib.sha256(
                        "demo123".encode()
                    ).hexdigest(),
                    org,
                    role,
                    city
                ))

            samples = [
                (
                    2, "Deep Groove Ball Bearing",
                    "6205-2RS", "Bearings",
                    12, "New", 450,
                    "Mandideep",
                    "Sealed bearing, 25 mm bore."
                ),
                (
                    2, "Proximity Sensor",
                    "LJ12A3-4-Z/BX", "Sensors",
                    5, "New", 320,
                    "Mandideep",
                    "Inductive proximity sensor, 3-wire."
                ),
                (
                    3, "V-Belt",
                    "B-42", "Belts",
                    8, "Good", 180,
                    "Bhopal",
                    "Industrial V-belt, inspected."
                ),
                (
                    1, "Solenoid Valve",
                    "4V210-08", "Valves",
                    2, "Good", 950,
                    "Bhopal",
                    "Pneumatic 5/2 valve."
                )
            ]

            c.executemany("""
                INSERT INTO parts
                (owner_id, name, part_number, category,
                 quantity, condition, price, city, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, samples)


init_db()


# ==============================
# DATA MODELS
# ==============================

class Register(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: str
    password: str = Field(min_length=6)
    organization: str = Field(min_length=2, max_length=100)
    role: str
    city: str = Field(min_length=2, max_length=80)


class Login(BaseModel):
    email: str
    password: str


class PartIn(BaseModel):
    name: str
    part_number: str
    category: str
    quantity: int = Field(ge=1)
    condition: str
    price: float = Field(ge=0)
    city: str
    description: str = ""


class RequestIn(BaseModel):
    part_id: int
    quantity: int = Field(ge=1)
    message: str = ""


class StatusIn(BaseModel):
    status: str


class EmergencyRequestIn(BaseModel):
    part_name: str = Field(min_length=2)
    part_number: str = ""
    quantity: int = Field(ge=1)
    city: str = Field(min_length=2)
    breakdown_description: str = ""


# ==============================
# AUTHENTICATION
# ==============================

def current_user(authorization: Optional[str]):

    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            401,
            "Please log in first"
        )

    token = authorization[7:]

    with conn() as c:

        u = c.execute("""
            SELECT id, name, email,
                   organization, role, city
            FROM users
            WHERE token=?
        """, (token,)).fetchone()

    if not u:
        raise HTTPException(
            401,
            "Session expired. Please log in again."
        )

    return dict(u)


# ==============================
# HOME
# ==============================

@app.get("/")
def home():

    return FileResponse(
        BASE / "static" / "index.html"
    )


# ==============================
# REGISTER
# ==============================

@app.post("/api/register")
def register(data: Register):

    if data.role not in [
        "Factory",
        "Dealer",
        "Repair Shop"
    ]:
        raise HTTPException(
            400,
            "Choose a valid account type"
        )

    token = secrets.token_urlsafe(32)

    try:

        with conn() as c:

            cur = c.execute("""
                INSERT INTO users
                (name, email, password_hash,
                 organization, role, city, token)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                data.name,
                data.email.lower(),
                hashlib.sha256(
                    data.password.encode()
                ).hexdigest(),
                data.organization,
                data.role,
                data.city,
                token
            ))

            uid = cur.lastrowid

    except sqlite3.IntegrityError:

        raise HTTPException(
            409,
            "An account with this email already exists"
        )

    return {
        "token": token,
        "user": {
            "id": uid,
            "name": data.name,
            "email": data.email,
            "organization": data.organization,
            "role": data.role,
            "city": data.city
        }
    }


# ==============================
# LOGIN
# ==============================

@app.post("/api/login")
def login(data: Login):

    with conn() as c:

        u = c.execute("""
            SELECT *
            FROM users
            WHERE email=? AND password_hash=?
        """, (
            data.email.lower(),
            hashlib.sha256(
                data.password.encode()
            ).hexdigest()
        )).fetchone()

        if not u:
            raise HTTPException(
                401,
                "Incorrect email or password"
            )

        token = secrets.token_urlsafe(32)

        c.execute("""
            UPDATE users
            SET token=?
            WHERE id=?
        """, (token, u["id"]))

    return {
        "token": token,
        "user": {
            k: u[k]
            for k in [
                "id", "name", "email",
                "organization", "role", "city"
            ]
        }
    }


# ==============================
# CURRENT USER
# ==============================

@app.get("/api/me")
def me(authorization: Optional[str] = Header(None)):

    return current_user(authorization)


# ==============================
# LIST PARTS
# ==============================

@app.get("/api/parts")
def list_parts(
    q: str = "",
    category: str = "",
    city: str = "",
    authorization: Optional[str] = Header(None)
):

    current_user(authorization)

    sql = """
        SELECT p.*,
               u.organization,
               u.role AS supplier_type,
               u.name AS contact_name
        FROM parts p
        JOIN users u ON u.id=p.owner_id
        WHERE p.quantity>0
    """

    args = []

    if q:

        sql += """
            AND (
                p.name LIKE ?
                OR p.part_number LIKE ?
                OR p.category LIKE ?
            )
        """

        args += [f"%{q}%"] * 3

    if category:

        sql += " AND p.category=?"
        args.append(category)

    if city:

        sql += " AND p.city LIKE ?"
        args.append(f"%{city}%")

    sql += " ORDER BY p.created_at DESC"

    with conn() as c:

        return [
            dict(r)
            for r in c.execute(sql, args).fetchall()
        ]


# ==============================
# ADD PART
# ==============================

@app.post("/api/parts")
def add_part(
    data: PartIn,
    authorization: Optional[str] = Header(None)
):

    u = current_user(authorization)

    with conn() as c:

        cur = c.execute("""
            INSERT INTO parts
            (owner_id, name, part_number, category,
             quantity, condition, price, city, description)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            u["id"],
            data.name,
            data.part_number,
            data.category,
            data.quantity,
            data.condition,
            data.price,
            data.city,
            data.description
        ))

        row = c.execute("""
            SELECT * FROM parts WHERE id=?
        """, (cur.lastrowid,)).fetchone()

    return dict(row)


# ==============================
# NORMAL REQUESTS
# ==============================

@app.get("/api/requests")
def list_requests(
    authorization: Optional[str] = Header(None)
):

    u = current_user(authorization)

    with conn() as c:

        rows = c.execute("""
            SELECT r.*,
                   p.name AS part_name,
                   p.part_number,
                   p.owner_id,
                   u.organization AS requester_org,
                   s.organization AS supplier_org
            FROM requests r
            JOIN parts p ON p.id=r.part_id
            JOIN users u ON u.id=r.requester_id
            JOIN users s ON s.id=p.owner_id
            WHERE r.requester_id=? OR p.owner_id=?
            ORDER BY r.created_at DESC
        """, (u["id"], u["id"])).fetchall()

    return [dict(r) for r in rows]


@app.post("/api/requests")
def create_request(
    data: RequestIn,
    authorization: Optional[str] = Header(None)
):

    u = current_user(authorization)

    with conn() as c:

        p = c.execute("""
            SELECT * FROM parts WHERE id=?
        """, (data.part_id,)).fetchone()

        if not p:
            raise HTTPException(404, "Part not found")

        if p["owner_id"] == u["id"]:
            raise HTTPException(
                400,
                "You cannot request your own listing"
            )

        if data.quantity > p["quantity"]:
            raise HTTPException(
                400,
                "Requested quantity exceeds available stock"
            )

        cur = c.execute("""
            INSERT INTO requests
            (part_id, requester_id, quantity, message)
            VALUES (?, ?, ?, ?)
        """, (
            data.part_id,
            u["id"],
            data.quantity,
            data.message
        ))

        return {
            "id": cur.lastrowid,
            "status": "Pending",
            "message": "Request sent to supplier"
        }


@app.patch("/api/requests/{request_id}")
def update_request(
    request_id: int,
    data: StatusIn,
    authorization: Optional[str] = Header(None)
):

    u = current_user(authorization)

    if data.status not in [
        "Approved",
        "Rejected",
        "Completed"
    ]:
        raise HTTPException(
            400,
            "Invalid status"
        )

    with conn() as c:

        r = c.execute("""
            SELECT r.id, p.owner_id
            FROM requests r
            JOIN parts p ON p.id=r.part_id
            WHERE r.id=?
        """, (request_id,)).fetchone()

        if not r:
            raise HTTPException(
                404,
                "Request not found"
            )

        if r["owner_id"] != u["id"]:
            raise HTTPException(
                403,
                "Only the supplier can update this request"
            )

        c.execute("""
            UPDATE requests
            SET status=?
            WHERE id=?
        """, (data.status, request_id))

    return {
        "id": request_id,
        "status": data.status
    }


# ==============================
# EMERGENCY SPARE PART FINDER
# ==============================

@app.post("/api/emergency-requests")
def create_emergency_request(
    data: EmergencyRequestIn,
    authorization: Optional[str] = Header(None)
):

    u = current_user(authorization)

    with conn() as c:

        cur = c.execute("""
            INSERT INTO emergency_requests
            (
                requester_id,
                part_name,
                part_number,
                quantity,
                city,
                breakdown_description
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            u["id"],
            data.part_name,
            data.part_number,
            data.quantity,
            data.city,
            data.breakdown_description
        ))

    return {
        "id": cur.lastrowid,
        "status": "Open",
        "message": "Emergency request created successfully"
    }


# ==============================
# EMERGENCY REQUEST LIST
# ==============================

@app.get("/api/emergency-requests")
def list_emergency_requests(
    authorization: Optional[str] = Header(None)
):

    u = current_user(authorization)

    with conn() as c:

        rows = c.execute("""
            SELECT *
            FROM emergency_requests
            WHERE requester_id=?
            ORDER BY created_at DESC
        """, (u["id"],)).fetchall()

    return [dict(r) for r in rows]


# ==============================
# FIND MATCHING SUPPLIERS
# ==============================

@app.get("/api/emergency-requests/{emergency_id}/matches")
def emergency_matches(
    emergency_id: int,
    authorization: Optional[str] = Header(None)
):

    u = current_user(authorization)

    with conn() as c:

        emergency = c.execute("""
            SELECT *
            FROM emergency_requests
            WHERE id=?
        """, (emergency_id,)).fetchone()

        if not emergency:
            raise HTTPException(
                404,
                "Emergency request not found"
            )

        if emergency["requester_id"] != u["id"]:
            raise HTTPException(
                403,
                "You can only view your own emergency matches"
            )

        parts = c.execute("""
            SELECT
                p.*,
                s.organization,
                s.name AS contact_name,
                s.role AS supplier_type
            FROM parts p
            JOIN users s ON s.id=p.owner_id
            WHERE p.quantity >= ?
              AND p.owner_id != ?
              AND (
                    LOWER(p.part_number)=LOWER(?)
                    OR LOWER(p.name) LIKE ?
                    OR LOWER(p.category) LIKE ?
                  )
        """, (
            emergency["quantity"],
            u["id"],
            emergency["part_number"],
            f"%{emergency['part_name']}%",
            f"%{emergency['part_name']}%"
        )).fetchall()

    results = []

    for p in parts:

        exact_number = (
            bool(emergency["part_number"])
            and p["part_number"].lower()
            == emergency["part_number"].lower()
        )

        same_city = (
            p["city"].strip().lower()
            == emergency["city"].strip().lower()
        )

        results.append({
            **dict(p),
            "exact_part_number_match": exact_number,
            "same_city": same_city
        })

    results.sort(
        key=lambda x: (
            not x["exact_part_number_match"],
            not x["same_city"]
        )
    )

    return {
        "emergency_id": emergency_id,
        "total_matches": len(results),
        "matches": results
    }


# ==============================
# SEND EMERGENCY REQUEST TO SUPPLIER
# ==============================

@app.post(
    "/api/emergency-requests/{emergency_id}/send-request/{part_id}"
)
def send_emergency_request(
    emergency_id: int,
    part_id: int,
    authorization: Optional[str] = Header(None)
):

    u = current_user(authorization)

    with conn() as c:

        emergency = c.execute("""
            SELECT *
            FROM emergency_requests
            WHERE id=?
        """, (emergency_id,)).fetchone()

        if not emergency:
            raise HTTPException(
                404,
                "Emergency request not found"
            )

        if emergency["requester_id"] != u["id"]:
            raise HTTPException(
                403,
                "You can only send your own emergency request"
            )

        if emergency["status"] != "Open":
            raise HTTPException(
                400,
                "This emergency request is no longer open"
            )

        part = c.execute("""
            SELECT *
            FROM parts
            WHERE id=?
        """, (part_id,)).fetchone()

        if not part:
            raise HTTPException(
                404,
                "Supplier part not found"
            )

        if part["owner_id"] == u["id"]:
            raise HTTPException(
                400,
                "You cannot request your own listing"
            )

        if part["quantity"] < emergency["quantity"]:
            raise HTTPException(
                400,
                "Supplier does not have enough quantity"
            )

        number_match = (
            bool(emergency["part_number"])
            and part["part_number"].lower()
            == emergency["part_number"].lower()
        )

        name_match = (
            emergency["part_name"].lower()
            in part["name"].lower()
        )

        if not number_match and not name_match:
            raise HTTPException(
                400,
                "Selected part does not match the emergency request"
            )

        message = (
            f"EMERGENCY REQUEST #{emergency_id}: "
            f"Machine breakdown. "
            f"Required part: {emergency['part_name']}. "
            f"Required quantity: {emergency['quantity']}. "
            f"Location: {emergency['city']}. "
            f"Details: {emergency['breakdown_description']}"
        )

        cur = c.execute("""
            INSERT INTO requests
            (part_id, requester_id, quantity, message)
            VALUES (?, ?, ?, ?)
        """, (
            part_id,
            u["id"],
            emergency["quantity"],
            message
        ))

        c.execute("""
            UPDATE emergency_requests
            SET status='Supplier Contacted'
            WHERE id=?
        """, (emergency_id,))

    return {
        "request_id": cur.lastrowid,
        "emergency_id": emergency_id,
        "status": "Pending",
        "message": "Emergency request sent to supplier"
    }


# ==============================
# DASHBOARD STATISTICS
# ==============================

@app.get("/api/stats")
def stats(
    authorization: Optional[str] = Header(None)
):

    u = current_user(authorization)

    with conn() as c:

        listed = c.execute("""
            SELECT COUNT(*) n
            FROM parts
            WHERE owner_id=?
        """, (u["id"],)).fetchone()["n"]

        available = c.execute("""
            SELECT COALESCE(SUM(quantity),0) n
            FROM parts
            WHERE owner_id=?
        """, (u["id"],)).fetchone()["n"]

        incoming = c.execute("""
            SELECT COUNT(*) n
            FROM requests r
            JOIN parts p ON p.id=r.part_id
            WHERE p.owner_id=?
        """, (u["id"],)).fetchone()["n"]

        outgoing = c.execute("""
            SELECT COUNT(*) n
            FROM requests
            WHERE requester_id=?
        """, (u["id"],)).fetchone()["n"]

        emergencies = c.execute("""
            SELECT COUNT(*) n
            FROM emergency_requests
            WHERE requester_id=?
        """, (u["id"],)).fetchone()["n"]

    return {
        "listed_parts": listed,
        "available_units": available,
        "incoming_requests": incoming,
        "my_requests": outgoing,
        "emergency_requests": emergencies
    }
