import cv2
import easyocr
import re
import asyncio
import base64
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

# ---------------- CONFIG ----------------
reader = easyocr.Reader(['en'], gpu=False)  # CPU only

# Simulated database
id_database = {
    "22102101": {"per":"yes","name": "Mohit Kanyal", "Depat": "COMPUTER ENGINEERING","role":"Staff"},
    "22102146": {"per":"yes","name": "AASHISH GUPTA", "Depat": "COMPUTER ENGINEERING","role":"Student"},
    "22102133": {"per":"yes","name": "Sairaj", "Depat": "COMP","role":"Student"},
}

# Crop coordinates for OCR region
x1, y1, x2, y2 = 100, 100, 500, 300

# Cached OCR result
last_id = {"id": None, "info": None}
last_frame_b64 = None

# ---------------- FASTAPI APP ----------------
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------- HELPERS ----------------
def clean_id(texts):
    for t in texts:
        t_clean = re.sub(r'[^A-Z0-9]', '', t.upper())
        if len(t_clean) > 4:
            return t_clean
    return None

# ---------------- LIFESPAN ----------------
@asynccontextmanager
async def lifespan(app: FastAPI):
    global last_frame_b64, last_id
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise RuntimeError("Cannot open webcam")
    app.state.cap = cap

    async def ocr_loop():
        global last_frame_b64, last_id
        frame_count = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                await asyncio.sleep(0.05)
                continue

            frame_count += 1
            # Optional: skip every other frame to reduce CPU usage
            if frame_count % 2 != 0:
                await asyncio.sleep(0.05)
                continue

            # Crop and OCR
            id_crop = frame[y1:y2, x1:x2]
            ocr_result = reader.readtext(id_crop, detail=0)
            extracted_id = clean_id(ocr_result)

            if extracted_id:
                last_id = {
                    "id": extracted_id,
                    "info": id_database.get(
                        extracted_id,
                        {"per":"No","name":"Unknown","Depat":"Unknown","role":"Unknown"}
                    )
                }
            else:
                last_id = {"id": None, "info": None}

            # Encode frame for frontend (optional)
            _, buffer = cv2.imencode('.jpg', frame)
            last_frame_b64 = base64.b64encode(buffer).decode('utf-8')

            await asyncio.sleep(0.05)  # ~20 FPS on CPU

    app.state.ocr_task = asyncio.create_task(ocr_loop())
    yield
    app.state.ocr_task.cancel()
    cap.release()

app.router.lifespan_context = lifespan

# ---------------- ROUTES ----------------
@app.get("/id-scan")
async def id_scan():
    return JSONResponse(last_id)

@app.get("/video-stream")
async def video_stream():
    if last_frame_b64:
        return {"frame": last_frame_b64}
    return {"frame": None}
