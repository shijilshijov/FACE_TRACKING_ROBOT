# Face Tracking Robot

This project uses OpenCV on a Windows PC to detect and track one face, then sends pan/tilt commands to an Arduino over USB serial. The Arduino drives two servos and the status LEDs.

## Software versions

- `Software/Version_2/` is the current version. It includes smoothed single-face tracking, three-second no-face homing to `(90, 35)`, CSV tracking logs, and a standalone servo diagnostic sketch.
- `Software/Version_1/` contains the pre-v2 tracker snapshot.
- `Software/Old_Version/` contains the original project sketches.
- `Software/Python/` and `Software/Arduino/` are retained legacy paths.

See [`Software/README.md`](Software/README.md) for the folder map and [`Software/Version_2/README.md`](Software/Version_2/README.md) for v2 setup and troubleshooting.

## Run Version 2

1. Install Python 3 and connect the Arduino and camera.
2. Close Arduino Serial Monitor/Plotter and other serial-port applications. The tracker requires exclusive access to the Arduino port.
3. Edit `CAMERA_INDEX` and `COM_PORT` near the top of `Software/Version_2/Python/face_tracking.py` to match your setup.
4. From the repository root, install Python packages:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install -r .\Software\Version_2\Python\requirements.txt
   ```

   Or create/activate a virtual environment and run `python -m pip install -r Software/Version_2/Python/requirements.txt`.

5. Upload `Software/Version_2/Arduino/Face_Tracking_v2/Face_Tracking_v2.ino` to the Arduino using Arduino IDE.
6. Start the tracker from the repository root:

   ```powershell
   .\.venv\Scripts\python.exe .\Software\Version_2\Python\face_tracking.py
   ```

7. Press `q` in the camera preview to stop.

The camera preview selects one target face, smooths its position, and sends its center error to the Arduino. When no face is detected for three seconds, the servos return smoothly to `(90, 35)`. If the Arduino cannot be opened, tracking stops with an error instead of running without servo control.

## Logs and servo diagnostics

Each v2 run writes a CSV log to `Software/Version_2/logs/`. It records detections, raw and smoothed target positions, errors, detection/loop timing, FPS, face-loss duration, homing state, and serial write status. Use the log to diagnose jitter or missed detections.

If the servos do not move, close the Python app and upload `Software/Version_2/Arduino/Servo_Diagnostic/Servo_Diagnostic.ino`. It moves each servo a small amount around its home position. Check signal pins 5 and 6, external servo power, and common ground if a servo does not respond.

## Hardware and dependencies

- Arduino with the standard `Servo` library.
- Camera accessible to OpenCV. Defaults: camera index `1`, capture resolution `640x480`.
- Arduino serial connection at `115200` baud. Defaults: `COM3`, servo pins `5` and `6`, RGB LED pins `9`, `11`, and `10`.
- Python dependencies are listed in `Software/Version_2/Python/requirements.txt` (`opencv-python`, `numpy`, and `pyserial`).

The camera orientation and mirror defaults are configurable in the Python script. Servo travel limits and gains are defined near the top of the Arduino sketch and may require adjustment for the physical mechanism.

## Credits

Project developed by SHIJIL SHIJO with Karthik N Nair, Irfan S, Saheel Siraj, and Shijil Shijo, KMEA Engineering College, Ernakulam (KTU, Robotics and Automation Engineering).
