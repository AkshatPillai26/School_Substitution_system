import os
import secrets
import threading
from datetime import date, datetime
from functools import wraps
from zoneinfo import ZoneInfo

from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash
import mysql.connector
from mysql.connector import pooling, Error
from dotenv import load_dotenv
import pdfplumber

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__, static_folder=BASE_DIR, static_url_path="")
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY") or secrets.token_hex(32),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "0") == "1",
    MAX_CONTENT_LENGTH=1024 * 1024,
)

APP_TIMEZONE = os.getenv("APP_TIMEZONE", "Asia/Kolkata")
try:
    LOCAL_TZ = ZoneInfo(APP_TIMEZONE)
except Exception:
    LOCAL_TZ = ZoneInfo("Asia/Kolkata")

DB_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "3306")),
    "user": os.getenv("MYSQL_USER", "staff_app"),
    "password": os.getenv("MYSQL_PASSWORD", ""),
    "database": os.getenv("MYSQL_DATABASE", "staff_register"),
    "charset": "utf8mb4",
    "ssl_ca": os.path.join(BASE_DIR, "isrgrootx1.pem"),
    "ssl_verify_cert": True,
    "ssl_verify_identity": True,
}

_pool = None
_pool_lock = threading.Lock()
_schema_lock = threading.Lock()
_schema_ready = False


def db_connection():
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = pooling.MySQLConnectionPool(
                    pool_name="staff_register_pool",
                    pool_size=max(1, min(int(os.getenv("MYSQL_POOL_SIZE", "3")), 8)),
                    pool_reset_session=True,
                    **DB_CONFIG,
                )
    return _pool.get_connection()


def today_local():
    return datetime.now(LOCAL_TZ).date()


def api_error(message, status=400):
    return jsonify({"error": message}), status


