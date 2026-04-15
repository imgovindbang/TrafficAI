#!/usr/bin/env python3
"""
ai_server2.py

Traffic light controller with separate-process YOLO inference, OMP/BLAS thread limits,
imgsz control, GPIO worker, and Flask server.

Run with:
    sudo OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 ai_server2.py
"""
# ---- Limit BLAS/OMP threads early (important to set before importing heavy libs) ----
import os
os.environ["OMP_NUM_THREADS"] = os.environ.get("OMP_NUM_THREADS", "1")
os.environ["OPENBLAS_NUM_THREADS"] = os.environ.get("OPENBLAS_NUM_THREADS", "1")
os.environ["MKL_NUM_THREADS"] = os.environ.get("MKL_NUM_THREADS", "1")
os.environ["VECLIB_MAXIMUM_THREADS"] = os.environ.get("VECLIB_MAXIMUM_THREADS", "1")
os.environ["NUMEXPR_NUM_THREADS"] = os.environ.get("NUMEXPR_NUM_THREADS", "1")

# ---- Standard imports ----
import multiprocessing as mp
import threading
import time
import cv2
import numpy as np
import RPi.GPIO as GPIO
import subprocess
import queue
import statistics
import logging
from flask import Flask, Response, render_template, jsonify

# Importing ultralytics later inside inference process is OK, but importing here too is fine
from ultralytics import YOLO

# ---------------- CONFIG ----------------
MODEL_PATH = "yolov8n.pt"
MJPEG_READ_CHUNK = 8192

# Inference tuning
INFER_TARGET_WIDTH = 224   # try 224 (smaller -> faster). adjust to taste: 320/256/224
YOLO_CONF = 0.25

# Rate-limiting: how often main process sends frames for inference
YOLO_INTERVAL = 1.0    # seconds between sending frames to inference
FRAME_INTERVAL = 0.2   # seconds between updating MJPEG frame (UI responsiveness)

# Queue sizes
IN_Q_MAX = 2   # small input queue to avoid stale frames
OUT_Q_MAX = 4

# Allowed detection classes
ALLOWED_CLASSES = ["person", "pedestrian", "car", "truck", "bus", "motorbike"]

# Traffic-light timing parameters
G_DEFAULT = 15
G_EXTEND = 10
PED_CROSS_TIME = 15
ZERO_TRAFFIC_IDLE = 5

# GPIO (BCM)
RED_PIN = 17
YELLOW_PIN = 27
GREEN_PIN = 22

# Detection persistence / metrics
DETECTION_TTL = 3.0            # seconds to keep drawing a detection after last seen
LAST_LATENCY = 0.0             # updated by producer loop when a detection result arrives
last_latency_lock = threading.Lock()

# store persistent detections keyed by a simple incremental id, protected by lock
persistent_dets = {}           # {det_id: {"detections": [...], "expiry": float}}
persistent_lock = threading.Lock()
next_det_id = 0

# ---------------- Logging ----------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("ai_server2")

# Flask app
app = Flask(__name__)

# Shared state in main process
latest_frame = None
latest_frame_lock = threading.Lock()
heatmap_grid = np.zeros((12, 16), dtype=float)
heatmap_lock = threading.Lock()

# Thread-safe UI state for HTML
current_phase = "RED"
current_countdown = 0
current_pedestrian = False
current_phase_lock = threading.Lock()

# ---------------- Utility / camera stream ----------------
def np_frombuffer(b):
    return np.frombuffer(b, dtype=np.uint8)

