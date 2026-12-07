import streamlit as st
import hashlib
from database import get_connection


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def admin_setup_pg():

    st.title("Admin Setup")
    st.write("Create the first administrator account.")

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Prevent simultaneous first-admin creation
        cursor.execute("SELECT pg_advisory_xact_lock(74120261207)")

        cursor.execute("SELECT COUNT(*) FROM admins")
        admin_count = cursor.fetchone()[0]

        if admin_count > 0:
            st.error(
                "Initial Admin Setup is permanently closed. "
                "An administrator account already exists."
            )
            return

    except Exception as e:
        st.error(f"Database Error: {e}")
        return

    finally:
        if conn:
            conn.close()

    st.info("This setup can create only the first Admin account.")

    admin_id = st.text_input("Admin ID", key="pg_setup_admin_id")
    name = st.text_input("Admin Name", key="pg_setup_admin_name")
    email = st.text_input("Admin Email", key="pg_setup_admin_email")
    password = st.text_input(
        "Password", type="password", key="pg_setup_admin_password"
    )
    confirm_password = st.text_input(
        "Confirm Password",
        type="password",
        key="pg_setup_admin_confirm"
    )
    setup_code = st.text_input(
        "Initial Admin Secret Code",
        type="password",
        key="pg_initial_admin_secret"
    )

    if st.button("Create First Admin", key="pg_create_first_admin"):

        if not all([
            admin_id.strip(),
            name.strip(),
            email.strip(),
            password,
            confirm_password,
            setup_code
        ]):
            st.error("Please fill all fields.")
            return

        if password != confirm_password:
            st.error("Passwords do not match.")
            return

        try:
            expected_code = st.secrets["security"]["admin_setup_code"]

        except Exception as e:
            st.error(f"Secrets Configuration Error: {type(e).__name__}")
            return

        if setup_code != expected_code:
            st.error("Invalid Admin Setup Secret Code.")
            return

        conn = None

        try:
            conn = get_connection()
            cursor = conn.cursor()

            # Serialize setup attempts and recheck
            cursor.execute("SELECT pg_advisory_xact_lock(74120261207)")
            cursor.execute("SELECT COUNT(*) FROM admins")

            if cursor.fetchone()[0] > 0:
                st.error("An Admin account already exists. Setup is closed.")
                return

            cursor.execute(
                """
                INSERT INTO admins (admin_id, name, email, password)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    admin_id.strip(),
                    name.strip(),
                    email.strip().lower(),
                    hash_password(password)
                )
            )

            conn.commit()
            st.success("First Admin account created successfully.")
            st.info("You can now use Admin Login.")

        except Exception as e:
            if conn:
                conn.rollback()
            st.error(f"Database Error: {e}")

        finally:
            if conn:
                conn.close()
