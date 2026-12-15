# Final Face Tracking Software

The final software lives directly in this folder:

- `Python/face_tracking.py` — YuNet-based single-face detection and smooth servo tracking.
- `Arduino/Face_Tracking.ino` — servo control, hold behavior, and smooth three-second-loss homing to `(90, 35)`.
- `models/face_detection_yunet_2023mar.onnx` — YuNet model from [OpenCV Zoo](https://github.com/opencv/opencv_zoo/tree/main/models/face_detection_yunet).
- `logs/` — per-run tracking CSV output.

## Setup and run

From the repository root, install dependencies:

```powershell
.\.venv\Scripts\python.exe -m pip install -r .\Software\Python\requirements.txt
```

Set `CAMERA_INDEX` and `COM_PORT` in `Python/face_tracking.py`. Upload `Arduino/Face_Tracking.ino` with Arduino IDE, close Serial Monitor/Plotter, then run:

```powershell
.\.venv\Scripts\python.exe .\Software\Python\face_tracking.py
```

Autofocus is enabled by default. Press `q` in the preview to exit.
