import random
from backend.sensors.base_sensor_template import BaseSensor

class MockLightSensor(BaseSensor):
    """
    Simulates an LDR light sensor for CleanWave.
    Generates ambient light intensity values as a percentage (0 - 100%).
    """
    def __init__(self, name: str = "Ambient Light Sensor", pin: int = 35, max_buffer_size: int = 10):
        super().__init__(name, pin, max_buffer_size)
        self.base_light = 35.0  # Lowered from 65.0 to simulate indoor/moderate daylight

    def read_raw(self) -> float:
        """Simulates raw LDR analog resistance fluctuations."""
        jitter = random.uniform(-2.5, 2.5)
        raw = self.base_light + jitter
        return max(0.0, min(100.0, raw))  # Clamps between 0% and 100%

    def process_data(self, raw_value: float) -> float:
        """Rounds the light percentage to 2 decimal places."""
        return round(raw_value, 2)