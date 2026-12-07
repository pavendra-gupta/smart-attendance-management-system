import streamlit as st
import hashlib

from database import get_connection


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def get_teacher_secret():
    try:
        return st.secrets["security"]["teacher_create_code"]
    except Exception:
        return None


def teacher_management_pg():

    # ADMIN ACCESS CHECK
    if not st.session_state.get("admin_logged_in", False):
        st.error("Please login as Admin first.")
        return

    st.subheader("Teacher Management")

    teacher_menu = st.radio(
        "Select Action",
        [
            "Add Teacher",
            "View Teachers",
            "Edit Teacher",
            "Delete Teacher"
        ],
        horizontal=True,
        key="teacher_pg_action"
    )

    # ==========================================
    # ADD TEACHER
    # ==========================================

    if teacher_menu == "Add Teacher":

        st.subheader("Add New Teacher")

        teacher_id = st.text_input("Teacher ID", key="pg_add_tid")
        name = st.text_input("Teacher Name", key="pg_add_name")
        email = st.text_input("Teacher Email", key="pg_add_email")
        password = st.text_input(
            "Password", type="password", key="pg_add_password"
        )
        confirm_password = st.text_input(
            "Confirm Password", type="password", key="pg_add_confirm"
        )
        secret_code = st.text_input(
            "Teacher Creation Secret Code",
            type="password",
            key="pg_teacher_secret"
        )

        if st.button("Add Teacher", key="pg_add_teacher_btn"):

            if not all([
                teacher_id.strip(),
                name.strip(),
                email.strip(),
                password,
                confirm_password,
                secret_code
            ]):
                st.error("Please fill all fields.")
                return

            if password != confirm_password:
                st.error("Passwords do not match.")
                return

            expected_code = get_teacher_secret()

            if not expected_code:
                st.error("Teacher creation secret is not configured in Streamlit Secrets.")
                return

            if secret_code != expected_code:
                st.error("Invalid Teacher Secret Code.")
                return

            conn = None

            try:
                conn = get_connection()
                cursor = conn.cursor()

                cursor.execute(
                    """
                    SELECT id
                    FROM teachers
                    WHERE LOWER(TRIM(teacher_id)) = LOWER(TRIM(%s))
                       OR LOWER(TRIM(email)) = LOWER(TRIM(%s))
                    """,
                    (teacher_id.strip(), email.strip())
                )

                if cursor.fetchone():
                    st.error("Teacher ID or Email already exists.")
                    return

                cursor.execute(
                    """
                    INSERT INTO teachers
                    (teacher_id, name, email, password, created_at)
                    VALUES (%s, %s, %s, %s, CURRENT_TIMESTAMP)
                    """,
                    (
                        teacher_id.strip(),
                        name.strip(),
                        email.strip().lower(),
                        hash_password(password)
                    )
                )

                conn.commit()
                st.success("Teacher added successfully.")

            except Exception as e:
                if conn:
                    conn.rollback()
                st.error(f"Database Error: {e}")

            finally:
                if conn:
                    conn.close()

    # ==========================================
    # VIEW TEACHERS
    # ==========================================

    elif teacher_menu == "View Teachers":

        conn = None

        try:
            conn = get_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT id, teacher_id, name, email, created_at
                FROM teachers
                ORDER BY id DESC
                """
            )

            teachers = cursor.fetchall()

            if not teachers:
                st.info("No teachers found.")
            else:
                st.info(f"Total Teachers: {len(teachers)}")

                for teacher in teachers:
                    with st.expander(
                        f"{teacher[2]} ({teacher[1]})"
                    ):
                        st.write(f"Database ID: {teacher[0]}")
                        st.write(f"Teacher ID: {teacher[1]}")
                        st.write(f"Name: {teacher[2]}")
                        st.write(f"Email: {teacher[3]}")
                        st.write(f"Created: {teacher[4]}")

        except Exception as e:
            st.error(f"Database Error: {e}")

        finally:
            if conn:
                conn.close()

    # ==========================================
    # EDIT TEACHER
    # ==========================================

    elif teacher_menu == "Edit Teacher":

        conn = None

        try:
            conn = get_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT id, teacher_id, name, email
                FROM teachers
                ORDER BY name
                """
            )

            teachers = cursor.fetchall()

        except Exception as e:
            st.error(f"Database Error: {e}")
            return

        finally:
            if conn:
                conn.close()

        if not teachers:
            st.info("No teachers available.")
            return

        options = {
            f"{t[2]} ({t[1]})": t[0]
            for t in teachers
        }

        selected = st.selectbox(
            "Select Teacher",
            list(options.keys()),
            key="pg_edit_select"
        )

        selected_id = options[selected]
        current = next(t for t in teachers if t[0] == selected_id)

        new_teacher_id = st.text_input(
            "Teacher ID", value=current[1] or "",
            key=f"pg_edit_tid_{selected_id}"
        )
        new_name = st.text_input(
            "Teacher Name", value=current[2] or "",
            key=f"pg_edit_name_{selected_id}"
        )
        new_email = st.text_input(
            "Teacher Email", value=current[3] or "",
            key=f"pg_edit_email_{selected_id}"
        )
        new_password = st.text_input(
            "New Password (leave blank to keep current)",
            type="password",
            key=f"pg_edit_password_{selected_id}"
        )

        if st.button("Update Teacher", key=f"pg_update_{selected_id}"):

            if not all([
                new_teacher_id.strip(),
                new_name.strip(),
                new_email.strip()
            ]):
                st.error("All fields except new password are required.")
                return

            conn = None

            try:
                conn = get_connection()
                cursor = conn.cursor()

                cursor.execute(
                    """
                    SELECT id FROM teachers
                    WHERE (
                        LOWER(TRIM(teacher_id)) = LOWER(TRIM(%s))
                        OR LOWER(TRIM(email)) = LOWER(TRIM(%s))
                    )
                    AND id != %s
                    """,
                    (
                        new_teacher_id.strip(),
                        new_email.strip(),
                        selected_id
                    )
                )

                if cursor.fetchone():
                    st.error("Teacher ID or Email already exists.")
                    return

                if new_password:
                    cursor.execute(
                        """
                        UPDATE teachers
                        SET teacher_id=%s, name=%s, email=%s, password=%s
                        WHERE id=%s
                        """,
                        (
                            new_teacher_id.strip(),
                            new_name.strip(),
                            new_email.strip().lower(),
                            hash_password(new_password),
                            selected_id
                        )
                    )
                else:
                    cursor.execute(
                        """
                        UPDATE teachers
                        SET teacher_id=%s, name=%s, email=%s
                        WHERE id=%s
                        """,
                        (
                            new_teacher_id.strip(),
                            new_name.strip(),
                            new_email.strip().lower(),
                            selected_id
                        )
                    )

                conn.commit()
                st.success("Teacher updated successfully.")
                st.rerun()

            except Exception as e:
                if conn:
                    conn.rollback()
                st.error(f"Database Error: {e}")

            finally:
                if conn:
                    conn.close()

    # ==========================================
    # DELETE TEACHER
    # ==========================================

    elif teacher_menu == "Delete Teacher":

        conn = None

        try:
            conn = get_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT id, teacher_id, name, email
                FROM teachers
                ORDER BY name
                """
            )

            teachers = cursor.fetchall()

        except Exception as e:
            st.error(f"Database Error: {e}")
            return

        finally:
            if conn:
                conn.close()

        if not teachers:
            st.info("No teachers available.")
            return

        options = {
            f"{t[2]} ({t[1]})": t[0]
            for t in teachers
        }

        selected = st.selectbox(
            "Select Teacher",
            list(options.keys()),
            key="pg_delete_select"
        )

        selected_id = options[selected]

        st.warning("Deleting a teacher is a permanent action.")

        confirm = st.checkbox(
            "I confirm that I want to delete this teacher.",
            key="pg_confirm_delete"
        )

        if st.button("Delete Teacher", key="pg_delete_teacher_btn"):

            if not confirm:
                st.error("Please confirm deletion first.")
                return

            conn = None

            try:
                conn = get_connection()
                cursor = conn.cursor()

                cursor.execute(
                    """
                    DELETE FROM teacher_student
                    WHERE teacher_id = %s
                    """,
                    (selected_id,)
                )

                cursor.execute(
                    """
                    DELETE FROM teachers
                    WHERE id = %s
                    """,
                    (selected_id,)
                )

                conn.commit()
                st.success("Teacher deleted successfully.")
                st.rerun()

            except Exception as e:
                if conn:
                    conn.rollback()
                st.error(
                    f"Teacher could not be deleted. "
                    f"Check related records. Database Error: {e}"
                )

            finally:
                if conn:
                    conn.close()


# ==========================================
# TEACHER LOGIN VERIFICATION
# ==========================================

def verify_teacher_login(email, password):

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, teacher_id, name, email, password
            FROM teachers
            WHERE LOWER(TRIM(email)) = LOWER(TRIM(%s))
            """,
            (email.strip(),)
        )

        teacher = cursor.fetchone()

        if not teacher:
            return None

        if teacher[4] != hash_password(password):
            return None

        return {
            "id": teacher[0],
            "teacher_id": teacher[1],
            "name": teacher[2],
            "email": teacher[3]
        }

    except Exception:
        return None

    finally:
        if conn:
            conn.close()
