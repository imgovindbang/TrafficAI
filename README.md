🚦 AI-Based Smart Traffic Control System

Real-Time Traffic Optimization using YOLO + Raspberry Pi
📌 Overview

Traditional traffic signals operate on fixed timers, leading to unnecessary congestion and inefficient traffic flow.

This project introduces an AI-powered adaptive traffic control system that dynamically adjusts signal timings based on real-time vehicle density and pedestrian detection using YOLOv8 object detection.

Built on a Raspberry Pi, the system processes live camera input, makes intelligent decisions, and controls traffic signals via GPIO — all while providing a live web dashboard.

🎯 Key Features
🚗 Real-time vehicle detection (car, truck, bus, motorbike)
🚶 Pedestrian detection with interrupt handling
🧠 Dynamic signal control based on traffic density
⏱️ Adaptive green light timing (no fixed timers)
📊 Live traffic heatmap visualization
🌐 Web dashboard (live stream + analytics)
⚡ Optimized inference using multiprocessing


🧩 System Architecture
Camera (rpicam-vid)
        ↓
YOLOv8 Object Detection (Ultralytics)
        ↓
Traffic Analysis Engine
        ↓
Decision Logic (Dynamic Timing)
        ↓
GPIO Control (LED Signals)
        ↓
Flask Web Server (Dashboard + API)


🧠 Core Logic (How It Actually Works)
1. Traffic Density Calculation

Each detected object is assigned a weight:

Cars → 1.0
Motorbikes → 0.8
Trucks → 2.0
Buses → 2.5

👉 Traffic Score Formula:

Traffic Score = Σ (Vehicle Count × Weight)
2. Signal Decision Algorithm
The road with the highest traffic score gets priority
Green signal duration is proportional to traffic density
Minimum and maximum timing thresholds are applied
3. Pedestrian Handling
If a pedestrian is detected:
Current cycle is interrupted (if safe)
Pedestrian crossing phase is activated
4. Detection Persistence (TTL System)
Each detection is stored for 3 seconds
Prevents flickering signals due to missed frames
📸 Demo (Add Your Screenshots Here)


🗂️ Project Structure
├── ai_traffic.py       # Main backend (AI + Flask + GPIO)
├── index.html         # Dashboard UI
├── heatmap.html       # Heatmap visualization
├── index.css          # Styling
├── script.js          # Frontend logic
├── README.md          # Documentation



⚙️ Tech Stack
Python
OpenCV
YOLOv8 (Ultralytics)
Flask
NumPy
Raspberry Pi GPIO
HTML, CSS, JavaScript



🔌 Hardware Requirements
Raspberry Pi (Recommended: Pi 4)
Camera Module
LEDs (Red, Yellow, Green)
Jumper Wires

🔧 GPIO Configuration

Signal	GPIO Pin
🔴 RED	GPIO 17
🟡 YELLOW	GPIO 27
🟢 GREEN	GPIO 22


🛠️ Installation & Setup
1. Clone Repository
git clone https://github.com/imgovindbang/TrafficAI.git


2. Environment Setup

Tested on:

Raspberry Pi OS (64-bit)
Python 3.9+

Install dependencies:

pip install opencv-python numpy flask ultralytics
3. Run the System
sudo OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 python3 ai_traffic.py
🌐 Access Dashboard


Open in browser:

http://192.168.2.1:5000
📡 API Endpoints
🔹 Get Traffic State
GET /api/state

Sample Response:
{
  "active_signal": "north",
  "vehicle_count": 18,
  "traffic_score": 26.5,
  "pedestrian_detected": true,
  "green_time_remaining": 12
}

🔹 Other Endpoints
/ → Main dashboard
/stream → Live video feed
/heatmap → Heatmap image
/heatmap_page → Heatmap UI

⚡ Performance Metrics
~10–15 FPS on Raspberry Pi 4
~30% CPU reduction using thread limits
Stable detection with TTL smoothing
Real-time decision latency < 200 ms

🚧 Challenges Faced
Running YOLO efficiently on limited hardware
Reducing latency while maintaining accuracy
Handling inconsistent detections (false positives)
Synchronizing multiprocessing with GPIO control

🚀 Future Improvements
Multi-camera intersection support
Custom-trained model for Indian traffic conditions
Emergency vehicle detection (ambulance priority 🚑)
Edge TPU / GPU acceleration
Reinforcement learning for smarter signal optimization
Cloud-based monitoring dashboard

📌 Key Learning Outcomes
Real-time AI system design
Edge computing with Raspberry Pi
Computer vision optimization
Backend + hardware integration (Flask + GPIO)
System-level thinking (not just coding)
👨‍💻 Author

Govind Bang
