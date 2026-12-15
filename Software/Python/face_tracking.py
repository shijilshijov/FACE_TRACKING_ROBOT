"""Single-target face tracking for the pan/tilt robot."""

from __future__ import annotations

import csv
import time
from datetime import datetime
from pathlib import Path

import cv2

try:
    import serial
except ImportError:
    serial = None


# Hardware and camera configuration
CAMERA_INDEX = 1
COM_PORT = "COM3"
BAUD_RATE = 115200
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
PROCESS_WIDTH = 400
ROTATE_CLOCKWISE = True
MIRROR_IMAGE = True
AUTOFOCUS_ENABLED = True
YUNET_SCORE_THRESHOLD = 0.55
YUNET_NMS_THRESHOLD = 0.30

# Tracking behavior
SMOOTHING_TIME_SECONDS = 0.12
DEAD_ZONE_PIXELS = 24
NO_FACE_HOME_SECONDS = 3.0
SERIAL_SEND_INTERVAL = 0.025
TARGET_REACQUIRE_SECONDS = 0.50

WINDOW_NAME = "Face Tracking Robot v2"
LOG_INTERVAL_SECONDS = 1.0
LOG_DIRECTORY = Path(__file__).resolve().parents[1] / "logs"
YUNET_MODEL_PATH = Path(__file__).resolve().parents[1] / "models" / "face_detection_yunet_2023mar.onnx"
LOG_FIELDS = (
    "timestamp", "frame", "state", "detections", "target_x", "target_y",
    "target_width", "target_height", "raw_center_x", "raw_center_y",
    "smooth_center_x", "smooth_center_y", "error_x", "error_y",
    "confidence", "detection_ms", "loop_ms", "fps", "face_loss_seconds", "home_sent",
    "serial_write_ok",
)


def connect_arduino():
    if serial is None:
        print("pyserial is unavailable; camera tracking will run without motors.")
        return None
    try:
        device = serial.Serial(COM_PORT, BAUD_RATE, timeout=0, write_timeout=0.1)
        time.sleep(2.0)  # Allow the Arduino to reset after opening its port.
        print(f"Arduino connected on {COM_PORT}")
        return device
    except (serial.SerialException, OSError) as exc:
        print(f"Arduino connection failed ({COM_PORT}): {exc}")
        print("Close Arduino Serial Monitor/Plotter and any other app using the board, then check COM_PORT.")
        return None


def send_line(device, message: str) -> bool:
    if device is None or not device.is_open:
        return False
    try:
        payload = (message + "\n").encode("ascii")
        return device.write(payload) == len(payload)
    except (serial.SerialException, OSError):
        return False


def choose_target(faces, previous_center, frame_diagonal):
    """Choose one face, keeping the current target when it remains nearby."""
    if len(faces) == 0:
        return None
    if previous_center is None:
        return max(faces, key=lambda box: box[2] * box[3])

    nearby = []
    for box in faces:
        cx = float(box[0] + box[2] / 2)
        cy = float(box[1] + box[3] / 2)
        distance = ((cx - previous_center[0]) ** 2 + (cy - previous_center[1]) ** 2) ** 0.5
        # Always retain the nearest candidate. A hard distance cutoff made
        # real detections disappear when the pan/tilt camera moved quickly.
        area = float(box[2] * box[3])
        nearby.append((distance / max(frame_diagonal, 1.0) - 0.015 * area / (frame_diagonal**2), box))
    return min(nearby, key=lambda item: item[0])[1]


