
import streamlit as st
import psycopg
import os


# =========================================================
# DATABASE CONFIGURATION
# =========================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_TOTAL_CLASSES = 30
SCHEMA_NAME = "sams_app"

EXPECTED_TABLES = {
    "admins",
    "attendance",
    "class_control",
    "class_schedule",
    "classroom_location_settings",
    "face_profiles",
    "students",
    "teacher_class_schedule",
    "teacher_student",
    "teachers",
}


# =========================================================
# HYBRID ROW: SUPPORTS row[0] AND row["column"]
# =========================================================

class HybridRow(dict):

    def __init__(self, columns, values):
        super().__init__(zip(columns, values))
        self._values = tuple(values)

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return super().__getitem__(key)


def hybrid_row_factory(cursor):
    columns = [
        column.name for column in (cursor.description or ())
    ]
    return lambda values: HybridRow(columns, values)


# =========================================================
# POSTGRESQL CONNECTION
# =========================================================

def get_connection():

    conn = psycopg.connect(
        st.secrets["database"]["conninfo"],
        row_factory=hybrid_row_factory,
        sslmode="require"
    )

    conn.execute("SET search_path TO sams_app")

    return conn


# =========================================================
# VERIFY EXISTING CLOUD DATABASE
# =========================================================

def create_database():

    conn = get_connection()

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = %s
              AND table_type = 'BASE TABLE'
        """, (SCHEMA_NAME,))

        existing_tables = {
            row["table_name"] for row in cursor.fetchall()
        }

        missing_tables = EXPECTED_TABLES - existing_tables

        if missing_tables:
            raise RuntimeError(
                "Required SAMS tables missing from Supabase: "
                + ", ".join(sorted(missing_tables))
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()



def get_total_classes(year, month):

    conn = get_connection()

    try:
        record = conn.execute(
            """
            SELECT total_classes
            FROM class_schedule
            WHERE year = %s AND month = %s
            """,
            (int(year), int(month))
        ).fetchone()

        if record:
            return int(record["total_classes"])

        return DEFAULT_TOTAL_CLASSES

    finally:
        conn.close()


def get_class_status(year, month):

    conn = get_connection()

    try:
        record = conn.execute(
            """
            SELECT is_closed
            FROM class_schedule
            WHERE year = %s AND month = %s
            """,
            (int(year), int(month))
        ).fetchone()

        return bool(record["is_closed"]) if record else False

    finally:
        conn.close()


def close_classes(year, month):

    conn = get_connection()

    try:
        conn.execute(
            """
            UPDATE class_schedule
            SET is_closed = TRUE,
                updated_at = CURRENT_TIMESTAMP
            WHERE year = %s AND month = %s
            """,
            (int(year), int(month))
        )
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def save_total_classes(year, month, total_classes):

    conn = get_connection()

    try:
        conn.execute(
            """
            INSERT INTO class_schedule
                (year, month, total_classes)
            VALUES (%s, %s, %s)
            ON CONFLICT (year, month)
            DO UPDATE SET
                total_classes = EXCLUDED.total_classes,
                updated_at = CURRENT_TIMESTAMP
            """,
            (int(year), int(month), int(total_classes))
        )
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def get_teacher_total_classes(teacher_db_id, year, month):

    conn = get_connection()

    try:
        record = conn.execute(
            """
            SELECT total_classes
            FROM teacher_class_schedule
            WHERE teacher_db_id = %s
              AND year = %s
              AND month = %s
            """,
            (int(teacher_db_id), int(year), int(month))
        ).fetchone()

        if record:
            return int(record["total_classes"])

        return DEFAULT_TOTAL_CLASSES

    finally:
        conn.close()


def save_teacher_total_classes(
    teacher_db_id, year, month, total_classes
):

    conn = get_connection()

    try:
        conn.execute(
            """
            INSERT INTO teacher_class_schedule
                (teacher_db_id, year, month, total_classes)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (teacher_db_id, year, month)
            DO UPDATE SET
                total_classes = EXCLUDED.total_classes,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                int(teacher_db_id),
                int(year),
                int(month),
                int(total_classes)
            )
        )
        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


# =========================================================
# CREATE DATABASE WHEN MODULE LOADS
# =========================================================

create_database()

# =========================================================
# CLASSROOM LOCATION MANAGEMENT
# =========================================================

def get_active_classroom_location():

    conn = get_connection()

    try:
        record = conn.execute(
            """
            SELECT
                id,
                classroom_name,
                latitude,
                longitude,
                allowed_radius,
                updated_at,
                updated_by
            FROM classroom_location_settings
            WHERE id = 1
              AND is_active = TRUE
            """
        ).fetchone()

        return record

    finally:
        conn.close()


def update_classroom_location(
    classroom_name,
    latitude,
    longitude,
    allowed_radius,
    updated_by
):

    classroom_name = str(classroom_name).strip()
    latitude = float(latitude)
    longitude = float(longitude)
    allowed_radius = int(allowed_radius)

    if not classroom_name:
        raise ValueError("Classroom name cannot be empty.")

    if not -90 <= latitude <= 90:
        raise ValueError("Invalid latitude.")

    if not -180 <= longitude <= 180:
        raise ValueError("Invalid longitude.")

    if not 0 < allowed_radius <= 5000:
        raise ValueError("Radius must be between 1 and 5000 meters.")

    conn = get_connection()

    try:
        conn.execute(
            """
            UPDATE classroom_location_settings
            SET classroom_name = %s,
                latitude = %s,
                longitude = %s,
                allowed_radius = %s,
                is_active = TRUE,
                updated_at = CURRENT_TIMESTAMP,
                updated_by = %s
            WHERE id = 1
            """,
            (
                classroom_name,
                latitude,
                longitude,
                allowed_radius,
                updated_by
            )
        )

        conn.commit()
        return True

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()