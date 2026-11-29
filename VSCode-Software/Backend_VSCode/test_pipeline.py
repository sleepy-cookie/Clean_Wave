import time
from backend.sensors.mock_temp import MockTemperatureSensor
from backend.sensors.mock_turbidity import MockTurbiditySensor
from backend.sensors.mock_light import MockLightSensor

def main():
    # Initialize all three simulated sensors with a buffer limit of 5
    temp_sensor = MockTemperatureSensor(max_buffer_size=5)
    turb_sensor = MockTurbiditySensor(max_buffer_size=5)
    light_sensor = MockLightSensor(max_buffer_size=5)
    
    sensors = [temp_sensor, turb_sensor, light_sensor]
    
    print("--- Starting CleanWave Multi-Sensor Data Pipeline ---")
    
    # Run 7 simulated reading cycles
    for cycle in range(1, 8):
        print(f"\n--- Reading Cycle #{cycle} ---")
        for sensor in sensors:
            val = sensor.update()
            print(f"[{sensor.name}] Value: {val}")
        time.sleep(0.3)

    print("\n" + "="*50)
    print("--- Final Buffer Snapshot (Max Capacity = 5) ---")
    print("="*50)
    
    for sensor in sensors:
        print(f"\n{sensor.name} Buffer:")
        readings = sensor.buffer.get_all_readings()
        for entry in readings:
            print(f"  Time: {entry['timestamp']} | Value: {entry['value']}")

if __name__ == "__main__":
    main()