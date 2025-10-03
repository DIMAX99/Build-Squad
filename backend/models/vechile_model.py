import cv2
import numpy as np
from ultralytics import YOLO
import pytesseract
import sqlite3
import os
import time
from fuzzywuzzy import process
from collections import deque, defaultdict

# -------------------------
# Configure Tesseract OCR
# -------------------------
pytesseract.pytesseract.tesseract_cmd = r"C:\Users\dipes\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"

# -------------------------
# Setup Database
# -------------------------
DB_PATH = os.path.join(os.path.dirname(__file__), "plates.db")

if not os.path.exists(DB_PATH):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS authorized (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plate TEXT UNIQUE,
                    owner_name TEXT)""")
    sample_plates = [("MH12AB1234", "Alice"), ("MH14CD5678", "Bob"), ("MH20EF9876", "Charlie")]
    for plate, owner in sample_plates:
        c.execute("INSERT OR IGNORE INTO authorized (plate, owner_name) VALUES (?, ?)", (plate, owner))
    conn.commit()
    conn.close()
    print("[INFO] Database created with sample plates.")

# -------------------------
# Fuzzy DB check
# -------------------------
def check_plate_fuzzy(plate_text, threshold=80):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT plate, owner_name FROM authorized")
    rows = c.fetchall()
    conn.close()

    plates = [row[0] for row in rows]
    if not plates:
        return False, None

    match, score = process.extractOne(plate_text, plates)
    if score >= threshold:
        owner = [row[1] for row in rows if row[0] == match][0]
        return True, owner
    return False, None

# -------------------------
# Load YOLO models
# -------------------------
vehicles_model = YOLO("yolov8n.pt")  # COCO vehicle detection
license_plate_model = YOLO("license_plate_detector.pt")  # YOLO plate detection

VEHICLE_CLASSES = [2, 3, 5, 7]  # car, motorcycle, bus, truck

# -------------------------
# Simple centroid tracker
# -------------------------
def get_centroid(box):
    x1, y1, x2, y2 = box
    cx = int((x1 + x2) / 2)
    cy = int((y1 + y2) / 2)
    return (cx, cy)

tracked_plates = {}
ocr_history = defaultdict(lambda: deque(maxlen=10))  # Track OCR history over 10 frames
recent_plates = {}
COOLDOWN = 3  # seconds

# -------------------------
# Start webcam
# -------------------------
cap = cv2.VideoCapture(0)
print("[INFO] Starting webcam. Press 'q' to quit.")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame_resized = cv2.resize(frame, (640, 480))
    current_time = time.time()

    # Detect vehicles
    vehicle_results = vehicles_model(frame_resized)[0]

    # Detect license plates
    plate_results = license_plate_model(frame_resized)[0]

    for plate in plate_results.boxes.data.tolist():
        x1, y1, x2, y2, score, class_id = plate

        # Only process if it's a license plate class
        if class_id != 0:  # Ensure this is a license plate class (class_id = 0 for plates)
            continue

        # Expand crop by 10% for OCR stability
        x_pad = int((x2 - x1) * 0.1)
        y_pad = int((y2 - y1) * 0.1)
        x1c = max(int(x1 - x_pad), 0)
        y1c = max(int(y1 - y_pad), 0)
        x2c = min(int(x2 + x_pad), frame_resized.shape[1])
        y2c = min(int(y2 + y_pad), frame_resized.shape[0])

        plate_crop = frame_resized[y1c:y2c, x1c:x2c]
        if plate_crop.size == 0:
            continue

        # Resize crop for better OCR
        plate_crop = cv2.resize(plate_crop, (200, 60))

        # Preprocess for OCR
        plate_gray = cv2.cvtColor(plate_crop, cv2.COLOR_BGR2GRAY)
        plate_gray = cv2.GaussianBlur(plate_gray, (5, 5), 0)  # Gaussian blur for noise reduction
        plate_thresh = cv2.adaptiveThreshold(plate_gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                             cv2.THRESH_BINARY, 11, 2)

        # OCR
        plate_text = pytesseract.image_to_string(
            plate_thresh,
            config='--psm 8 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
        ).strip().upper()
        plate_text = ''.join(filter(str.isalnum, plate_text))
        if not plate_text:
            continue

        # Use centroid to track the same plate across frames
        centroid = get_centroid((x1c, y1c, x2c, y2c))
        tracked_plates[centroid] = plate_text
        ocr_history[centroid].append(plate_text)

        # Stabilize OCR: most frequent over last 10 frames
        stabilized_plate = max(set(ocr_history[centroid]), key=ocr_history[centroid].count)

        # Cooldown
        if stabilized_plate in recent_plates and current_time - recent_plates[stabilized_plate] < COOLDOWN:
            continue
        recent_plates[stabilized_plate] = current_time

        # Fuzzy DB check
        authorized, owner = check_plate_fuzzy(stabilized_plate)
        print(f"[INFO] Detected: {stabilized_plate} -> {'Access Granted' if authorized else 'Access Denied'}")

        # Draw rectangle and label
        color = (0, 255, 0) if authorized else (0, 0, 255)
        label = f"{stabilized_plate} - {'GRANTED' if authorized else 'DENIED'}"
        cv2.rectangle(frame_resized, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
        cv2.putText(frame_resized, label, (int(x1), int(y1)-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    # Show live feed
    cv2.imshow("Stable Plate Access Control", frame_resized)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
