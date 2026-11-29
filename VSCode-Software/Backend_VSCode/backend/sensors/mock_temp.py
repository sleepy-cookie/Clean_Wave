import random
from backend.sensors.base_sensor_template import BaseSensor

class MockTemperatureSensor(BaseSensor):
    """
    Simulates a DS18B20 digital temperature sensor for CleanWave.
    Generates realistic temperature readings in Celsius.
    """
    def __init__(self, name: str = "Water Temp Sensor", pin: int = 4, max_buffer_size: int = 10):
        super().__init__(name, pin, max_buffer_size)
        self.base_temp = 25.0  # Baseline ambient water temperature in Celsius

    def read_raw(self) -> float:
        """Simulates raw analog/digital data jitter from the sensor."""
        # Generates small random fluctuations around the baseline
        jitter = random.uniform(-0.5, 0.5)
        return self.base_temp + jitter

    def process_data(self, raw_value: float) -> float:
        """Rounds the reading to 2 decimal places."""
        return round(raw_value, 2)