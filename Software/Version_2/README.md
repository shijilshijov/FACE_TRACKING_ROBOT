# Face Tracking Robot v2

This is a separate, self-contained version. The original project files remain untouched. The Python tracker requires the Arduino serial connection; it stops with an error if that connection cannot be opened, instead of silently running the camera without servo control.

## What changed

- Selects and tracks one face at a time. The largest face initializes the target; nearby detections keep the current target to reduce switching between people.
- Smooths face-center motion with time-based exponential smoothing, then applies a small pixel dead zone.
- Sends only the chosen face's X/Y error to the Arduino. When face detection is lost, it sends `HOLD` so stale errors cannot keep moving the servos.
- Sends `HOME` once after three continuous seconds without a detected face. The Arduino makes a 1.5 second smooth return to `(90, 35)`.
- Reduces detection work with a smaller grayscale frame; serial writes and LED changes are bounded.
- Keeps the existing pins, servo limits, baud rate, camera orientation, and camera index as configuration defaults.

## Setup

1. Install Python 3 and dependencies: `python -m pip install -r Python/requirements.txt`.
2. Edit `CAMERA_INDEX` and `COM_PORT` near the top of `Python/face_tracking.py` to match the machine.
3. In Arduino IDE, open `Arduino/Face_Tracking_v2/Face_Tracking_v2.ino` and upload it to the board.
4. Run `python Python/face_tracking.py`. Press `q` in the preview to exit.

Each run writes a CSV log under `Version_2/logs/` with per-frame detections, target and smoothed coordinates, tracking errors, detection and loop times, FPS, face-loss time, homing state, and serial write status. Let it run for about a minute with normal movement, then share the newest CSV if you want the tracking parameters tuned from observed jitter and missed detections.

The Python serial protocol is newline-delimited at 115200 baud: `x,y`, `HOLD`, `HOME`, and `LED:RED|GREEN|BLUE|OFF`. The Arduino accepts these commands and maintains the same servo pin mapping and travel limits as the existing sketches.

If the image is rotated or mirrored incorrectly for the installed camera, adjust `ROTATE_CLOCKWISE` and `MIRROR_IMAGE`. Servo gains and limits may need calibration for the specific mechanical assembly.

## If the servos do not move

Upload `Arduino/Servo_Diagnostic/Servo_Diagnostic.ino` temporarily with the Python app closed. It moves X around 90° and then Y around 35° in small steps, without camera or serial tracking. If either servo does not move in this test, check its signal wire (pins 5/6), a suitable external servo supply, and a shared ground between the supply and Arduino. If both move in the diagnostic but not in tracking, check the COM port and confirm that the tracker reports a successful Arduino connection.
