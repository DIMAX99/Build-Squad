import cv2
import easyocr
import sqlite3
import os
import time
from collections import deque, defaultdict
from fuzzywuzzy import process
from ultralytics import YOLO
import re

# ----------------- Setup OCR -----------------
reader = easyocr.Reader(['en'], gpu=False)  # CPU only

# ----------------- Setup Database -----------------
DB_PATH = os.path.join(os.path.dirname(__file__), "plates.db")

if not os.path.exists(DB_PATH):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS authorized (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plate TEXT UNIQUE,
                    owner_name TEXT)""")
    sample_plates = [("HR26DK8337", "Alice"), ("HR26DQ5551", "Bob"), ("MH20EF9876", "Charlie")]
    for plate, owner in sample_plates:
        c.execute("INSERT OR IGNORE INTO authorized (plate, owner_name) VALUES (?, ?)", (plate, owner))
    conn.commit()
    conn.close()
    print("[INFO] Database created with sample plates.")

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

# ----------------- Stabilization -----------------
ocr_history = defaultdict(lambda: deque(maxlen=10))
recent_plates = {}
COOLDOWN = 1  # seconds between repeated detections

def get_stabilized_text(history):
    from collections import Counter
    counts = Counter(history)
    if counts:
        plate, freq = counts.most_common(1)[0]
        if freq >= 2:
            return plate
    return None

# ----------------- Load YOLO Model -----------------
plate_model = YOLO("license_plate_detector.pt")  

# ----------------- Start Webcam -----------------
cap = cv2.VideoCapture(0)
print("[INFO] Starting webcam. Press 'q' to quit.")

while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame_resized = cv2.resize(frame, (640, 480))
    current_time = time.time()

    results = plate_model(frame_resized)[0]

    for box in results.boxes.data.tolist():
        x1, y1, x2, y2, score, class_id = box
        x1c, y1c = max(int(x1), 0), max(int(y1), 0)
        x2c, y2c = min(int(x2), frame_resized.shape[1]), min(int(y2), frame_resized.shape[0])
        
       
        cv2.rectangle(frame_resized, (x1c, y1c), (x2c, y2c), (255, 0, 0), 2)

        
        plate_crop = frame_resized[y1c:y2c, x1c:x2c]
        if plate_crop.size == 0:
            continue
        plate_crop = cv2.resize(plate_crop, (200, 60))

        # EasyOCR
        ocr_results = reader.readtext(plate_crop, detail=0)
        if not ocr_results:
            continue

        plate_text = ''.join(ocr_results).upper()
        plate_text = re.sub(r'[^A-Z0-9]', '', plate_text)
        if not plate_text:
            continue

        # Stabilize OCR
        ocr_history[plate_text].append(plate_text)
        stabilized_plate = get_stabilized_text(ocr_history[plate_text])
        if not stabilized_plate:
            stabilized_plate = plate_text  # fallback for first detection

        # Cooldown to avoid repeated prints
        if stabilized_plate in recent_plates and current_time - recent_plates[stabilized_plate] < COOLDOWN:
            continue
        recent_plates[stabilized_plate] = current_time

        # Check DB
        authorized, owner = check_plate_fuzzy(stabilized_plate)
        label = f"{stabilized_plate} - {'GRANTED' if authorized else 'DENIED'}"
        color = (0, 255, 0) if authorized else (0, 0, 255)
        print(f"[INFO] Detected: {stabilized_plate} -> {'Access Granted' if authorized else 'Access Denied'}")

        # Draw OCR label on frame
        cv2.putText(frame_resized, label, (x1c, y1c-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

    cv2.imshow("YOLO + EasyOCR CPU Plate Access Control", frame_resized)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
