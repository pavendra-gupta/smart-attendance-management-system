import streamlit as st
from admin.classroom_location import classroom_location_management
from admin.teacher_management_pg import teacher_management_pg
from admin.student_management_pg import student_management
from admin.attendance_management_pg import attendance_management


def admin_dashboard_pg():

    if not st.session_state.get("admin_logged_in", False):
        st.warning("Please login as Admin first.")
        return

    st.title("Admin Dashboard")

    admin_name = st.session_state.get("admin_name", "Admin")
    st.success(f"Welcome, {admin_name}!")

    admin_menu = st.selectbox(
        "Admin Menu",
[
    "Dashboard",
    "Teacher Management",
    "Student Management",
    "Attendance Management",
    "Classroom Location"
],
        key="admin_dashboard_pg_menu"
    )

    if admin_menu == "Dashboard":

        st.subheader("Admin Dashboard")

        conn = None

        try:
            from database import get_connection

            conn = get_connection()
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM students")
            total_students = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM teachers")
            total_teachers = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM attendance")
            total_attendance = cursor.fetchone()[0]

            col1, col2, col3 = st.columns(3)

            col1.metric("Students", total_students)
            col2.metric("Teachers", total_teachers)
            col3.metric("Attendance Records", total_attendance)

        except Exception as e:
            st.error(f"Database Error: {e}")

        finally:
            if conn:
                conn.close()

    elif admin_menu == "Teacher Management":
        teacher_management_pg()

    elif admin_menu == "Student Management":
        student_management()

    elif admin_menu == "Attendance Management":
        attendance_management()

    elif admin_menu == "Classroom Location":
        classroom_location_management()
