# python -m uvicorn backend.final_server:app --host 0.0.0.0 --port 8000 --reload
# http://localhost:8000/
import sys
import os
import csv
import time
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Add backend directory to path for clean package resolution
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

app = FastAPI(title="CleanWave Monitoring System")

CSV_FILE = "cleanwave_logs.csv"

# Ensure headers exist when the server starts
def init_csv():
    try:
        with open(CSV_FILE, "x", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["Timestamp", "Temperature", "Turbidity", "Light", "ARI_Level"])
    except FileExistsError:
        pass # File already exists

init_csv()

# Enable CORS for local UI communication
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 1. LINKED LIST IMPLEMENTATION
# -----------------------------------------------------------------------------
class Node:
    """Represents an individual data point in the linked list."""
    def __init__(self, value: dict):
        self.value = value
        self.next = None


class TelemetryLinkedList:
    """Fixed-capacity Singly Linked List for O(1) buffer management."""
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

        # O(1) Eviction of oldest node when capacity is reached
        if self.size > self.max_size:
            self.head = self.head.next
            self.size -= 1

    def to_list(self) -> list:
        """Traverses the linked list to format data for FastAPI JSON responses."""
        result = []
        current = self.head
        while current:
            result.append(current.value)
            current = current.next
        return result


# In-Memory Rolling Buffers using Custom Linked Lists
telemetry_buffers = {
    "temperature": TelemetryLinkedList(max_size=10),
    "turbidity": TelemetryLinkedList(max_size=10),
    "light": TelemetryLinkedList(max_size=10),
}


# -----------------------------------------------------------------------------
# 2. INHERITANCE (Base Class -> Child Actuator Drivers)
# -----------------------------------------------------------------------------
from actuators.base_actuator_template import BaseActuator
class BaseActuator:
    """Parent base class providing physical pin state and core control methods."""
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
        # STRICTLY triggers on High Risk ONLY
        self.is_active = (str(ari_level).strip().lower() == "high risk")

#class MockPiezoAtomizer(BaseActuator):
 #   """Child driver inheriting from BaseActuator for Piezoelectric Atomizer."""
#
 #   def __init__(self, pin: int = 27):
  #      super().__init__(name="Piezo Atomizer",gpio_pin=pin)
   #     self.mode = "Auto"  # Standardized to 'Auto' vs 'Manual'
#
 #   def set_mode(self, mode: str):
  #      """Sets control mode: 'Auto' or 'Manual'."""
   #     if mode in ["Auto", "Manual"]:
    #        self.mode = mode
#
 #   def evaluate_ari(self, ari_score: float, ari_level: str):
  #      """Automated logic: triggers when ARI indicates Moderate or High Risk."""
   #     if self.mode == "Auto":
    #        should_be_active = str(ari_level).strip().lower() in ["moderate risk", "high risk"]
     #       if should_be_active:
      #          self.turn_on()
       #     else:
        #        self.turn_off()
#
 #   def manual_override(self, active: bool):
  #      """User manual override: switches to Manual mode and forces actuator state."""
   #     self.set_mode("Manual")
    #    if active:
     #       self.turn_on()
      #  else:
       #     self.turn_off()


class MockMotor(BaseActuator):
    """Child driver inheriting from BaseActuator for Water Circulation Motor."""

    def __init__(self, pin: int = 18):  # Set default pin to ESP32 GPIO 18
        super().__init__(name="Motor Pump", gpio_pin=pin)
        self.mode = "Auto"  # 'Auto' vs 'Manual'

    def set_mode(self, mode: str):
        """Sets control mode: 'Auto' or 'Manual'."""
        if mode in ["Auto", "Manual"]:
            self.mode = mode

    def evaluate_ari(self, ari_score: float, ari_level: str):
        """
        Task 1: Switches ON automatically during Moderate/High Risk when in Auto mode.
        When in Manual mode, preserves user's explicit ON/OFF toggle.
        """
        if self.mode == "Auto":
            is_risk = str(ari_level).strip().lower() in ["high risk", "moderate risk"]
            if is_risk:
                self.turn_on()
            else:
                self.turn_off()

    def manual_override(self, active: bool):
        """
        Task 2: User can switch ON and OFF whenever they want.
        Switches mode to 'Manual' to respect user intent.
        """
        self.set_mode("Manual")
        if active:
            self.turn_on()
        else:
            self.turn_off()
   