def main() -> None:
    arduino = connect_arduino()
    if arduino is None:
        raise SystemExit("Tracking stopped: Arduino is required for servo movement.")

    camera = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
    if not camera.isOpened():
        camera.release()
        send_line(arduino, "LED:OFF")
        arduino.close()
        raise RuntimeError(f"Camera {CAMERA_INDEX} could not be opened")

    camera.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
    camera.set(cv2.CAP_PROP_FPS, 30)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    autofocus_set = camera.set(cv2.CAP_PROP_AUTOFOCUS, int(AUTOFOCUS_ENABLED))
    autofocus_value = camera.get(cv2.CAP_PROP_AUTOFOCUS)
    if AUTOFOCUS_ENABLED and (not autofocus_set or autofocus_value == 0):
        print("Warning: OpenCV could not confirm autofocus. Check the camera driver or manufacturer camera app.")
    elif AUTOFOCUS_ENABLED:
        print("Autofocus enabled")

    # Give the lens a moment to adjust after enabling autofocus.
    focus_warmup_end = time.monotonic() + 1.0
    while time.monotonic() < focus_warmup_end:
        camera.read()

    if not YUNET_MODEL_PATH.is_file() or YUNET_MODEL_PATH.stat().st_size < 1024:
        camera.release()
        arduino.close()
        raise RuntimeError(
            f"YuNet model is missing or incomplete: {YUNET_MODEL_PATH}. "
            "Download face_detection_yunet_2023mar.onnx from the OpenCV Zoo model page."
        )

    detector = cv2.FaceDetectorYN.create(
        str(YUNET_MODEL_PATH),
        "",
        (PROCESS_WIDTH, int(CAMERA_HEIGHT * PROCESS_WIDTH / CAMERA_WIDTH)),
        YUNET_SCORE_THRESHOLD,
        YUNET_NMS_THRESHOLD,
        5000,
        cv2.dnn.DNN_BACKEND_OPENCV,
        cv2.dnn.DNN_TARGET_CPU,
    )

    previous_center = None
    smooth_center = None
    last_face_seen = None
    home_sent = False
    had_target = False
    last_send = 0.0
    last_led = None
    fps = 0.0
    fps_started = time.monotonic()
    fps_frames = 0
    frame_index = 0
    last_log_flush = time.monotonic()
    LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
    log_path = LOG_DIRECTORY / f"tracking_{datetime.now():%Y%m%d_%H%M%S}.csv"
    log_file = log_path.open("w", newline="", encoding="utf-8")
    log_writer = csv.DictWriter(log_file, fieldnames=LOG_FIELDS)
    log_writer.writeheader()
    print(f"Tracking log: {log_path}")
    print("Arduino connected; move into view to begin tracking.")
    send_line(arduino, "LED:BLUE")

    try:
        while True:
            loop_started = time.monotonic()
            ok, frame = camera.read()
            if not ok:
                time.sleep(0.01)
                continue
            frame_index += 1
            if ROTATE_CLOCKWISE:
                frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
            if MIRROR_IMAGE:
                frame = cv2.flip(frame, 1)

            height, width = frame.shape[:2]
            center_x, center_y = width // 2, height // 2
            small = cv2.resize(frame, (PROCESS_WIDTH, max(1, round(height * PROCESS_WIDTH / width))), interpolation=cv2.INTER_AREA)
            detector.setInputSize((small.shape[1], small.shape[0]))
            detection_started = time.monotonic()
            _, small_faces = detector.detect(small)
            detection_ms = (time.monotonic() - detection_started) * 1000.0
            inv_scale_x = width / small.shape[1]
            inv_scale_y = height / small.shape[0]
            detections = []
            if small_faces is not None:
                detections = [
                    (
                        (round(face[0] * inv_scale_x), round(face[1] * inv_scale_y),
                         round(face[2] * inv_scale_x), round(face[3] * inv_scale_y)),
                        float(face[14]),
                    )
                    for face in small_faces
                ]
            faces = [box for box, _score in detections]

            now = time.monotonic()
            diagonal = (width * width + height * height) ** 0.5
            if last_face_seen is None or now - last_face_seen > TARGET_REACQUIRE_SECONDS:
                previous_center = None
                smooth_center = None
            target = choose_target(faces, previous_center, diagonal)
            row = {
                "timestamp": datetime.now().isoformat(timespec="milliseconds"),
                "frame": frame_index,
                "detections": len(faces),
                "target_x": "", "target_y": "", "target_width": "", "target_height": "",
                "raw_center_x": "", "raw_center_y": "",
                "smooth_center_x": "", "smooth_center_y": "",
                "error_x": "", "error_y": "",
                "confidence": "",
                "detection_ms": round(detection_ms, 2),
                "fps": round(fps, 2),
                "face_loss_seconds": 0.0,
                "home_sent": home_sent,
                "serial_write_ok": "",
            }
            if target is not None:
                x, y, box_w, box_h = target
                confidence = next((score for box, score in detections if box == target), 0.0)
                measured = (x + box_w / 2.0, y + box_h / 2.0)
                dt = max(0.001, now - last_face_seen) if last_face_seen is not None else 1 / 30
                alpha = dt / (SMOOTHING_TIME_SECONDS + dt)
                if smooth_center is None or last_face_seen is None:
                    smooth_center = measured
                else:
                    smooth_center = (
                        smooth_center[0] + alpha * (measured[0] - smooth_center[0]),
                        smooth_center[1] + alpha * (measured[1] - smooth_center[1]),
                    )
                previous_center = measured
                last_face_seen = now
                home_sent = False
                had_target = True
                error_x = round(smooth_center[0] - center_x)
                error_y = round(smooth_center[1] - center_y)
                if abs(error_x) < DEAD_ZONE_PIXELS:
                    error_x = 0
                if abs(error_y) < DEAD_ZONE_PIXELS:
                    error_y = 0
                if now - last_send >= SERIAL_SEND_INTERVAL:
                    row["serial_write_ok"] = send_line(arduino, f"{error_x},{error_y}")
                    last_send = now
                if last_led != "GREEN":
                    send_line(arduino, "LED:GREEN")
                    last_led = "GREEN"
                cv2.rectangle(frame, (x, y), (x + box_w, y + box_h), (0, 255, 0), 2)
                cv2.circle(frame, tuple(round(v) for v in smooth_center), 7, (0, 0, 255), -1)
                cv2.putText(frame, f"TRACKING ONE FACE  X:{error_x} Y:{error_y}", (16, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)
                row.update({
                    "state": "TRACKING",
                    "target_x": x, "target_y": y, "target_width": box_w, "target_height": box_h,
                    "raw_center_x": round(measured[0], 2), "raw_center_y": round(measured[1], 2),
                    "smooth_center_x": round(smooth_center[0], 2), "smooth_center_y": round(smooth_center[1], 2),
                    "error_x": error_x, "error_y": error_y,
                    "confidence": round(confidence, 4),
                    "home_sent": False,
                })
            else:
                if had_target:
                    send_line(arduino, "HOLD")
                    had_target = False
                if last_face_seen is None:
                    last_face_seen = now
                elapsed = now - last_face_seen
                if last_led != "RED":
                    send_line(arduino, "LED:RED")
                    last_led = "RED"
                if elapsed >= NO_FACE_HOME_SECONDS and not home_sent:
                    home_sent = send_line(arduino, "HOME")
                remaining = max(0.0, NO_FACE_HOME_SECONDS - elapsed)
                message = "RETURNING HOME: (90, 35)" if home_sent else f"NO FACE - HOME IN {remaining:.1f}s"
                cv2.putText(frame, message, (16, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 0, 255), 2)
                row.update({
                    "state": "HOMING" if home_sent else "NO_FACE",
                    "face_loss_seconds": round(elapsed, 3),
                    "home_sent": home_sent,
                })

            cv2.line(frame, (center_x, 0), (center_x, height), (255, 0, 0), 1)
            cv2.line(frame, (0, center_y), (width, center_y), (255, 0, 0), 1)
            fps_frames += 1
            elapsed_fps = now - fps_started
            if elapsed_fps >= 1.0:
                fps = fps_frames / elapsed_fps
                fps_frames = 0
                fps_started = now
            cv2.putText(frame, f"FPS: {fps:.1f}", (16, height - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            row["loop_ms"] = round((time.monotonic() - loop_started) * 1000.0, 2)
            log_writer.writerow(row)
            if time.monotonic() - last_log_flush >= LOG_INTERVAL_SECONDS:
                log_file.flush()
                last_log_flush = time.monotonic()
            cv2.imshow(WINDOW_NAME, frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        send_line(arduino, "LED:OFF")
        camera.release()
        cv2.destroyAllWindows()
        if arduino.is_open:
            arduino.close()
        log_file.flush()
        log_file.close()


if __name__ == "__main__":
    main()
