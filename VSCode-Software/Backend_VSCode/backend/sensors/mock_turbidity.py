import random
from backend.sensors.base_sensor_template import BaseSensor

class MockTurbiditySensor(BaseSensor):
    """
    Simulates an optical turbidity sensor for CleanWave.
    Generates turbidity values measured in NTU (Nephelometric Turbidity Units).
    """
    def __init__(self, name: str = "Water Turbidity Sensor", pin: int = 34, max_buffer_size: int = 10):
        super().__init__(name, pin, max_buffer_size)
        self.base_ntu = 5.0  # Baseline clean water turbidity in NTU

    def read_raw(self) -> float:
        """Simulates raw analog voltage fluctuations from the optical receiver."""
        # Simulates subtle fluctuations in suspended particles
        jitter = random.uniform(-0.8, 0.8)
        return max(0.0, self.base_ntu + jitter)

    def process_data(self, raw_value: float) -> float:
        """Rounds the turbidity reading to 2 decimal places."""
        return round(raw_value, 2)