# Global Driver Singletons
led = MockLED()
buzzer = MockBuzzer()
#atomizer = MockPiezoAtomizer()
motor = MockMotor()


# -----------------------------------------------------------------------------
# 3. RECURSION (Recursive Risk Trend Prediction)
# -----------------------------------------------------------------------------
def predict_future_ari_recursive(current_score: float, decay_rate: float, minutes_ahead: int) -> float:
    """Recursively projects expected ARI score over discrete future time intervals."""
    if minutes_ahead <= 0:
        return round(current_score, 2)
    return predict_future_ari_recursive(current_score * (1.0 + decay_rate), decay_rate, minutes_ahead - 1)


# Baseline seed values
latest_esp32_data = {
    "temperature": 0.0,
    "light": 0.0,
    "turbidity": 0.0,
    "sensor_error": False,
    "error_message": "None"
}


# -----------------------------------------------------------------------------
# 4. CLASSES & PYDANTIC DATA MODELS
# -----------------------------------------------------------------------------
class ESP32Telemetry(BaseModel):
    temperature: float
    light: float
    turbidity: float

#class AtomizerToggle(BaseModel):
    #active: bool

class MotorToggle(BaseModel):
    active: bool

# Core ARI Evaluation Algorithm
def calculate_ari(temp: float, light: float, turb: float) -> dict:
    """Calculates composite Algae Growth Risk Index (0.0 - 1.0 scale)."""
    
    # Temperature sub-score (0.0 - 1.0 scale) mapped to 28°C / 32°C thresholds
    if temp <= 20.0:
        s_temp = 0.0
    elif temp <= 28.0:
        s_temp = ((temp - 20.0) / 8.0) * 0.30  # Low risk zone (up to 28°C)
    elif temp <= 32.0:
        s_temp = 0.30 + (((temp - 28.0) / 4.0) * 0.36)  # Moderate risk zone (28°C - 32°C)
    else:
        s_temp = 1.0  # High risk zone (above 32°C)

    # Turbidity sub-score (0.0 - 1.0 scale)
    if turb <= 5.0:
        s_turb = 0.0
    elif turb >= 50.0:
        s_turb = 1.0
    else:
        s_turb = (turb - 5.0) / 45.0

    # Composite score: 40% Temperature, 60% Turbidity
    score = round((0.40 * s_temp) + (0.60 * s_turb), 2)
    
    # Risk tiers aligned to the 0.0 - 1.0 score scale
    if score >= 0.46:
        level = "High Risk"
    elif score >= 0.21:
        level = "Moderate Risk"
    else:
        level = "Low Risk"

    return {"score": score, "level": level}


