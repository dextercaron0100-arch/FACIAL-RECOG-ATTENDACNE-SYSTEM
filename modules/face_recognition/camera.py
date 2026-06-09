"""Thread-safe camera stream with MJPEG output."""
import threading
import time
from typing import Optional

import cv2

import logging

logger = logging.getLogger(__name__)


class CameraStream:
    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cap: Optional[cv2.VideoCapture] = None
        self.frame = None
        self.is_running = False
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

    def start(self):
        if self.is_running:
            return self
        self.cap = cv2.VideoCapture(self.camera_index)
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot open camera {self.camera_index}")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        self.is_running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()
        logger.info("Camera %d started", self.camera_index)
        return self

    def stop(self):
        self.is_running = False
        if self._thread:
            self._thread.join(timeout=3)
        if self.cap:
            self.cap.release()
        logger.info("Camera %d stopped", self.camera_index)

    def _capture_loop(self):
        while self.is_running:
            ret, frame = self.cap.read()
            if ret:
                with self._lock:
                    self.frame = frame
            else:
                logger.warning("Camera %d: failed to read frame", self.camera_index)
                time.sleep(0.05)

    def get_frame(self):
        with self._lock:
            return self.frame.copy() if self.frame is not None else None

    def generate_mjpeg(self):
        """Yield MJPEG frames for StreamingResponse."""
        while self.is_running:
            frame = self.get_frame()
            if frame is not None:
                ret, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
                if ret:
                    yield (
                        b"--frame\r\n"
                        b"Content-Type: image/jpeg\r\n\r\n" + buf.tobytes() + b"\r\n"
                    )
            time.sleep(0.033)  # ~30 fps


_cameras: dict[int, CameraStream] = {}


def get_camera(index: int = 0) -> CameraStream:
    if index not in _cameras:
        _cameras[index] = CameraStream(index)
    return _cameras[index]
