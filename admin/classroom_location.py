
import streamlit as st

from streamlit_geolocation import streamlit_geolocation

from database import (
    get_active_classroom_location,
    update_classroom_location
)


def classroom_location_management():

    st.subheader("Classroom Location Management")

    try:
        location = get_active_classroom_location()

        if location is None:
            st.error("No active classroom location found.")
            return

        st.success("Active Classroom Location")

        st.write(f"Last Updated: {location['updated_at']}")
        st.write(f"Updated By: {location['updated_by'] or 'N/A'}")

        st.divider()

        st.subheader("Capture Current GPS Location")

        # Initialize form values from database
        st.session_state.setdefault(
            "classroom_name_input",
            location["classroom_name"]
        )

        st.session_state.setdefault(
            "classroom_latitude_input",
            float(location["latitude"])
        )

        st.session_state.setdefault(
            "classroom_longitude_input",
            float(location["longitude"])
        )

        st.session_state.setdefault(
            "classroom_radius_input",
            int(location["allowed_radius"])
        )

        # Browser GPS component
        gps_location = streamlit_geolocation()

        if gps_location:

            gps_latitude = gps_location.get("latitude")
            gps_longitude = gps_location.get("longitude")

            if gps_latitude is not None and gps_longitude is not None:

                captured_coordinates = (
                    float(gps_latitude),
                    float(gps_longitude)
                )

                previous_coordinates = st.session_state.get(
                    "_last_classroom_gps"
                )

                if captured_coordinates != previous_coordinates:

                    st.session_state["classroom_latitude_input"] = (
                        captured_coordinates[0]
                    )

                    st.session_state["classroom_longitude_input"] = (
                        captured_coordinates[1]
                    )

                    st.session_state["_last_classroom_gps"] = (
                        captured_coordinates
                    )

                    st.success("Current GPS location captured successfully!")

                accuracy = gps_location.get("accuracy")

                if accuracy is not None:
                    st.info(f"GPS Accuracy: {accuracy:.2f} meters")

            else:
                st.warning("GPS coordinates not received. Please allow location permission.")

        st.divider()

        st.subheader("Update Classroom Location")

        with st.form("classroom_location_update_form"):

            classroom_name = st.text_input(
                "Classroom Name",
                key="classroom_name_input"
            )

            latitude = st.number_input(
                "Latitude",
                min_value=-90.0,
                max_value=90.0,
                format="%.10f",
                key="classroom_latitude_input"
            )

            longitude = st.number_input(
                "Longitude",
                min_value=-180.0,
                max_value=180.0,
                format="%.10f",
                key="classroom_longitude_input"
            )

            allowed_radius = st.number_input(
                "Allowed Radius (meters)",
                min_value=1,
                max_value=5000,
                step=10,
                key="classroom_radius_input"
            )

            submitted = st.form_submit_button(
                "Update Classroom Location",
                type="primary"
            )

            if submitted:

                admin_name = st.session_state.get(
                    "admin_name",
                    "Admin"
                )

                update_classroom_location(
                    classroom_name,
                    latitude,
                    longitude,
                    allowed_radius,
                    admin_name
                )

                st.success(
                    "Classroom location updated successfully!"
                )

                st.rerun()

    except Exception as e:

        st.error(f"Classroom Location Error: {e}")
