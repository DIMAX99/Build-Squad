from ultralytics import YOLO
import cv2

import util
from sort.sort import *
from util import get_car, read_license_plate, write_csv


results = {}

mot_tracker = Sort()

# load models
coco_model = YOLO('yolov8n.pt')
license_plate_detector = YOLO('./models/license_plate_detector.pt')

# load video
cap = cv2.VideoCapture(0)


vehicles = [2, 3, 5, 7]

# read frames
frame_nmr = -1
ret = True
while ret:
    frame_nmr += 20
    ret, frame = cap.read()
    # if(frame_nmr % 10 != 0):  # Process every 10th frame (for ~3 fps if video is 30fps)
    #     continue
    if ret:
        # Resize frame for display (make it smaller)
        display_frame = cv2.resize(frame, (640, 480))  # Resize to 640x480 for display
        
        # Display the resized frame
        cv2.imshow('Video License Plate Detection', display_frame)
        
        # Process frame (use original full-size frame for better detection accuracy)
        results[frame_nmr] = {}
        # detect vehicles
        detections = coco_model(frame)[0]
        detections_ = []
        for detection in detections.boxes.data.tolist():
            x1, y1, x2, y2, score, class_id = detection
            if int(class_id) in vehicles:
                detections_.append([x1, y1, x2, y2, score])
        # track vehicles
        # Check if we have valid detections before updating tracker
        if len(detections_) > 0:
            track_ids = mot_tracker.update(np.asarray(detections_))
        else:
            track_ids = np.empty((0, 5))  # Empty array with correct shape

        # detect license plates
        license_plates = license_plate_detector(frame)[0]
        # print(license_plates.boxes.data.tolist())
        for license_plate in license_plates.boxes.data.tolist():
            x1, y1, x2, y2, score, class_id = license_plate

            # assign license plate to car
            xcar1, ycar1, xcar2, ycar2, car_id = get_car(license_plate, track_ids)
            print(car_id, score)
            if car_id != -1:
                # crop license plate
                license_plate_crop = frame[int(y1):int(y2), int(x1): int(x2), :]
                print(f"Crop coordinates: ({x1}, {y1}, {x2}, {y2})")
                # process license plate
                license_plate_crop_gray = cv2.cvtColor(license_plate_crop, cv2.COLOR_BGR2GRAY)
                _, license_plate_crop_thresh = cv2.threshold(license_plate_crop_gray, 64, 255, cv2.THRESH_BINARY_INV)
                print(f"Threshold image shape: {license_plate_crop_thresh.shape}")
                cv2.imwrite(f'debug_crop_{frame_nmr}.jpg', license_plate_crop_thresh)  # Save for inspection
                # read license plate number
                license_plate_text, license_plate_text_score = read_license_plate(license_plate_crop_thresh)
                print(f"OCR returned: text='{license_plate_text}', score={license_plate_text_score}")
                if license_plate_text is not None:
                    results[frame_nmr][car_id] = {'car': {'bbox': [xcar1, ycar1, xcar2, ycar2]},
                                                  'license_plate': {'bbox': [x1, y1, x2, y2],
                                                                    'text': license_plate_text,
                                                                    'bbox_score': score,
                                                                    'text_score': license_plate_text_score}}
        
        # Control frame display speed and allow exit
        key = cv2.waitKey(1) & 0xFF
        if key == ord('q'):
            ret = False
            print("Exiting...")
            break

# Cleanup
cap.release()
cv2.destroyAllWindows()
print(results)
# write results
write_csv(results, 'test.csv')