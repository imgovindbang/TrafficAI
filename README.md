# TrafficAI

TrafficAI is a Raspberry Pi prototype that uses YOLOv8 Nano to detect vehicles and pedestrians from a live camera feed. It controls a single set of red, yellow and green LEDs and serves an annotated video stream, a traffic heatmap and signal data through Flask.

This project is intended for bench demonstrations. It does not coordinate multiple roads or control real intersections.

## How it works

1. The Pi captures 640 × 480 video using `rpicam-vid`. OpenCV decodes the frames.
2. A separate process runs YOLOv8n on sampled frames, targeting one inference request per second.
3. The application retains detection results for three seconds to keep boxes visible between updates. It adds vehicle positions to a 16 × 12 heatmap.
4. The controller updates the LED signal based on vehicle presence and pedestrian detections.

The heatmap shows where vehicles appear frequently. A stationary vehicle can contribute more than once, so the heatmap does not measure unique vehicles.

## Signal behavior

| Condition | Controller action |
| --- | --- |
| Normal cycle | Starts green with a 15-second countdown. When green expires, red lasts one controller update before green resumes. |
| No vehicles detected during green | Adds 10 seconds if more than 5 seconds have passed since the idle timer started or was last reset. Extensions can repeat. |
| Pedestrian detected | Switches to yellow for 5 seconds, then red for a 15-second crossing period. Green resumes with 25 seconds. |

These are nominal durations. The software subtracts a fixed amount per update, so actual timing depends on processing speed. A person who stays in view can trigger another crossing.

## Hardware

- Raspberry Pi 4 running 64-bit Raspberry Pi OS
- Compatible camera module
- Red, yellow and green LEDs
- Three current-limiting resistors, breadboard and jumper wires

With the Pi powered off, connect each GPIO output through its own resistor to the LED anode. Connect the cathodes to a common ground.

| Signal | BCM GPIO | Physical pin |
| --- | ---: | ---: |
| Red | 17 | 11 |
| Yellow | 27 | 13 |
| Green | 22 | 15 |
| Ground | — | 6 |

## Installation

Run these commands on the Raspberry Pi. Confirm that the camera appears in the output of `rpicam-vid --list-cameras` before starting the server.

```bash
sudo apt update
sudo apt install -y git python3-venv python3-rpi.gpio rpicam-apps
rpicam-vid --list-cameras
```

Clone the repository and create a Python environment with access to the system GPIO package.

```bash
git clone https://github.com/imgovindbang/TrafficAI.git
cd TrafficAI
python3 -m venv --system-site-packages .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install ultralytics opencv-python numpy flask
```

If you downloaded the ZIP, extract it and open the `TrafficAI-main` directory instead of cloning. Start with the virtual environment command.

## Run

From the project directory, run the following commands.

```bash
source .venv/bin/activate
python ai_traffic.py
```

The first run may require internet access to download `yolov8n.pt`. For offline use, place the model file beside `ai_traffic.py` before starting.

Open [http://localhost:5000](http://localhost:5000) on the Pi. From another device on the same trusted network, use `http://<pi-ip>:5000`. Run `hostname -I` on the Pi to find its IP address. The server exposes the camera feed without authentication.

Press Ctrl+C in the terminal to stop the server.

## Web interface and API

| GET route | Output |
| --- | --- |
| `/` | Basic video page with a link to the heatmap |
| `/stream` | Annotated MJPEG stream |
| `/heatmap_page` | Heatmap viewer |
| `/heatmap` | Current heatmap as a JPEG image |
| `/api/state` | Signal phase, countdown, crossing status and detection diagnostics as JSON |

To check the controller from a second terminal, run the following command.

```bash
curl http://localhost:5000/api/state
```

The `pedestrian` field indicates an active crossing. The `active_persistent_detections` field counts retained batches of detections, so it can differ from the number of vehicles in view.

## Known limitations

- The custom dashboard is incomplete. Flask uses built-in fallback pages because the templates are missing from `templates/`. The root-level `index.html` does not load `index.css` or `script.js`, and the JavaScript contains syntax errors.
- During yellow, the API reports the green countdown. Use `phase` to identify the active LED.
- The vehicle filter accepts `motorbike`, while the standard YOLOv8n model uses `motorcycle`. Motorcycle detections may be skipped.
- The controller checks whether vehicles are present. It does not rank roads by weighted traffic density.

## Author

[Govind Bang](https://github.com/imgovindbang)

## License

[MIT License](LICENSE)
