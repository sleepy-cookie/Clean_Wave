from actuators.base_actuator_template import BaseActuator

class MockLED(BaseActuator):
    """Simulates the visual warning LED actuator."""
    
    def __init__(self, pin: int = 14):
        super().__init__(name="Warning LED", pin=pin)
        self.color = "Red"

    def set_color(self, color: str):
        """Optional helper to set alert color state."""
        self.color = color
    def evaluate_ari(self, ari_level: str):
       self.is_active = str(ari_level).strip().lower() in [
    "moderate risk", "high risk"
]