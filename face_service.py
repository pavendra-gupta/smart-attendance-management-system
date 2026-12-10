import cv2
import os
import numpy as np
from database import get_connection


# =========================================================
# CONFIGURATION
# =========================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

YUNET_MODEL = os.path.join(
    BASE_DIR,
    "models",
    "face_detection_yunet_2026may.onnx"
)

SFACE_MODEL = os.path.join(
    BASE_DIR,
    "models",
    "face_recognition_sface_2021dec.onnx"
)


# =========================================================
# LOAD MODELS
# =========================================================

_detector = None
_recognizer = None


def load_models():

    global _detector
    global _recognizer

    # -----------------------------------------------------
    # YuNet Face Detector
    # -----------------------------------------------------

    if _detector is None:

        if not os.path.exists(YUNET_MODEL):

            raise FileNotFoundError(
                f"YuNet model not found:\n{YUNET_MODEL}"
            )

        _detector = cv2.FaceDetectorYN.create(
            YUNET_MODEL,
            "",
            (320, 320),
            0.9,
            0.3,
            5000
        )

    # -----------------------------------------------------
    # SFace Face Recognizer
    # -----------------------------------------------------

    if _recognizer is None:

        if not os.path.exists(SFACE_MODEL):

            raise FileNotFoundError(
                f"SFace model not found:\n{SFACE_MODEL}"
            )

        _recognizer = cv2.FaceRecognizerSF.create(
            SFACE_MODEL,
            ""
        )

    return _detector, _recognizer


# =========================================================
# CREATE FACE EMBEDDING
# =========================================================

def create_face_embedding(image_bytes):

    try:

        detector, recognizer = load_models()

        # -------------------------------------------------
        # Convert image bytes → numpy array
        # -------------------------------------------------

        image_array = np.frombuffer(
            image_bytes,
            dtype=np.uint8
        )

        # -------------------------------------------------
        # Decode image
        # -------------------------------------------------

        frame = cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR
        )

        if frame is None:

            return None, "Unable to read captured image."

        # -------------------------------------------------
        # Get image dimensions
        # -------------------------------------------------

        height, width = frame.shape[:2]

        detector.setInputSize(
            (width, height)
        )

        # -------------------------------------------------
        # Detect faces
        # -------------------------------------------------

        _, faces = detector.detect(frame)

        # -------------------------------------------------
        # No face
        # -------------------------------------------------

        if faces is None or len(faces) == 0:

            return None, "No face detected."

        # -------------------------------------------------
        # Multiple faces
        # -------------------------------------------------

        if len(faces) > 1:

            return (
                None,
                "Multiple faces detected. "
                "Please capture only one student."
            )

        # -------------------------------------------------
        # One face
        # -------------------------------------------------

        face = faces[0]

        # -------------------------------------------------
        # Align face
        # -------------------------------------------------

        aligned_face = recognizer.alignCrop(
            frame,
            face
        )

        if aligned_face is None:

            return None, "Could not align face."

        # -------------------------------------------------
        # Generate SFace feature
        # -------------------------------------------------

        embedding = recognizer.feature(
            aligned_face
        )

        if embedding is None:

            return None, "Could not generate face embedding."

        # -------------------------------------------------
        # IMPORTANT:
        # SFace feature must be stored as float32
        # -------------------------------------------------

        embedding = np.asarray(
            embedding,
            dtype=np.float32
        )

        return (
            embedding,
            "Face embedding created successfully."
        )

    except Exception as e:

        return (
            None,
            f"Face processing error: {e}"
        )


# =========================================================
# SAVE FACE EMBEDDING
# =========================================================

def save_face_embedding(
    student_id,
    embedding,
    model_name="opencv_sface"
):

    conn = get_connection()

    try:

        cursor = conn.cursor()

        embedding = np.asarray(
            embedding,
            dtype=np.float32
        )

        embedding_bytes = embedding.tobytes()

        cursor.execute(
            """
            INSERT INTO face_profiles
            (
                student_id,
                face_embedding,
                model_name
            )
            VALUES (%s, %s, %s)
            ON CONFLICT (student_id)

            DO UPDATE SET
                face_embedding = excluded.face_embedding,
                model_name = excluded.model_name,
                updated_at = CURRENT_TIMESTAMP
            """,
            (
                int(student_id),
                embedding_bytes,
                model_name
            )
        )

        conn.commit()

        return True, "Face registered successfully."

    except Exception as e:

        conn.rollback()

        return False, f"Database error: {e}"

    finally:

        conn.close()


# =========================================================
# VERIFY FACE FROM BROWSER IMAGE
# =========================================================

def verify_face_from_image(student_id, image_bytes):

    try:

        detector, recognizer = load_models()

        conn = get_connection()

        try:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT face_embedding
                FROM face_profiles
                WHERE student_id = %s
                """,
                (int(student_id),)
            )

            record = cursor.fetchone()

        finally:

            conn.close()

        if record is None:
            return False, 0.0, "Face not registered"

        stored_embedding = np.frombuffer(
            record["face_embedding"],
            dtype=np.float32
        ).reshape(1, -1)

        image_array = np.frombuffer(
            image_bytes,
            dtype=np.uint8
        )

        frame = cv2.imdecode(
            image_array,
            cv2.IMREAD_COLOR
        )

        if frame is None:
            return False, 0.0, "Unable to read captured image"

        height, width = frame.shape[:2]

        detector.setInputSize((width, height))

        _, faces = detector.detect(frame)

        if faces is None or len(faces) == 0:
            return False, 0.0, "No face detected"

        if len(faces) > 1:
            return False, 0.0, "Multiple faces detected"

        aligned_face = recognizer.alignCrop(
            frame,
            faces[0]
        )

        if aligned_face is None:
            return False, 0.0, "Could not align face"

        live_embedding = recognizer.feature(
            aligned_face
        )

        if live_embedding is None:
            return False, 0.0, "Could not extract face feature"

        live_embedding = np.asarray(
            live_embedding,
            dtype=np.float32
        )

        if stored_embedding.shape != live_embedding.shape:
            return False, 0.0, "Face embedding format mismatch"

        similarity = recognizer.match(
            stored_embedding,
            live_embedding,
            cv2.FaceRecognizerSF_FR_COSINE
        )

        similarity = float(similarity)

        if similarity >= 0.363:
            return True, similarity, "Face matched"

        return False, similarity, "Face not matched"

    except Exception as e:

        return False, 0.0, f"Face verification error: {e}"
