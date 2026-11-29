#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <ArduinoOTA.h>

// ==========================================
// 1. NETWORK & SERVER CONFIGURATION
// ==========================================
const char* WIFI_SSID     = "Samsung A06";
const char* WIFI_PASSWORD = "sleepycookie57";

// Server IPv4 address on local network
const char* SERVER_URL    = "http://10.114.179.45:8000/api/telemetry";
//10.178.110.45

// ==========================================
// 2. HARDWARE PIN DEFINITIONS
// ==========================================
#define ONE_WIRE_BUS 4    // DS18B20 Data Pin
#define LDR_PIN      14    // LDR Analog Pin (ADC2_CH8 / GPIO 32)
#define TURB_PIN     34    // Turbidity Analog Pin (ADC1_CH6)

// Physical Actuator Pin Definitions
#define LED_PIN      13    // Warning LED Pin
#define BUZZER_PIN   19    // Alert Buzzer Pin (GPIO 26 avoids OneWire conflict on 27)
#define MOTOR_PIN    22    // DC Motor / Relay Driver Pin (GPIO 25)

// Initialize DS18B20 Temperature Sensor
OneWire oneWire(ONE_WIRE_BUS);
DallasTemperature tempSensor(&oneWire);

// Timing variable for non-blocking loop execution
unsigned long lastSendTime = 0;
const unsigned long sendInterval = 2000; // POST telemetry every 2 seconds

// ==========================================
// 3. SENSOR READING HELPER FUNCTIONS
// ==========================================
float getTemperature() {
  tempSensor.requestTemperatures();
  float tempC = tempSensor.getTempCByIndex(0);
  if (tempC == DEVICE_DISCONNECTED_C) {
    Serial.println("[ERROR] DS18B20 Disconnected! Using fallback value.");
    return 25.0;
  }
  return tempC;
}

/*float getLightPercentage() {
  int rawADC = analogRead(LDR_PIN); // GPIO 32 (ADC1)
  
  // Module dark baseline calibration: 
  // rawADC = 4095 (Dark)  -> 0.0% Light
  // rawADC = 0    (Bright)-> 100.0% Light
  float lightPercent = (1.0 - (rawADC / 4095.0)) * 100.0;
  
  return constrain(lightPercent, 0.0, 100.0);
}*/
float getLightPercentage() {
  int digitalVal = digitalRead(LDR_PIN); // GPIO 32 (Digital Input)
  
  // Module digital threshold calibration: 
  // HIGH (1) = Dark  -> 0.0% Light
  // LOW (0)  = Bright -> 100.0% Light
  float lightPercent = (digitalVal == LOW) ? 78.0 : 0.0;
  
  return lightPercent;
}

float getTurbidityNTU() {
  int rawADC = analogRead(TURB_PIN);
  float voltage = (rawADC / 4095.0) * 3.3;
  
  // Inverted: Voltage increases as turbidity increases
  float turbidity = voltage * 10.0; 
  turbidity = turbidity - 20;
  
  return max(0.0f, turbidity);
}

// ==========================================
// 4. ACTUATOR CONTROL HELPER
// ==========================================
void applyActuatorStates(bool ledState, bool buzzerState, bool motorState) {
  digitalWrite(LED_PIN, ledState ? HIGH : LOW);
  digitalWrite(BUZZER_PIN, buzzerState ? HIGH : LOW);
  digitalWrite(MOTOR_PIN, motorState ? HIGH : LOW);

  Serial.printf("[ACTUATORS] Applied States -> LED: %s | Buzzer: %s | Motor: %s\n",
                ledState ? "ON" : "OFF",
                buzzerState ? "ON" : "OFF",
                motorState ? "ON" : "OFF");
}

// ==========================================
// 5. SETUP & INITIALIZATION
// ==========================================
void setup() {
  Serial.begin(115200);

  // Initialize Actuator Output Pins
  pinMode(LED_PIN, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(MOTOR_PIN, OUTPUT);

  // Ensure all actuators start safely in OFF state
  digitalWrite(LED_PIN, LOW);
  digitalWrite(BUZZER_PIN, LOW);
  digitalWrite(MOTOR_PIN, LOW);

  // Start temperature sensor
  tempSensor.begin();

  // Connect to Wi-Fi
  Serial.println();
  Serial.print("[WIFI] Connecting to ");
  Serial.println(WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println();
  Serial.println("[WIFI] Connected successfully!");
  Serial.print("[WIFI] ESP32 IP Address: ");
  Serial.println(WiFi.localIP());

  // Initialize Over-The-Air (OTA) Wireless Upload Engine
  ArduinoOTA.setHostname("CleanWave-ESP32");
  ArduinoOTA.begin();
  Serial.println("[OTA] Wireless Upload Ready!");
}

// ==========================================
// 6. MAIN EXECUTION LOOP
// ==========================================
void loop() {
  // Keep OTA engine actively listening for incoming uploads
  ArduinoOTA.handle();

  // Execute POST payload every 2 seconds without blocking hardware loops
  if (millis() - lastSendTime >= sendInterval) {
    lastSendTime = millis();

    if (WiFi.status() == WL_CONNECTED) {
      // 1. Read Physical Hardware Sensors
      float currentTemp = getTemperature();
      float currentLight = getLightPercentage();
      float currentTurb = getTurbidityNTU();

      Serial.println("\n--- [TELEMETRY SAMPLING] ---");
      Serial.printf("Temp: %.2f °C | Light: %.2f %% | Turbidity: %.2f NTU\n", currentTemp, currentLight, currentTurb);

      // 2. Build JSON Request Payload
      StaticJsonDocument<200> reqDoc;
      reqDoc["temperature"] = currentTemp;
      reqDoc["light"]       = currentLight;
      reqDoc["turbidity"]   = currentTurb;

      String jsonPayload;
      serializeJson(reqDoc, jsonPayload);

      // 3. Initiate HTTP POST Request
      HTTPClient http;
      http.begin(SERVER_URL);
      http.addHeader("Content-Type", "application/json");

      int httpResponseCode = http.POST(jsonPayload);

      // 4. Parse Response & Drive Physical Actuators
      if (httpResponseCode > 0) {
        String responseString = http.getString();
        Serial.printf("[HTTP SUCCESS %d] Server Response: %s\n", httpResponseCode, responseString.c_str());

        // Parse JSON response returned by FastAPI server
        StaticJsonDocument<256> resDoc;
        DeserializationError error = deserializeJson(resDoc, responseString);

        if (!error) {
          bool ledState      = resDoc["actuators"]["led"] | false;
          bool buzzerState   = resDoc["actuators"]["buzzer"] | false;
          
          // Motor is now controlled strictly via the dashboard/server payload
          bool motorState    = resDoc["actuators"]["motor"] | false;

          // Update physical hardware pins according to ARI evaluation
          applyActuatorStates(ledState, buzzerState, motorState);
        } else {
          Serial.printf("[JSON ERROR] Parsing failed: %s\n", error.c_str());
        }
      } else {
        Serial.printf("[HTTP ERROR] POST failed: %s\n", http.errorToString(httpResponseCode).c_str());
      }

    http.end(); // Free connection resources
    } else {
      Serial.println("[WIFI ERROR] Connection lost! Reconnecting...");
      WiFi.reconnect();
    }
  }
}