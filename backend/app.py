from flask import Flask, request, jsonify
from flask_cors import CORS
import cv2
import numpy as np
import base64
from io import BytesIO
from PIL import Image

app=Flask(__name__)
CORS(app)  # Enable CORS for all routes

@app.route('/detect', methods=['POST'])
def detect():
    try:
        data=request.get_json()
        base64_image=data['image']

        if base64_image.startswith('data:image'):
            base64_image=base64_image.split(',')[1]

        image_data=base64.b64decode(base64_image)
        image=Image.open(BytesIO(image_data))   
        opencv_image=cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        detection = perform_detection(opencv_image)
        print('hello')
        return jsonify({'detection': detection})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
def perform_detection(image):
    return 'ok'

if __name__=='__main__':
    app.run(host='0.0.0.0', port=5000)