#python -m uvicorn backend.server:app --host 0.0.0.0 --port 8000 --reload
#http://localhost:8000/
import sys
import os
import time
from collections import deque
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Add backend directory to path for clean package resolution
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Actuator Driver Imports
from actuators.mock_led import MockLED
from actuators.mock_buzzer import MockBuzzer
from actuators.mock_piezo import MockPiezoAtomizer

app = FastAPI(title="CleanWave Monitoring System")

# Global Driver Instances
led = MockLED()
buzzer = MockBuzzer()
atomizer = MockPiezoAtomizer()

# Enable CORS for local UI communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-Memory Rolling Buffers for Web UI Graphs (Max 10 items)
MAX_BUFFER_SIZE = 10
telemetry_buffers = {
    "temperature": deque(maxlen=MAX_BUFFER_SIZE),
    "turbidity": deque(maxlen=MAX_BUFFER_SIZE),
    "light": deque(maxlen=MAX_BUFFER_SIZE),
}

# Baseline seed values
latest_esp32_data = {
    "temperature": 25.0,
    "light": 35.0,
    "turbidity": 5.0
}

class ESP32Telemetry(BaseModel):
    temperature: float
    light: float
    turbidity: float

class AtomizerToggle(BaseModel):
    active: bool

def calculate_ari(temp: float, light: float, turb: float) -> dict:
    """Calculates composite Algae Growth Risk Index (0.0 - 10.0 scale)."""
    # Temperature Score (Scaled 15°C -> 30°C)
    s_temp = max(0.0, min(10.0, ((temp - 15.0) / 15.0) * 10.0))
    
    # Light Score (Scaled 0% -> 100%)
    s_light = max(0.0, min(10.0, light / 10.0))
    
    # Turbidity Score (Detection Model: Murky water indicates high algae density)
    if turb <= 5.0:
        s_turb = 2.0
    elif turb >= 50.0:
        s_turb = 10.0
    else:
        s_turb = 2.0 + (((turb - 5.0) / 45.0) * 8.0)

    score = round((0.45 * s_temp) + (0.35 * s_light) + (0.20 * s_turb), 2)
    
    if score >= 7.0:
        level = "High Risk"
    elif score >= 4.0:
        level = "Moderate Risk"
    else:
        level = "Low Risk"

    return {"score": score, "level": level}

@app.get("/")
def serve_dashboard():
    """Serves the main index.html web dashboard."""
    current_dir = os.path.dirname(os.path.abspath(__file__))
    html_path = os.path.join(current_dir, "..", "index.html")
    return FileResponse(html_path)

@app.post("/api/telemetry")
def receive_telemetry(data: ESP32Telemetry):
    """Endpoint for ESP32 hardware to POST real-time sensor readings."""
    timestamp_str = time.strftime("%H:%M:%S")

    # Update latest raw values
    latest_esp32_data["temperature"] = data.temperature
    latest_esp32_data["light"] = data.light
    latest_esp32_data["turbidity"] = data.turbidity

    # Push to historical buffers for frontend chart rendering
    telemetry_buffers["temperature"].append({"value": data.temperature, "timestamp": timestamp_str})
    telemetry_buffers["light"].append({"value": data.light, "timestamp": timestamp_str})
    telemetry_buffers["turbidity"].append({"value": data.turbidity, "timestamp": timestamp_str})

    # Calculate risk and evaluate physical driver states
    ari_data = calculate_ari(data.temperature, data.light, data.turbidity)
    ari_score = ari_data.get("score", 0.0)
    ari_level = ari_data.get("level", "Low Risk")

    # Evaluate actuators against calculated ARI level & score
    led.evaluate_ari(ari_level)
    buzzer.evaluate_ari(ari_level)
    buzzer.is_active = ari_level in ["Moderate Risk", "High Risk"]
    #atomizer.evaluate_ari(ari_score, ari_level)
    atomizer_state = False

    print(f"[ESP32 INGEST] Temp: {data.temperature}°C | Light: {data.light}% | Turb: {data.turbidity} NTU")
    print(f"[EVALUATION] ARI: {ari_score} ({ari_level}) | LED: {led.is_active} | Buzzer: {buzzer.is_active} | Atomizer: {atomizer.is_active}")

    # Return dynamic actuator states directly to ESP32 payload
    return {
        "status": "received",
        "actuators": {
            "led": led.is_active,
            "buzzer": buzzer.is_active,
            "atomizer": atomizer.is_active
        }
    }

@app.get("/api/dashboard")
def get_dashboard_telemetry():
    """Serves buffered historical data and current state to the web UI."""
    dashboard_data = {
        "temperature": list(telemetry_buffers["temperature"]),
        "turbidity": list(telemetry_buffers["turbidity"]),
        "light": list(telemetry_buffers["light"])
    }

    temp = latest_esp32_data["temperature"]
    light = latest_esp32_data["light"]
    turb = latest_esp32_data["turbidity"]

    ari_data = calculate_ari(temp, light, turb)
    ari_score = ari_data.get("score", 0.0)
    ari_level = ari_data.get("level", "Low Risk")

    dashboard_data["ari"] = {
        "score": ari_score,
        "level": ari_level
    }
    dashboard_data["actuators"] = {
        "led": led.is_active,
        "buzzer": buzzer.is_active,
        "atomizer": atomizer.is_active
    }

    return dashboard_data

@app.post("/api/atomizer/toggle")
def toggle_atomizer(payload: AtomizerToggle):
    """User manual override control for the piezoelectric atomizer."""
    atomizer.set_mode("Manual")
    
    if payload.active:
        atomizer.turn_on()
    else:
        atomizer.turn_off()
        
    return {
        "status": "success",
        "atomizer_active": atomizer.is_active,
        "mode": atomizer.mode
    }