def ensure_schema():
    """Create required tables automatically after the MySQL database exists."""
    global _schema_ready
    if _schema_ready:
        return
    with _schema_lock:
        if _schema_ready:
            return
        conn = cur = None
        try:
            conn = db_connection()
            cur = conn.cursor()
            statements = [
                """CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(100) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    role ENUM('admin','staff') NOT NULL DEFAULT 'staff',
                    active TINYINT(1) NOT NULL DEFAULT 1,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB""",
                """CREATE TABLE IF NOT EXISTS teachers (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    dept VARCHAR(100) NOT NULL,
                    active TINYINT(1) NOT NULL DEFAULT 1,
                    period_1 VARCHAR(150) NULL,
                    period_2 VARCHAR(150) NULL,
                    period_3 VARCHAR(150) NULL,
                    period_4 VARCHAR(150) NULL,
                    period_5 VARCHAR(150) NULL,
                    period_6 VARCHAR(150) NULL,
                    period_7 VARCHAR(150) NULL,
                    period_8 VARCHAR(150) NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    INDEX idx_teachers_active (active),
                    INDEX idx_teachers_dept (dept)
                ) ENGINE=InnoDB""",
                """CREATE TABLE IF NOT EXISTS teacher_timetable (
                    teacher_id INT NOT NULL,
                    day_of_week TINYINT NOT NULL,
                    period TINYINT NOT NULL,
                    class_info VARCHAR(300) NOT NULL,
                    PRIMARY KEY (teacher_id, day_of_week, period),
                    INDEX idx_timetable_day_period (day_of_week, period),
                    CONSTRAINT fk_timetable_teacher
                    FOREIGN KEY (teacher_id) REFERENCES teachers(id),
                    CONSTRAINT chk_timetable_day
                    CHECK (day_of_week BETWEEN 1 AND 6),
                    CONSTRAINT chk_timetable_period
                    CHECK (period BETWEEN 1 AND 8)
                ) ENGINE=InnoDB""",
                """CREATE TABLE IF NOT EXISTS leave_requests (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    teacher_id INT NOT NULL,
                    leave_date DATE NOT NULL,
                    reporter VARCHAR(100) NOT NULL,
                    reason VARCHAR(500) NULL,
                    status ENUM('pending','verified','rejected') NOT NULL DEFAULT 'pending',
                    filed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    verifier VARCHAR(100) NULL,
                    verified_at TIMESTAMP NULL,
                    CONSTRAINT fk_leave_teacher FOREIGN KEY (teacher_id) REFERENCES teachers(id),
                    INDEX idx_leave_day (leave_date, status),
                    INDEX idx_leave_teacher_day (teacher_id, leave_date)
                ) ENGINE=InnoDB""",
                """CREATE TABLE IF NOT EXISTS substitutions (
                    id BIGINT AUTO_INCREMENT PRIMARY KEY,
                    work_date DATE NOT NULL,
                    teacher_id INT NOT NULL,
                    period TINYINT NOT NULL,
                    substitute_id INT NOT NULL,
                    assigned_by VARCHAR(100) NOT NULL,
                    assigned_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    CONSTRAINT fk_sub_teacher FOREIGN KEY (teacher_id) REFERENCES teachers(id),
                    CONSTRAINT fk_substitute_teacher FOREIGN KEY (substitute_id) REFERENCES teachers(id),
                    CONSTRAINT chk_period CHECK (period BETWEEN 1 AND 8),
                    UNIQUE KEY uq_class_cover (work_date, teacher_id, period),
                    UNIQUE KEY uq_sub_cover (work_date, substitute_id, period),
                    INDEX idx_sub_day (work_date)
                ) ENGINE=InnoDB""",
            ]
            for statement in statements:
                cur.execute(statement)

            # Add the optional link from a login account to its teacher record.
            # Existing accounts (including administrators) remain unlinked (NULL).
            cur.execute(
                "SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' "
                "AND COLUMN_NAME = 'teacher_id'"
            )
            if cur.fetchone()[0] == 0:
                cur.execute("ALTER TABLE users ADD COLUMN teacher_id INT NULL AFTER active")

            # A teacher can be linked to at most one login account. MySQL permits
            # multiple NULL values in a UNIQUE index, so existing admin accounts
            # and any unlinked accounts are unaffected.
            cur.execute(
                "SELECT COUNT(*) FROM INFORMATION_SCHEMA.STATISTICS "
                "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'users' "
                "AND INDEX_NAME = 'uq_users_teacher_id'"
            )
            if cur.fetchone()[0] == 0:
                cur.execute("CREATE UNIQUE INDEX uq_users_teacher_id ON users (teacher_id)")

            # Upgrade existing installations from 5 periods to 8 periods.
            for p in (6, 7, 8):
                cur.execute(
                    "SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'teachers' AND COLUMN_NAME = %s",
                    (f"period_{p}",),
                )
                if cur.fetchone()[0] == 0:
                    cur.execute(f"ALTER TABLE teachers ADD COLUMN period_{p} VARCHAR(150) NULL AFTER period_{p-1}")
            try:
                cur.execute("ALTER TABLE substitutions DROP CHECK chk_period")
            except Error:
                pass
            cur.execute("ALTER TABLE substitutions ADD CONSTRAINT chk_period CHECK (period BETWEEN 1 AND 8)")

            # Seed the original demo roster only when the database is empty.
            cur.execute("SELECT COUNT(*) FROM teachers")
            if cur.fetchone()[0] == 0:
                seed = [
                    ('Anjali Mehta','Mathematics','10A · Algebra',None,'9B · Geometry','10A · Algebra',None,None,None,None),
                    ('Rohan Kulkarni','Mathematics',None,'9A · Trigonometry',None,'11C · Calculus','9A · Trigonometry',None,None,None),
                    ('Sunita Rao','Mathematics','11C · Statistics',None,None,None,'10B · Algebra',None,None,None),
                    ('Devendra Pillai','Science','9B · Physics','9B · Physics',None,None,'10A · Physics',None,None,None),
                    ('Meera Iyer','Science',None,'10B · Chemistry','9A · Chemistry',None,None,None,None,None),
                    ('Kabir Sheikh','Science','11C · Biology',None,None,'9B · Biology','10A · Biology',None,None,None),
                    ('Fatima Ansari','English',None,'9A · Literature','10B · Grammar',None,None,None,None,None),
                    ('Karan Malhotra','English','10A · Literature',None,None,'9B · Comprehension','11C · Literature',None,None,None),
                    ('Sneha Kapoor','History',None,'11C · World History',None,'10A · Civics',None,None,None,None),
                    ('Arvind Bose','History','9A · Ancient History','9A · Ancient History',None,None,'10B · Civics',None,None,None),
                    ('Neha Joshi','Computer Science',None,None,'11C · Programming','10B · Programming',None,None,None,None),
                    ('Vikram Nair','Computer Science','9B · Basics of CS',None,None,None,'11C · Data Structures',None,None,None),
                ]
                cur.executemany("""INSERT INTO teachers
                    (name,dept,period_1,period_2,period_3,period_4,period_5,period_6,period_7,period_8)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", seed)

            # Optional one-time admin provisioning for hosted deployment.
            cur.execute("SELECT COUNT(*) FROM users")
            if cur.fetchone()[0] == 0:
                initial_user = os.getenv("INITIAL_ADMIN_USERNAME", "").strip()
                initial_password = os.getenv("INITIAL_ADMIN_PASSWORD", "")
                if initial_user and len(initial_password) >= 12:
                    cur.execute("""INSERT INTO users (username,password_hash,role,active)
                        VALUES (%s,%s,'admin',1)""",
                        (initial_user[:100], generate_password_hash(initial_password)))
            conn.commit()
            _schema_ready = True
        finally:
            if cur:
                cur.close()
            if conn:
                conn.close()


def database_ready():
    try:
        ensure_schema()
        return True
    except Error as exc:
        print(
            "Database error:",
            "Code:", exc.errno,
            "SQL State:", exc.sqlstate,
            "Message:", exc.msg
        )
        return False


@app.before_request
def prepare_request():
    # Static assets and the health endpoint remain useful even if the DB is down.
    if request.path.startswith("/api/") or request.path == "/health":
        return None
    return None


def csrf_value():
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return api_error("Authentication required", 401)
        return fn(*args, **kwargs)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return api_error("Authentication required", 401)
        if session.get("role") != "admin":
            return api_error("Administrator access required", 403)
        return fn(*args, **kwargs)
    return wrapper


def csrf_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        supplied = request.headers.get("X-CSRF-Token", "")
        if not supplied or not secrets.compare_digest(supplied, session.get("csrf_token", "")):
            return api_error("Invalid CSRF token", 403)
        return fn(*args, **kwargs)
    return wrapper


@app.after_request
def security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    response.headers["Content-Security-Policy"] = "default-src 'self' https://fonts.googleapis.com https://fonts.gstatic.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src 'self' https://fonts.gstatic.com; script-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'self'"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/health")
def health():
    if not database_ready():
        return jsonify({"status": "degraded", "database": "unavailable"}), 503
    return jsonify({"status": "ok", "database": "ok", "date": today_local().isoformat()})


DIST_DIR = os.path.join(BASE_DIR, "dist")

@app.get("/")
def index():
    built_index = os.path.join(DIST_DIR, "index.html")
    if os.path.isfile(built_index):
        return send_from_directory(DIST_DIR, "index.html")
    return ("React frontend is not built yet. Run `cd frontend && npm install && npm run build`, then restart the server.", 503, {"Content-Type": "text/plain; charset=utf-8"})

@app.get("/assets/<path:filename>")
def frontend_assets(filename):
    assets_dir = os.path.join(DIST_DIR, "assets")
    if os.path.isfile(os.path.join(assets_dir, filename)):
        return send_from_directory(assets_dir, filename)
    # Useful during development if the Vite server is used instead.
    return api_error("Frontend assets have not been built. Run npm run build in frontend/.", 404)


@app.get("/api/setup-status")
def setup_status():
    if not database_ready():
        return jsonify({"database_ready": False, "needs_setup": False, "message": "Database is not configured or reachable."}), 503
    conn = cur = None
    try:
        conn = db_connection(); cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1")
        admins = cur.fetchone()[0]
        return jsonify({
            "database_ready": True,
            "needs_setup": admins == 0,
            "setup_enabled": bool(os.getenv("SETUP_KEY")),
            "school_name": os.getenv("SCHOOL_NAME", "The Staff Register"),
        })
    finally:
        if cur: cur.close()
        if conn: conn.close()


@app.post("/api/setup")
def setup():
    data = request.get_json(silent=True) or {}
    if not os.getenv("SETUP_KEY") or not secrets.compare_digest(str(data.get("setup_key", "")), os.getenv("SETUP_KEY")):
        return api_error("Initial setup is disabled or the setup key is incorrect", 403)
    ensure_schema()
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()[:100]
    password = str(data.get("password", ""))
    if not username or len(password) < 12:
        return api_error("Choose a username and a password of at least 12 characters")
    conn = cur = None
    try:
        conn = db_connection(); cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1")
        if cur.fetchone()[0] > 0:
            return api_error("Initial setup has already been completed", 409)
        cur.execute("""INSERT INTO users (username,password_hash,role,active)
            VALUES (%s,%s,'admin',1)""", (username, generate_password_hash(password)))
        conn.commit()
        return jsonify({"message": "Setup complete. You can now sign in."}), 201
    except Error:
        if conn: conn.rollback()
        app.logger.exception("Initial setup failed")
        return api_error("Unable to complete setup", 503)
    finally:
        if cur: cur.close()
        if conn: conn.close()


@app.get("/api/session")
def current_session():
    ensure_schema()
    return jsonify({
        "authenticated": bool(session.get("user_id")),
        "username": session.get("username"),
        "role": session.get("role"),
        "csrf_token": csrf_value(),
        "school_name": os.getenv("SCHOOL_NAME", "The Staff Register"),
    })


@app.post("/api/login")
def login():
    ensure_schema()
    data = request.get_json(silent=True) or {}
    username = str(data.get("username", "")).strip()[:100]
    password = str(data.get("password", ""))
    if not username or not password:
        return api_error("Username and password are required")
    conn = cur = None
    try:
        conn = db_connection(); cur = conn.cursor(dictionary=True)
        cur.execute("SELECT id, username, password_hash, role, active FROM users WHERE username=%s", (username,))
        user = cur.fetchone()
        if (not user or not user["active"] or user["role"] != "admin" or not check_password_hash(user["password_hash"], password)):
            return api_error("Invalid username or password", 401)
        session.clear()
        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["role"] = user["role"]
        csrf_value()
        return jsonify({"username": user["username"], "role": user["role"], "csrf_token": session["csrf_token"]})
    except Error:
        app.logger.exception("Login database error")
        return api_error("Unable to sign in right now", 503)
    finally:
        if cur: cur.close()
        if conn: conn.close()


@app.post("/api/logout")
@admin_required
@csrf_required
def logout():
    session.clear()
    return jsonify({"message": "Signed out"})


def rows_to_teachers(rows):
    return [{"id": r[0], "name": r[1], "dept": r[2], "active": bool(r[3]),
             "periods": {str(i): r[3+i] for i in range(1, 9)}}
            for r in rows]

def parse_teacher_timetable_pdf(pdf_file):
    parsed = []

    with pdfplumber.open(pdf_file) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            tables = page.extract_tables()

            if len(tables) != 1:
                raise ValueError(f"Unexpected table layout on page {page_number}")

            table = tables[0]

            for row in table[3:]:
                if not row or not row[0]:
                    continue

                initials = str(row[0]).strip()

                if initials in ("Minha Escola", "Timetable generated"):
                    continue

                if len(row) != 49:
                    raise ValueError(
                        f"Invalid timetable row for {initials} on page {page_number}"
                    )

                periods = [
                    str(cell).replace("\n", "").strip() if cell else ""
                    for cell in row[1:49]
                ]

                parsed.append({
                    "initials": initials,
                    "periods": periods
                })

    return parsed

@app.get("/api/teachers")
@admin_required
def get_teachers():
    ensure_schema(); conn = cur = None
    try:
        conn = db_connection(); cur = conn.cursor()
        cur.execute("""SELECT id,name,dept,active,period_1,period_2,period_3,period_4,period_5,period_6,period_7,period_8
                      FROM teachers WHERE active=1 ORDER BY name""")
        return jsonify(rows_to_teachers(cur.fetchall()))
    except Error:
        app.logger.exception("Teacher fetch failed")
        return api_error("Unable to load staff", 503)
    finally:
        if cur: cur.close()
        if conn: conn.close()


def validate_teacher(data):
    name = str(data.get("name", "")).strip()
    dept = str(data.get("dept", "")).strip()
    periods = data.get("periods") or {}
    if not name or len(name) > 100 or not dept or len(dept) > 100:
        return None
    clean = {str(p): (str(periods.get(str(p))).strip()[:150] if periods.get(str(p)) else None) for p in range(1, 9)}
    return name, dept, clean


@app.post("/api/teachers")
@admin_required
@csrf_required
def create_teacher():
    parsed = validate_teacher(request.get_json(silent=True) or {})
    if not parsed: return api_error("Valid name and department are required")
    name, dept, p = parsed; conn = cur = None
    try:
        conn = db_connection(); cur = conn.cursor()
        cur.execute("""INSERT INTO teachers(name,dept,period_1,period_2,period_3,period_4,period_5,period_6,period_7,period_8)
                      VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (name,dept,p['1'],p['2'],p['3'],p['4'],p['5'],p['6'],p['7'],p['8']))
        conn.commit(); return jsonify({"id":cur.lastrowid,"name":name,"dept":dept,"periods":p}),201
    except Error:
        if conn: conn.rollback()
        app.logger.exception("Teacher creation failed"); return api_error("Unable to save teacher",503)
    finally:
        if cur: cur.close()
        if conn: conn.close()


