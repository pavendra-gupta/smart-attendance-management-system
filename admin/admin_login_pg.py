import streamlit as st
from database import get_connection
import hashlib


def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()


def admin_login_pg():

    st.title("Admin Login")

    admin_id = st.text_input("Admin ID", key="pg_admin_login_id")
    password = st.text_input(
        "Password",
        type="password",
        key="pg_admin_login_password"
    )

    if st.button("Login", key="pg_admin_login_button"):

        if not admin_id.strip() or not password:
            st.error("Please enter Admin ID and Password.")
            return

        conn = None

        try:
            conn = get_connection()
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT id, admin_id, name, email
                FROM admins
                WHERE admin_id = %s
                AND password = %s
                """,
                (admin_id.strip(), hash_password(password))
            )

            admin = cursor.fetchone()

            if admin:
                st.session_state["admin_logged_in"] = True
                st.session_state["admin_id"] = admin[0]
                st.session_state["admin_name"] = admin[2]
                st.session_state["admin_email"] = admin[3]

                st.success(f"Welcome, {admin[2]}!")
                st.rerun()
            else:
                st.error("Invalid Admin ID or Password.")

        except Exception as e:
            st.error(f"Database Error: {e}")

        finally:
            if conn:
                conn.close()
