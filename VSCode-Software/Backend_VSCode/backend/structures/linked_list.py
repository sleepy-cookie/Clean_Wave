from datetime import datetime

class SensorNode:
    """
    Primitive Data Container-holds a single sensor reading, timestamp, and pointer to the next node.
    """
    def __init__(self, value: float):
        self.value = float(value)
        self.timestamp = datetime.now().strftime("%H:%M:%S")
        self.next = None  # Pointer to the next node in RAM

    def to_dict(self):
        """Formats data into a dictionary for web display."""
        return {
            "value": self.value,
            "timestamp": self.timestamp
        }


class SensorLinkedList:
    """
    Fixed Storage Box-Keeps only the newest readings up to max_capacity.
    """
    def __init__(self, max_capacity: int = 10):
        self.head = None  # Oldest reading
        self.tail = None  # Newest reading
        self.size = 0
        self.max_capacity = max_capacity

    def append(self, value: float):
        """Adds a new reading to the end (tail). Auto-drops oldest if full."""
        new_node = SensorNode(value)

        if self.head is None:
            self.head = new_node
            self.tail = new_node
        else:
            self.tail.next = new_node
            self.tail = new_node

        self.size += 1

        # Drop oldest reading if we exceed capacity
        if self.size > self.max_capacity:
            self.pop_head()

    def pop_head(self):
        """Removes the oldest reading (head)."""
        if self.head is None:
            return

        self.head = self.head.next
        self.size -= 1

        if self.head is None:
            self.tail = None

    def get_all_readings(self):
        """Converts linked list nodes to a standard Python list of dicts for JSON serialization."""
        readings = []
        current = self.head
        while current:
            # Check if node value is already a dict (e.g. {'value': 25.4, 'timestamp': '10:15:00'})
            if isinstance(current.value, dict):
                readings.append(current.value)
            else:
                readings.append({
                    "value": getattr(current, 'value', None),
                    "timestamp": getattr(current, 'timestamp', 'N/A')
                })
            current = current.next
        return readings