@app.put("/api/teachers/<int:teacher_id>")
@admin_required
@csrf_required
def update_teacher(teacher_id):
    parsed = validate_teacher(request.get_json(silent=True) or {})
    if not parsed: return api_error("Valid name and department are required")
    name, dept, p = parsed; conn = cur = None
    try:
        conn=db_connection(); cur=conn.cursor()
        cur.execute("""UPDATE teachers SET name=%s,dept=%s,period_1=%s,period_2=%s,
                     period_3=%s,period_4=%s,period_5=%s,period_6=%s,period_7=%s,period_8=%s WHERE id=%s AND active=1""",
                    (name,dept,p['1'],p['2'],p['3'],p['4'],p['5'],p['6'],p['7'],p['8'],teacher_id))
        if cur.rowcount==0: conn.rollback(); return api_error("Teacher not found",404)
        conn.commit(); return jsonify({"message":"Teacher updated"})
    except Error:
        if conn: conn.rollback()
        app.logger.exception("Teacher update failed"); return api_error("Unable to update teacher",503)
    finally:
        if cur: cur.close()
        if conn: conn.close()


@app.delete("/api/teachers/<int:teacher_id>")
@admin_required
@csrf_required
def deactivate_teacher(teacher_id):
    conn=cur=None
    try:
        conn=db_connection(); cur=conn.cursor()
        cur.execute("UPDATE teachers SET active=0 WHERE id=%s AND active=1",(teacher_id,))
        if cur.rowcount==0: conn.rollback(); return api_error("Teacher not found",404)
        conn.commit(); return jsonify({"message":"Teacher removed from the active roster"})
    except Error:
        if conn: conn.rollback()
        app.logger.exception("Teacher deactivation failed"); return api_error("Unable to remove teacher",503)
    finally:
        if cur: cur.close()
        if conn: conn.close()


