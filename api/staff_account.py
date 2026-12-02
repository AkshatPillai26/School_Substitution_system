"""Admin-only staff account routes for The Staff Register.

The application supplies its existing database connection, authentication,
CSRF, and API-error helpers when creating this Blueprint. This module does
not create a second login system or modify the database schema.
"""

from flask import Blueprint, jsonify, request
from mysql.connector import Error, IntegrityError
from werkzeug.security import generate_password_hash


def create_staff_accounts_blueprint(
    *,
    db_connection,
    admin_required,
    csrf_required,
    api_error,
    logger,
):
    """Create the staff-account Blueprint using helpers from the main app."""
    staff_accounts = Blueprint("staff_accounts", __name__)

    @staff_accounts.get("/api/admin/accounts")
    @admin_required
    def list_accounts():
        conn = cur = None
        try:
            conn = db_connection()
            cur = conn.cursor(dictionary=True)
            cur.execute(
                """
                SELECT u.id, u.username, u.role, u.active, u.teacher_id,
                       t.name AS teacher_name
                FROM users u
                LEFT JOIN teachers t ON t.id = u.teacher_id
                ORDER BY u.username
                """
            )
            return jsonify(cur.fetchall())
        except Error:
            logger.exception("Staff account listing failed")
            return api_error("Unable to load staff accounts", 503)
        finally:
            if cur:
                cur.close()
            if conn:
                conn.close()

    @staff_accounts.post("/api/admin/accounts")
    @admin_required
    @csrf_required
    def create_account():
        data = request.get_json(silent=True) or {}
        username = str(data.get("username", "")).strip()[:100]
        password = str(data.get("password", ""))

        try:
            teacher_id = int(data.get("teacher_id"))
        except (TypeError, ValueError):
            return api_error("Choose a valid staff member")

        if not username:
            return api_error("A username is required")
        if len(password) < 12:
            return api_error("Password must be at least 12 characters")

        conn = cur = None
        try:
            conn = db_connection()
            cur = conn.cursor(dictionary=True)

            cur.execute(
                "SELECT id FROM teachers WHERE id=%s AND active=1",
                (teacher_id,),
            )
            if not cur.fetchone():
                return api_error("Staff member not found", 404)

            # A teacher should have only one login account, including inactive
            # accounts, so historical account links are not silently replaced.
            cur.execute(
                "SELECT id FROM users WHERE teacher_id=%s LIMIT 1",
                (teacher_id,),
            )
            if cur.fetchone():
                return api_error("This staff member already has a login account")

            cur.execute(
                """
                INSERT INTO users (username, password_hash, role, teacher_id, active)
                VALUES (%s, %s, 'staff', %s, 1)
                """,
                (username, generate_password_hash(password), teacher_id),
            )
            conn.commit()
            return jsonify({"message": "Staff account created"}), 201

        except IntegrityError:
            if conn:
                conn.rollback()
            return api_error("That username is already in use")
        except Error:
            if conn:
                conn.rollback()
            logger.exception("Staff account creation failed")
            return api_error("Unable to create staff account", 503)
        finally:
            if cur:
                cur.close()
            if conn:
                conn.close()

    @staff_accounts.put("/api/admin/accounts/<int:user_id>/link")
    @admin_required
    @csrf_required
    def link_account(user_id):
        data = request.get_json(silent=True) or {}
        try:
            teacher_id = int(data.get("teacher_id"))
        except (TypeError, ValueError):
            return api_error("Choose a staff member")

        conn = cur = None
        try:
            conn = db_connection()
            cur = conn.cursor(dictionary=True)

            cur.execute(
                "SELECT id FROM teachers WHERE id=%s AND active=1",
                (teacher_id,),
            )
            if not cur.fetchone():
                return api_error("Staff member not found", 404)

            cur.execute(
                "SELECT id FROM users WHERE teacher_id=%s AND id<>%s LIMIT 1",
                (teacher_id, user_id),
            )
            if cur.fetchone():
                return api_error("This staff member is already linked to another account")

            cur.execute(
                "UPDATE users SET teacher_id=%s WHERE id=%s AND role='staff'",
                (teacher_id, user_id),
            )
            if not cur.rowcount:
                conn.rollback()
                return api_error("Staff account not found", 404)

            conn.commit()
            return jsonify({"message": "Staff account linked"})

        except Error:
            if conn:
                conn.rollback()
            logger.exception("Staff account linking failed")
            return api_error("Unable to link staff account", 503)
        finally:
            if cur:
                cur.close()
            if conn:
                conn.close()

    return staff_accounts
