from abc import ABC, abstractmethod
from backend.structures.linked_list import SensorLinkedList

class BaseSensor(ABC):
    """
    Abstract Base Class for all CleanWave hardware sensors.
    Enforces a consistent interface across every driver subclass.
    """
    def __init__(self, name: str, pin: int, max_buffer_size: int = 10):
        self.name = name
        self.pin = pin
        self.buffer = SensorLinkedList(max_capacity=max_buffer_size)

    @abstractmethod
    def read_raw(self) -> float:
        """
        Fetches the raw reading/signal from the sensor or ESP32 pin.
        Must be implemented by child classes.
        """
        pass

    @abstractmethod
    def process_data(self, raw_value: float) -> float:
        """
        Converts raw hardware signals into meaningful calibrated values.
        Must be implemented by child classes.
        """
        pass

    def update(self) -> float:
        """
        Executes a complete reading cycle: reads raw data, processes it,
        and appends it to the internal ring buffer.
        """
        raw = self.read_raw()
        processed = self.process_data(raw)
        self.buffer.append(processed)
        return processed