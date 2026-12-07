from datetime import datetime


class SensorNode:
    def __init__(self, value):
        if isinstance(value, dict):
            self.value = value.copy()
        else:
            self.value = {
                "value": float(value),
                "timestamp": datetime.now().strftime("%H:%M:%S")
            }

        self.next = None

    def to_dict(self):
        return self.value


class SensorLinkedList:
    def __init__(self, max_capacity: int = 10):
        self.head = None
        self.tail = None
        self.size = 0
        self.max_capacity = max_capacity

    def append(self, value):
        new_node = SensorNode(value)

        if self.head is None:
            self.head = new_node
            self.tail = new_node
        else:
            self.tail.next = new_node
            self.tail = new_node

        self.size += 1

        if self.size > self.max_capacity:
            self.pop_head()

    def pop_head(self):
        if self.head is None:
            return

        self.head = self.head.next
        self.size -= 1

        if self.head is None:
            self.tail = None

    def get_all_readings(self):
        readings = []
        current = self.head

        while current:
            readings.append(current.to_dict())
            current = current.next

        return readings

    def to_list(self):
        return self.get_all_readings()