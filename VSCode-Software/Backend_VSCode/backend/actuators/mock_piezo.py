from actuators.base_actuator_template import BaseActuator

class MockPiezoAtomizer(BaseActuator):
    """Simulates the piezoelectric atomizer misting transducer."""
    
    def __init__(self, pin: int = 27):
        super().__init__(name="Piezoelectric Atomizer", pin=pin)
        self.mode = "Auto"

    def set_mode(self, mode: str):
        """Sets control mode: 'Manual' or 'Auto'."""
        if mode in ["Manual", "Auto"]:
            self.mode = mode
    def evaluate_ari(self, ari_score: float, ari_level: str):
        if self.mode == "Auto":
            should_be_active = str(ari_level).strip().lower() in [
                "moderate risk", "high risk"
            ]
            if should_be_active:
                self.turn_on()
            else:
                self.turn_off()

    def manual_override(self, active: bool):
        self.set_mode("Manual")
        if active:
            self.turn_on()
        else:
            self.turn_off()