@app.get("/api/day")
@admin_required
def get_day():
    ensure_schema(); day=today_local(); conn=cur=None
    try:
        conn=db_connection(); cur=conn.cursor(dictionary=True)
        cur.execute("""SELECT r.id,r.teacher_id,r.reporter,r.reason,r.status,r.filed_at,r.verifier,r.verified_at,
                              t.name AS teacher_name,t.dept
                       FROM leave_requests r JOIN teachers t ON t.id=r.teacher_id
                       WHERE r.leave_date=%s AND r.status='verified' ORDER BY r.filed_at DESC""",(day,))
        requests=cur.fetchall()
        cur.execute("""SELECT s.id,s.teacher_id,s.period,s.substitute_id,s.assigned_by,s.assigned_at,
                              t.name AS teacher_name,sub.name AS substitute_name
                       FROM substitutions s JOIN teachers t ON t.id=s.teacher_id
                       JOIN teachers sub ON sub.id=s.substitute_id
                       WHERE s.work_date=%s ORDER BY s.period,s.id""",(day,))
        substitutions=cur.fetchall()
        return jsonify({"date":day.isoformat(),"requests":requests,"substitutions":substitutions})
    except Error:
        app.logger.exception("Day data fetch failed"); return api_error("Unable to load today's register",503)
    finally:
        if cur: cur.close()
        if conn: conn.close()