# -----------------------------------------------------------------------------
# ROUTE HANDLERS
# -----------------------------------------------------------------------------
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

    # 1. Check for physical hardware sensor fault conditions
    sensor_errors = []
    
    # DS18B20 disconnect check (-127°C) or default boot value (85.0°C)
    if data.temperature <= -100 or data.temperature == 85.0:
        sensor_errors.append("Temperature Sensor Fault (DS18B20 Disconnected)")
    if data.turbidity < 0 or data.turbidity > 5000:
        sensor_errors.append("Turbidity Sensor Out-of-Range")
    if data.light < 0 or data.light > 100:
        sensor_errors.append("LDR Sensor Out-of-Range")

    has_sensor_error = len(sensor_errors) > 0
    error_message = " | ".join(sensor_errors) if has_sensor_error else "None"

    # 2. Update latest raw values and error states
    latest_esp32_data["temperature"] = data.temperature
    latest_esp32_data["light"] = data.light
    latest_esp32_data["turbidity"] = data.turbidity
    latest_esp32_data["sensor_error"] = has_sensor_error
    latest_esp32_data["error_message"] = error_message

    # Push to custom Linked List buffers
    telemetry_buffers["temperature"].append({"value": data.temperature, "timestamp": timestamp_str})
    telemetry_buffers["light"].append({"value": data.light, "timestamp": timestamp_str})
    telemetry_buffers["turbidity"].append({"value": data.turbidity, "timestamp": timestamp_str})

    # Calculate risk and evaluate physical driver states
    ari_data = calculate_ari(data.temperature, data.light, data.turbidity)
    ari_score = ari_data.get("score", 0.0)
    ari_level = ari_data.get("level", "Low Risk")

    # Evaluate actuators strictly via object method calls
    led.evaluate_ari(ari_level)
    buzzer.evaluate_ari(ari_level)      # False during Moderate Risk, True on High Risk
    #atomizer.evaluate_ari(ari_score, ari_level)
    motor.evaluate_ari(ari_score, ari_level)

    # 5-minute recursive risk calculation projection
    projected_ari = predict_future_ari_recursive(current_score=ari_score, decay_rate=0.02, minutes_ahead=5)

    print(f"[ESP32 INGEST] Temp: {data.temperature}°C | Light: {data.light}% | Turb: {data.turbidity} NTU | Error: {error_message}")
    print(f"[EVALUATION] ARI: {ari_score} ({ari_level}) | Projected 5m: {projected_ari} | LED: {led.is_active} | Buzzer: {buzzer.is_active} ")
    #add this to

    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    temp = data.temperature
    turbidity = data.turbidity
    light = data.light
    
    with open(CSV_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([timestamp, temp, turbidity, light, ari_level])

    # Return dynamic actuator states and fault status directly to ESP32 payload
    return {
        "status": "received",
        "sensor_error": has_sensor_error,
        "error_message": error_message,
        "projected_ari_5m": projected_ari,
        "actuators": {
            "led": led.is_active,
            "buzzer": buzzer.is_active,
            #"atomizer": atomizer.is_active,
            "motor": motor.is_active
        }
    }
    

@app.get("/api/dashboard")
def get_dashboard_telemetry():
    """Serves buffered historical data and current state to the web UI."""
    dashboard_data = {
        "temperature": telemetry_buffers["temperature"].to_list(),
        "turbidity": telemetry_buffers["turbidity"].to_list(),
        "light": telemetry_buffers["light"].to_list()
    }

    temp = latest_esp32_data["temperature"]
    light = latest_esp32_data["light"]
    turb = latest_esp32_data["turbidity"]

    ari_data = calculate_ari(temp, light, turb)
    ari_score = ari_data.get("score", 0.0)
    ari_level = ari_data.get("level", "Low Risk")

    dashboard_data["ari"] =  {
        "score": ari_score,
        "level": ari_level
    }
    dashboard_data["actuators"] = {
        "led": led.is_active,
        "buzzer": buzzer.is_active,
        #"atomizer": atomizer.is_active,
        "motor": motor.is_active
    }

    return dashboard_data


#@app.post("/api/atomizer/toggle")
#def toggle_atomizer(payload: AtomizerToggle):
 #   """User manual override control for the piezoelectric atomizer."""
  #  atomizer.set_mode("Manual")
   # 
    #if payload.active:
     #   atomizer.turn_on()
    #else:
     #   atomizer.turn_off()
      #  
    #return{
     #   "status": "success",
      #  "atomizer_active": atomizer.is_active,
       # "mode": atomizer.mode
    #}

@app.post("/api/motor/toggle")
def toggle_motor(payload: MotorToggle):
    motor.manual_override(payload.active)
    
    return{
        "status": "success",
        "motor_active": motor.is_active,
        "mode": motor.mode
    }