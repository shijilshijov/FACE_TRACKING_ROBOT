# Face Tracking Robot — Final Software

OpenCV YuNet detects one face on the Windows PC. The Python tracker sends the target position to the Arduino pan/tilt mount. If the face is absent for three seconds, the Arduino smoothly returns to `(90, 35)`.

The final code and setup instructions are in [`Software/README.md`](Software/README.md). There are no separate version folders.

## Quick start

1. Install dependencies from the repository root:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r .\Software\Python\requirements.txt
   ```

2. Set `CAMERA_INDEX` and `COM_PORT` in `Software/Python/face_tracking.py`.
3. Upload `Software/Arduino/Face_Tracking.ino` to the Arduino. Close Arduino Serial Monitor/Plotter before running Python; the tracker needs exclusive access to the serial port.
4. Run:

   ```powershell
   .\.venv\Scripts\python.exe .\Software\Python\face_tracking.py
   ```

Press `q` in the preview to exit. YuNet’s model is included at `Software/models/face_detection_yunet_2023mar.onnx`. Each run writes a CSV to `Software/logs/`.

## Hardware

- Arduino with the standard `Servo` library
- Camera supported by OpenCV; default index `1`, resolution `640x480`, autofocus enabled
- Serial baud `115200`; default port `COM3`
- X/Y servos on pins `5` and `6`; RGB LED on pins `9`, `11`, and `10`
- Provide suitable external servo power and connect the supply ground to Arduino ground

## Credits

Project developed by SHIJIL SHIJO with Karthik N Nair, Irfan S, Saheel Siraj, and Shijil Shijo, KMEA Engineering College, Ernakulam (KTU, Robotics and Automation Engineering).
