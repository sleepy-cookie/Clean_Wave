from actuators.base_actuator_template import BaseActuator

class MockBuzzer:
    def __init__(self):
        self.is_active = False

    def evaluate_ari(self, ari_level: str):
        # Normalize string (case-insensitive, trimmed)
        level = str(ari_level).strip().lower()

        # Activate ONLY on High Risk
        self.is_active = (level == "high risk")