def start_camera_stream():
    """Start rpicam-vid MJPEG streaming process. Adjust width/height here if needed."""
    cmd = [
        "rpicam-vid",
        "--width", "640", "--height", "480",
        "--codec", "mjpeg", "--inline", "--nopreview", "-t", "0", "-o", "-"
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
    time.sleep(0.2)
    if proc.poll() is not None:
        stderr = proc.stderr.read() if proc.stderr is not None else b""
        raise RuntimeError(f"rpicam-vid exited immediately. stderr={stderr!r}")
    return proc

def extract_jpeg_frame(stream_proc):
    """Extract a single JPEG frame from rpicam-vid stdout (MJPEG)."""
    if stream_proc.stdout is None:
        raise RuntimeError("Stream process has no stdout pipe")
    buffer = bytearray()
    while True:
        chunk = stream_proc.stdout.read(MJPEG_READ_CHUNK)
        if not chunk:
            time.sleep(0.01)
            continue
        buffer.extend(chunk)
        start_idx = buffer.find(b'\xff\xd8')
        if start_idx == -1:
            if len(buffer) > 2 * MJPEG_READ_CHUNK:
                buffer = buffer[-MJPEG_READ_CHUNK:]
            continue
        end_idx = buffer.find(b'\xff\xd9', start_idx + 2)
        if end_idx == -1:
            if start_idx > 0:
                buffer = buffer[start_idx:]
            continue
        jpeg_bytes = bytes(buffer[start_idx:end_idx + 2])
        buffer = buffer[end_idx + 2:]
        return jpeg_bytes

# ---------------- Traffic controller ----------------
class TrafficController:
    def __init__(self):
        self.phase = "RED"
        self.green_countdown = G_DEFAULT
        self.pedestrian = False
        self.last_zero_traffic = time.time()
        self.yellow_countdown = 0
        self.ped_interrupt = False

    def update(self, vehicle_count, ped_detected):
        # Pedestrian interrupt
        if ped_detected and not self.ped_interrupt:
            self.ped_interrupt = True
            self.phase = "YELLOW"
            self.yellow_countdown = 5
            return

        if self.ped_interrupt:
            if self.phase == "YELLOW":
                self.yellow_countdown -= FRAME_INTERVAL
                if self.yellow_countdown <= 0:
                    self.phase = "RED"
                    self.green_countdown = PED_CROSS_TIME
                    self.pedestrian = True
            elif self.phase == "RED":
                self.green_countdown -= FRAME_INTERVAL
                if self.green_countdown <= 0:
                    self.phase = "GREEN"
                    self.green_countdown = G_DEFAULT + G_EXTEND
                    self.pedestrian = False
                    self.ped_interrupt = False
            return

        # Zero-traffic extension
        if vehicle_count == 0 and self.phase == "GREEN":
            if time.time() - self.last_zero_traffic > ZERO_TRAFFIC_IDLE:
                self.green_countdown += G_EXTEND
                self.last_zero_traffic = time.time()

        if self.phase == "GREEN":
            self.green_countdown -= FRAME_INTERVAL
            if self.green_countdown <= 0:
                self.phase = "RED"
                self.green_countdown = 0
        else:
            # alternate behavior: if currently RED or YELLOW and not pedestrian flow then go GREEN
            self.phase = "GREEN"
            self.green_countdown = G_DEFAULT

# ---------------- GPIO worker ----------------
GPIO.setmode(GPIO.BCM)
GPIO.setwarnings(False)
GPIO.setup(RED_PIN, GPIO.OUT, initial=GPIO.LOW)
GPIO.setup(YELLOW_PIN, GPIO.OUT, initial=GPIO.LOW)
GPIO.setup(GREEN_PIN, GPIO.OUT, initial=GPIO.LOW)

gpio_cmd_queue = queue.Queue(maxsize=10)

def gpio_apply_phase(phase):
    """Apply GPIO outputs for a given phase. Assume active-high wiring."""
    if phase == "RED":
        GPIO.output(RED_PIN, GPIO.HIGH)
        GPIO.output(YELLOW_PIN, GPIO.LOW)
        GPIO.output(GREEN_PIN, GPIO.LOW)
    elif phase == "YELLOW":
        GPIO.output(RED_PIN, GPIO.LOW)
        GPIO.output(YELLOW_PIN, GPIO.HIGH)
        GPIO.output(GREEN_PIN, GPIO.LOW)
    elif phase == "GREEN":
        GPIO.output(RED_PIN, GPIO.LOW)
        GPIO.output(YELLOW_PIN, GPIO.LOW)
        GPIO.output(GREEN_PIN, GPIO.HIGH)

def gpio_worker(stop_event):
    """
    Dedicated worker: applies GPIO commands but deduplicates writes so
    we only toggle pins when phase changes. This reduces flicker and
    prevents racey / repeated writes.
    """
    logger.info("GPIO worker started (dedup writes)")
    last_phase = None
    while not stop_event.is_set():
        try:
            cmd = gpio_cmd_queue.get(timeout=0.2)
        except queue.Empty:
            continue
        phase = cmd.get("phase")
        if phase is None:
            continue
        # Only apply if different from last applied phase
        if phase != last_phase:
            try:
                gpio_apply_phase(phase)
                logger.info(f"GPIO APPLY -> {phase}")
            except Exception:
                logger.exception("Failed to apply GPIO phase")
            last_phase = phase
        time.sleep(0.01)

# ---------------- Inference process ----------------
def inference_process(in_q: mp.Queue, out_q: mp.Queue, model_path: str, conf: float, infer_imgsz: int):
    """
    Child process: loads YOLO and runs inference.
    Receives: (frame_id:int, jpeg_bytes:bytes, orig_w:int, orig_h:int)
    Sends: (frame_id:int, detections:list of (label,conf,x1,y1,x2,y2))
    """
    # ensure the child process has limited thread env too
    os.environ["OMP_NUM_THREADS"] = os.environ.get("OMP_NUM_THREADS", "1")
    os.environ["OPENBLAS_NUM_THREADS"] = os.environ.get("OPENBLAS_NUM_THREADS", "1")
    os.environ["MKL_NUM_THREADS"] = os.environ.get("MKL_NUM_THREADS", "1")
    os.environ["VECLIB_MAXIMUM_THREADS"] = os.environ.get("VECLIB_MAXIMUM_THREADS", "1")
    os.environ["NUMEXPR_NUM_THREADS"] = os.environ.get("NUMEXPR_NUM_THREADS", "1")

    # import inside process to ensure proper initialization in child
    from ultralytics import YOLO as _YOLO
    local_logger = logging.getLogger("inference_proc")
    local_logger.setLevel(logging.INFO)
    local_logger.info(f"Loading model {model_path} (imgsz={infer_imgsz}) ...")
    model = _YOLO(model_path)
    local_logger.info("Model loaded in inference process")

    try:
        while True:
            try:
                item = in_q.get()
            except (EOFError, KeyboardInterrupt):
                break
            if item is None:
                local_logger.info("Received shutdown sentinel; exiting inference process")
                break
            frame_id, jpeg_bytes, orig_w, orig_h = item
            # decode small jpeg into BGR
            nparr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
            small_img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if small_img is None:
                try:
                    out_q.put_nowait((frame_id, []))
                except Exception:
                    pass
                continue

            # Run inference with imgsz to control internal sizing
            try:
                results = model(small_img, conf=conf, imgsz=infer_imgsz)
            except Exception as e:
                local_logger.exception(f"Inference exception for frame {frame_id}: {e}")
                try:
                    out_q.put_nowait((frame_id, []))
                except Exception:
                    pass
                continue

            detections = []
            for r in results:
                boxes = getattr(r, "boxes", None)
                if boxes is None:
                    continue
                xyxys = getattr(boxes, "xyxy", None)
                confs = getattr(boxes, "conf", None)
                clss = getattr(boxes, "cls", None)
                if xyxys is not None:
                    xyxys_arr = xyxys.cpu().numpy() if hasattr(xyxys, "cpu") else xyxys
                    for i, coords in enumerate(xyxys_arr):
                        cls_id = int(clss[i]) if clss is not None else -1
                        label = model.names[cls_id] if (cls_id in model.names) else "?"
                        confv = float(confs[i]) if confs is not None else 0.0
                        # coords are in small_img scale; compute scale factors to orig using orig_w/orig_h
                        scale_x = orig_w / float(small_img.shape[1])
                        scale_y = orig_h / float(small_img.shape[0])
                        x1 = int(coords[0] * scale_x)
                        y1 = int(coords[1] * scale_y)
                        x2 = int(coords[2] * scale_x)
                        y2 = int(coords[3] * scale_y)
                        detections.append((label, confv, x1, y1, x2, y2))
            # send back results (non-blocking preferred)
            try:
                out_q.put_nowait((frame_id, detections))
            except Exception:
                # if output queue full, drop result
                pass
    except Exception:
        local_logger.exception("Inference process top-level exception")
    finally:
        local_logger.info("Inference process exiting")

# ---------------- Main producer loop ----------------
def producer_loop(in_q: mp.Queue, out_q: mp.Queue):
    global latest_frame, heatmap_grid, current_phase, current_countdown, current_pedestrian
    global LAST_LATENCY, next_det_id
    logger.info("Starting camera stream...")
    cam_proc = start_camera_stream()
    logger.info("Camera stream started.")
    controller = TrafficController()

    stop_event = threading.Event()
    gpio_thread = threading.Thread(target=gpio_worker, args=(stop_event,), daemon=True)
    gpio_thread.start()

    frame_id = 0
    last_yolo_send = 0.0
    loop_times = []
    enqueue_ts_map = {}

    try:
        while True:
            t_loop_start = time.time()
            jpeg_bytes = extract_jpeg_frame(cam_proc)
            nparr = np_frombuffer(jpeg_bytes)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            if img is None:
                time.sleep(0.01)
                continue

            h, w = img.shape[:2]
            now = time.time()

            # Decide whether to send a resized image to inference process (rate-limited)
            if (now - last_yolo_send) >= YOLO_INTERVAL:
                # prepare a resized image to send to inference (smaller payload)
                if w > INFER_TARGET_WIDTH:
                    scale = INFER_TARGET_WIDTH / float(w)
                    small = cv2.resize(img, (INFER_TARGET_WIDTH, int(h * scale)), interpolation=cv2.INTER_LINEAR)
                else:
                    small = img.copy()

                success, small_jpeg = cv2.imencode('.jpg', small, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
                if success:
                    try:
                        in_q.put_nowait((frame_id, small_jpeg.tobytes(), w, h))
                        enqueue_ts_map[frame_id] = time.time()
                        last_yolo_send = now
                    except mp.queues.Full:
                        # inference busy; drop this frame
                        pass
                frame_id += 1

            # Consume latest inference results (drain queue to get freshest)
            latest_detections = None
            try:
                while True:
                    res_frame_id, res_dets = out_q.get_nowait()
                    latest_detections = (res_frame_id, res_dets)
            except queue.Empty:
                pass
            except Exception:
                # mp.Queue may raise other exceptions in some envs
                try:
                    res_frame_id, res_dets = out_q.get_nowait()
                    latest_detections = (res_frame_id, res_dets)
                except Exception:
                    pass

            # If we got a new detection result, store it in persistent_dets with expiry
            if latest_detections is not None:
                res_id, dets = latest_detections
                # update latency metric if enqueue timestamp present
                enq_ts = enqueue_ts_map.pop(res_id, None)
                if enq_ts is not None:
                    latency = time.time() - enq_ts
                    with last_latency_lock:
                        LAST_LATENCY = latency
                    logger.info(f"FRAME_LATENCY id={res_id} latency={latency:.3f}s dets={len(dets)}")

                # only keep allowed classes and add to persistent store
                filtered = []
                for det in dets:
                    label, confv, x1, y1, x2, y2 = det
                    if label.lower() not in ALLOWED_CLASSES:
                        continue
                    filtered.append(det)

                if filtered:
                    with persistent_lock:
                        det_key = next_det_id
                        next_det_id += 1
                        persistent_dets[det_key] = {
                            "detections": filtered,
                            "expiry": time.time() + DETECTION_TTL
                        }

            # Before annotating, purge expired persistent_dets and draw all alive ones
            now_ts = time.time()
            to_delete = []
            combined_dets = []
            with persistent_lock:
                for k, v in list(persistent_dets.items()):
                    if v["expiry"] < now_ts:
                        to_delete.append(k)
                    else:
                        combined_dets.extend(v["detections"])
                for k in to_delete:
                    persistent_dets.pop(k, None)

            annotated = img.copy()
            vehicle_count = 0
            ped_detected = False

            # Draw combined detections (persisted)
            for det in combined_dets:
                label, confv, x1, y1, x2, y2 = det
                cv2.rectangle(annotated, (x1, y1), (x2, y2), (0, 255, 0), 2)
                cv2.putText(annotated, f"{label} {confv:.2f}", (x1, max(y1 - 8, 12)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
                if label.lower() in ["person", "pedestrian"]:
                    ped_detected = True
                else:
                    vehicle_count += 1
                try:
                    cx = int((x1 + x2) / 2 * 16 / w)
                    cy = int((y1 + y2) / 2 * 12 / h)
                    if 0 <= cy < heatmap_grid.shape[0] and 0 <= cx < heatmap_grid.shape[1]:
                        with heatmap_lock:
                            heatmap_grid[cy, cx] += 1.0
                except Exception:
                    pass

            # Update controller & queue GPIO command
            controller.update(vehicle_count, ped_detected)

            # Update global UI state (thread-safe)
            with current_phase_lock:
                current_phase = controller.phase
                current_countdown = int(controller.green_countdown)
                current_pedestrian = bool(controller.pedestrian)

            try:
                gpio_cmd_queue.put_nowait({"phase": controller.phase})
            except queue.Full:
                try:
                    _ = gpio_cmd_queue.get_nowait()
                    gpio_cmd_queue.put_nowait({"phase": controller.phase})
                except Exception:
                    pass

            # Lightweight overlay for countdown and pedestrian state
            cv2.putText(annotated, f"{int(controller.green_countdown)}s", (8, 22),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
            if controller.pedestrian:
                cv2.putText(annotated, "PEDESTRIAN CROSSING", (8, 46),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2)

            # Update latest frame for MJPEG stream
            with latest_frame_lock:
                latest_frame = cv2.imencode(".jpg", annotated)[1].tobytes()

            # Decay heatmap
            with heatmap_lock:
                heatmap_grid *= 0.95

            # Profiling
            loop_times.append(time.time() - t_loop_start)
            if len(loop_times) >= 30:
                logger.info(f"MAIN PROFILE last 30 loops total_mean={statistics.mean(loop_times):.3f}s")
                loop_times.clear()

            time.sleep(FRAME_INTERVAL)
    except Exception:
        logger.exception("producer_loop exception")
    finally:
        stop_event.set()
        try:
            cam_proc.terminate()
            cam_proc.wait(timeout=2)
        except Exception:
            pass
        try:
            GPIO.cleanup()
        except Exception:
            pass
        logger.info("Producer loop exiting and GPIO cleaned")

# ---------------- Flask routes ----------------
def gen_mjpeg():
    while True:
        frame = None
        with latest_frame_lock:
            if latest_frame is not None:
                frame = latest_frame
        if frame is None:
            time.sleep(0.05)
            continue
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')

@app.route("/")
def index():
    try:
        return render_template("index.html")
    except Exception:
        # lightweight fallback
        return ("<html><body>"
                "<h3>AI Traffic Server</h3>"
                "<img src='/stream' style='width:640px;height:auto;'>"
                "<p><a href='/heatmap_page'>Heatmap</a></p>"
                "</body></html>")

@app.route("/api/state")
def api_state():
    """Return current traffic light state + some metrics as JSON for the HTML UI."""
    with current_phase_lock:
        phase = current_phase
        countdown = current_countdown
        pedestrian = current_pedestrian
    with last_latency_lock:
        latency = float(LAST_LATENCY if LAST_LATENCY is not None else 0.0)
    with persistent_lock:
        active_dets = len(persistent_dets)
    return jsonify({
        "phase": phase,
        "countdown": countdown,
        "pedestrian": pedestrian,
        "detection_ttl": DETECTION_TTL,
        "active_persistent_detections": active_dets,
        "last_latency": round(latency, 3)
    })

@app.route("/heatmap_page")
def heatmap_page():
    try:
        return render_template("heatmap.html")
    except Exception:
        return ("<html><body>"
                "<h3>Heatmap</h3>"
                "<img src='/heatmap' style='width:640px;height:auto;'>"
                "<p><a href='/'>Back</a></p>"
                "</body></html>")

@app.route("/heatmap")
def heatmap_view():
    with heatmap_lock:
        grid = np.uint8(np.clip(heatmap_grid * 25.0, 0, 255))
    heatmap_img = cv2.applyColorMap(grid, cv2.COLORMAP_JET)
    heatmap_img = cv2.resize(heatmap_img, (640, 480), interpolation=cv2.INTER_NEAREST)
    heatmap_jpg = cv2.imencode(".jpg", heatmap_img)[1].tobytes()
    return Response(heatmap_jpg, mimetype='image/jpeg')

@app.route("/stream")
def stream():
    return Response(gen_mjpeg(), mimetype='multipart/x-mixed-replace; boundary=frame')

# ---------------- Main entry ----------------
if __name__ == "__main__":
    # Use fork on Linux to keep environment; adjust if needed on other systems
    try:
        mp.set_start_method('fork')
    except RuntimeError:
        pass

    in_q = mp.Queue(maxsize=IN_Q_MAX)
    out_q = mp.Queue(maxsize=OUT_Q_MAX)

    # Start inference process with configured imgsz
    infer_proc = mp.Process(target=inference_process, args=(in_q, out_q, MODEL_PATH, YOLO_CONF, INFER_TARGET_WIDTH), daemon=True)
    infer_proc.start()
    logger.info(f"Inference process started (pid={infer_proc.pid}), imgsz={INFER_TARGET_WIDTH}")

    # Start producer loop as a background thread
    producer_thread = threading.Thread(target=producer_loop, args=(in_q, out_q), daemon=True)
    producer_thread.start()

    logger.info("Starting Flask server on 0.0.0.0:5000 (debug disabled, reloader disabled)")
    try:
        app.run(host="0.0.0.0", port=5000, threaded=True, debug=False, use_reloader=False)
    except KeyboardInterrupt:
        logger.info("KeyboardInterrupt received, shutting down")
    finally:
        # Cleanly ask inference child to stop
        try:
            in_q.put_nowait(None)
        except Exception:
            pass
        infer_proc.join(timeout=2)
        if infer_proc.is_alive():
            infer_proc.terminate()
        logger.info("Inference process terminated; exiting main")