@app.post("/api/leave")
@admin_required
@csrf_required
def report_leave():
    ensure_schema()
    data = request.get_json(silent=True) or {}

    try:
        teacher_id = int(data.get("teacher_id"))
    except (TypeError, ValueError):
        return api_error("Invalid teacher")

    reason = str(data.get("reason", "")).strip()[:500]
    day = today_local()
    conn = cur = None

    try:
        import time
        start = time.perf_counter()
        conn = db_connection()
        app.logger.info("DB connection: %.3fs", time.perf_counter() - start)
        cur = conn.cursor()

        cur.execute(
            "SELECT name FROM teachers WHERE id=%s AND active=1",
            (teacher_id,)
        )
        if not cur.fetchone():
            return api_error("Teacher not found", 404)

        cur.execute(
            """
            SELECT id FROM leave_requests
            WHERE teacher_id=%s AND leave_date=%s
            AND status IN ('pending', 'verified')
            LIMIT 1
            """,
            (teacher_id, day)
        )
        if cur.fetchone():
            return api_error("Absence is already recorded for today")

        admin_username = session["username"]

        cur.execute(
            """
            INSERT INTO leave_requests
            (teacher_id, leave_date, reporter, reason, status, verifier, verified_at)
            VALUES (%s, %s, %s, %s, 'verified', %s, NOW())
            """,
            (
                teacher_id,
                day,
                admin_username,
                reason or None,
                admin_username
            )
        )

        conn.commit()
        return jsonify({"message": "Absence recorded successfully"}), 201

    except Error:
        if conn:
            conn.rollback()
        app.logger.exception("Leave report failed")
        return api_error("Unable to record absence", 503)

    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()

