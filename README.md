
IoT-Based Algae Growth Monitoring and Inhibition System

CleanWave is an ESP32-based IoT system designed to monitor environmental conditions that contribute to algae growth in water tanks and support automated inhibition that is remotely accessible by the user.

### Features
- Real-time temperature, turbidity and light monitoring.
- Algae Risk Index (ARI) calculation.
- Automated water circulation and piezoelectric atomizer control.
- LED and buzzer alerts based on risk levels.
- Web-based dashboard for live monitoring and manual control.
- Sensor simulation and linked-list data management with csv file access.

### Tech Stack
- **Hardware:** ESP32, DS18B20, turbidity sensor, LDR, atomizer, motor, LEDs, buzzer.
- **Backend:** Python, FastAPI.
- **Frontend:** HTML, CSS, JavaScript.
- **Other:** Arduino IDE, CSV logging, linked lists.

### Project Structure
- `ArduinoIDE-Hardware/` – ESP32 firmware.
- `VSCode-Software/` – Backend, dashboard and testing modules.

###Setup For CleanWave

**1. Install dependencies**
```bash
cd VSCode-Software/Backend_VSCode
pip install -r requirements.txt
```

**2. Configure Wi-Fi**

Create `secrets.h` from `secrets.example.h` and enter your Wi-Fi credentials.

**3. Start the backend**
```bash
python -m uvicorn backend.final_server:app --host 0.0.0.0 --port 8000 --reload
```

**4. Open the dashboard**

Visit `http://localhost:8000`.

### Testing
Run the sensor pipeline:

```bash
python test_pipeline.py
```
