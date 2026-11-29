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
class BaseActuator:
    """Parent base class providing physical pin state and core controls."""
    def __init__(self, name: str, gpio_pin: int):
        self.name = name
        self.gpio_pin = gpio_pin
        self.is_active = False

    def turn_on(self):
        self.is_active = True

    def turn_off(self):
        self.is_active = False


class MockLED(BaseActuator):
    """Child class inheriting from BaseActuator for Warning LED array."""
    def __init__(self):
        super().__init__(name="Warning LEDs", gpio_pin=14)

    def evaluate_ari(self, ari_level: str):
        self.is_active = str(ari_level).strip().lower() in ["moderate risk", "high risk"]


class MockBuzzer(BaseActuator):
    """Child class inheriting from BaseActuator for Audio Buzzer."""
    def __init__(self):
        super().__init__(name="Audio Buzzer", gpio_pin=26)

    def evaluate_ari(self, ari_level: str):
        # Enforces buzzer activation STRICTLY on High Risk
        self.is_active = (str(ari_level).strip().lower() == "high risk")


class MockPiezoAtomizer(BaseActuator):
    """Child class inheriting from BaseActuator for Ultrasonic Atomizer."""
    def __init__(self):
        super().__init__(name="Piezo Atomizer", gpio_pin=27)
        self.mode = "Automatic"

    def evaluate_ari(self, ari_score: float, ari_level: str):
        if self.mode == "Automatic":
            self.is_active = str(ari_level).strip().lower() in ["moderate risk", "high risk"]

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
    """Calculates composite Algae Growth Risk Index calibrated for coastal climate conditions."""
    
    # 1. Temperature Score (35% Weight - Coastal Baseline Calibration)
    if temp < 22.0:
        s_temp = 1.0
    elif 22.0 <= temp <= 27.5:
        s_temp = 2.0 + (((temp - 22.0) / 5.5) * 4.0)
    elif 27.5 < temp <= 31.0:
        s_temp = 6.0 + (((temp - 27.5) / 3.5) * 4.0)
    else:
        s_temp = 10.0

    # 2. Light Score (25% Weight - Scaled for tropical sunlight)
    if light < 15.0:
        s_light = 1.0
    elif 15.0 <= light <= 60.0:
        s_light = 3.0 + (((light - 15.0) / 45.0) * 5.0)
    else:
        s_light = 10.0

    # 3. Turbidity Score (40% Weight - Primary biomass indicator)
    if turb <= 5.0:
        s_turb = 1.0
    elif turb >= 40.0:
        s_turb = 10.0
    else:
        s_turb = 1.0 + (((turb - 5.0) / 35.0) * 9.0)

    # Weighted Composite Score (35% Temp, 25% Light, 40% Turbidity)
    score = round((0.35 * s_temp) + (0.25 * s_light) + (0.40 * s_turb), 2)

    # Risk Levels (Low < 4.5, Moderate 4.5 - 6.99, High >= 7.0)
    if score >= 7.0:
        level = "High Risk"
    elif score >= 4.5:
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

# --- LINKED LIST STRUCTURE ---
class Node:
    def __init__(self, value: dict):
        self.value = value
        self.next = None

class TelemetryLinkedList:
    def __init__(self, max_size: int = 10):
        self.head = None
        self.tail = None
        self.size = 0
        self.max_size = max_size

    def append(self, value: dict):
        new_node = Node(value)
        if not self.head:
            self.head = new_node
            self.tail = new_node
        else:
            self.tail.next = new_node
            self.tail = new_node
        self.size += 1

        if self.size > self.max_size:
            self.head = self.head.next
            self.size -= 1

    def to_list(self) -> list:
        result = []
        current = self.head
        while current:
            result.append(current.value)
            current = current.next
        return result

telemetry_buffers = {
    "temperature": TelemetryLinkedList(max_size=10),
    "turbidity": TelemetryLinkedList(max_size=10),
    "light": TelemetryLinkedList(max_size=10),
}


# --- RECURSIVE FUNCTION ---
def predict_future_ari_recursive(current_score: float, decay_rate: float, minutes_ahead: int) -> float:
    if minutes_ahead <= 0:
        return round(current_score, 2)
    return predict_future_ari_recursive(current_score * (1.0 + decay_rate), decay_rate, minutes_ahead - 1)


@app.post("/api/telemetry")
def receive_telemetry(data: ESP32Telemetry):
    timestamp_str = time.strftime("%H:%M:%S")

    # Push to Linked Lists
    telemetry_buffers["temperature"].append({"value": data.temperature, "timestamp": timestamp_str})
    telemetry_buffers["light"].append({"value": data.light, "timestamp": timestamp_str})
    telemetry_buffers["turbidity"].append({"value": data.turbidity, "timestamp": timestamp_str})

    # Calculate ARI
    ari_data = calculate_ari(data.temperature, data.light, data.turbidity)
    ari_score = ari_data.get("score", 0.0)
    ari_level = ari_data.get("level", "Low Risk")

    # Evaluate Drivers
    led.evaluate_ari(ari_level)
    buzzer.evaluate_ari(ari_level)
    atomizer.evaluate_ari(ari_score, ari_level)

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
    return {
        "temperature": telemetry_buffers["temperature"].to_list(),
        "turbidity": telemetry_buffers["turbidity"].to_list(),
        "light": telemetry_buffers["light"].to_list(),
        "ari": calculate_ari(
            latest_esp32_data["temperature"],
            latest_esp32_data["light"],
            latest_esp32_data["turbidity"]
        ),
        "actuators": {
            "led": led.is_active,
            "buzzer": buzzer.is_active,
            "atomizer": atomizer.is_active
        }
    }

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