@app.delete("/api/leave/<int:request_id>")
@admin_required
@csrf_required
def remove_leave(request_id):
    ensure_schema()
    day = today_local()
    conn = cur = None

    try:
        conn = db_connection()
        cur = conn.cursor(dictionary=True)

        cur.execute(
            """
            SELECT id, teacher_id
            FROM leave_requests
            WHERE id=%s AND leave_date=%s AND status='verified'
            """,
            (request_id, day)
        )
        absence = cur.fetchone()

        if not absence:
            return api_error("Today's absence record was not found", 404)

        teacher_id = absence["teacher_id"]

        cur.execute("""DELETE FROM substitutions WHERE work_date=%s AND teacher_id=%s""",(day, teacher_id))

        cur.execute("""DELETE FROM leave_requests WHERE id=%s AND leave_date=%s AND status='verified'""",(request_id, day))

        conn.commit()
        return jsonify({
            "message": "Absence removed and related substitutions cancelled"
        })

    except Error:
        if conn:
            conn.rollback()
        app.logger.exception("Absence removal failed")
        return api_error("Unable to remove absence", 503)

    finally:
        if cur:
            cur.close()
        if conn:
            conn.close()


@app.post("/api/substitutions")
@admin_required
@csrf_required
def assign_substitution():
    ensure_schema(); data=request.get_json(silent=True) or {}
    try: teacher_id=int(data.get('teacher_id')); substitute_id=int(data.get('substitute_id')); period=int(data.get('period'))
    except (TypeError,ValueError): return api_error("Invalid substitution data")
    if period not in range(1,9) or teacher_id==substitute_id: return api_error("Invalid period or substitute")
    day=today_local(); conn=cur=None; column=f"period_{period}"
    try:
        conn=db_connection(); cur=conn.cursor(dictionary=True)
        cur.execute(f"SELECT id,dept,{column} AS class_info FROM teachers WHERE id=%s AND active=1",(teacher_id,)); absent=cur.fetchone()
        cur.execute(f"SELECT id,dept,{column} AS class_info FROM teachers WHERE id=%s AND active=1",(substitute_id,)); sub=cur.fetchone()
        if not absent or not sub: return api_error("Teacher not found",404)
        if absent['class_info'] is None: return api_error("No class is scheduled for this teacher in that period")
        if sub['class_info'] is not None: return api_error("Selected substitute is teaching during this period")
        cur.execute("SELECT id FROM leave_requests WHERE teacher_id=%s AND leave_date=%s AND status IN ('pending','verified') LIMIT 1",(substitute_id,day))
        if cur.fetchone(): return api_error("Selected substitute is unavailable")
        cur.execute("SELECT id FROM substitutions WHERE work_date=%s AND substitute_id=%s AND period=%s",(day,substitute_id,period))
        if cur.fetchone(): return api_error("Selected substitute already has cover assigned for this period")
        cur.execute("SELECT id FROM substitutions WHERE work_date=%s AND teacher_id=%s AND period=%s",(day,teacher_id,period))
        if cur.fetchone(): return api_error("This class already has a substitute")
        cur.execute("SELECT id FROM leave_requests WHERE teacher_id=%s AND leave_date=%s AND status='verified' LIMIT 1",(teacher_id,day))
        if not cur.fetchone(): return api_error("Teacher does not have a verified absence")
        cur.execute("INSERT INTO substitutions(work_date,teacher_id,period,substitute_id,assigned_by) VALUES(%s,%s,%s,%s,%s)",(day,teacher_id,period,substitute_id,session['username']))
        conn.commit(); return jsonify({"message":"Substitute assigned"}),201
    except Error:
        if conn: conn.rollback()
        app.logger.exception("Substitution assignment failed"); return api_error("Unable to assign substitute",503)
    finally:
        if cur: cur.close()
        if conn: conn.close()

@app.errorhandler(413)
def too_large(_):
    return api_error("Request is too large",413)


if __name__ == '__main__':
    app.run(host='127.0.0.1',port=int(os.getenv('PORT','5000')),debug=False)
