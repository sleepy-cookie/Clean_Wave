import sys
import os

# Add backend directory to path for clean package resolution
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Sensor Mock Imports
from sensors.mock_temp import MockTemperatureSensor
from sensors.mock_turbidity import MockTurbiditySensor
from sensors.mock_light import MockLightSensor

# Actuator Driver Imports
from actuators.mock_led import MockLED
from actuators.mock_buzzer import MockBuzzer
from actuators.mock_piezo import MockPiezoAtomizer

app = FastAPI(title="CleanWave Monitoring System")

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

# Instantiate hardware sensor drivers
sensors = {
    "temperature": MockTemperatureSensor(),
    "turbidity": MockTurbiditySensor(),
    "light": MockLightSensor()
}

class AtomizerToggle(BaseModel):
    active: bool

def calculate_ari(temp: float, light: float, turb: float) -> dict:
    """Calculates composite Algae Growth Risk Index (0.0 - 10.0 scale)."""
    # Temperature Score (Scaled 15°C -> 30°C)
    s_temp = max(0.0, min(10.0, ((temp - 15.0) / 15.0) * 10.0))
    
    # Light Score (Scaled 0% -> 100%)
    s_light = max(0.0, min(10.0, light / 10.0))
    
    # Turbidity Score (Clear water allows sunlight penetration)
    if turb <= 5.0:
        s_turb = 10.0
    elif turb >= 50.0:
        s_turb = 2.0
    else:
        s_turb = 10.0 - (((turb - 5.0) / 45.0) * 8.0)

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

@app.get("/api/dashboard")
def get_dashboard_telemetry():
    dashboard_data = {}
    
    # 1. Update sensor buffers
    for key, sensor in sensors.items():
        sensor.update()
        dashboard_data[key] = sensor.buffer.get_all_readings()
    
    # 2. Extract latest readings cleanly
    latest_temp = dashboard_data["temperature"][-1]["value"] if dashboard_data.get("temperature") else 25.0
    latest_turb = dashboard_data["turbidity"][-1]["value"] if dashboard_data.get("turbidity") else 5.0
    latest_light = dashboard_data["light"][-1]["value"] if dashboard_data.get("light") else 50.0

    # 3. Calculate ARI (Pass parameters strictly as temp, light, turb)
    ari_data = calculate_ari(latest_temp, latest_light, latest_turb)

    # 4. Extract safe defaults
    ari_score = ari_data.get("score", 0.0) if isinstance(ari_data, dict) else 0.0
    ari_level = ari_data.get("level", "Low Risk") if isinstance(ari_data, dict) else "Low Risk"

    # 5. Evaluate actuators
    try:
        led.evaluate_ari(ari_level)
        buzzer.evaluate_ari(ari_level)
        atomizer.evaluate_ari(ari_score, ari_level)
    except Exception as e:
        print(f"Actuator Evaluation Error: {e}")

    # Detailed debug print showing the exact raw inputs and resulting score
    print(f"DEBUG Inputs -> Temp: {latest_temp} | Light: {latest_light} | Turb: {latest_turb}")
    print(f"DEBUG Result -> ARI Score: {ari_score} | ARI Level: '{ari_level}'")
    print(f"DEBUG Actuators -> LED: {led.is_active} | Buzzer: {buzzer.is_active}")

    # 6. Build response payload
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