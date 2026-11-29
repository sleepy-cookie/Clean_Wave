from actuators.base_actuator_template import BaseActuator

class MockPiezoAtomizer(BaseActuator):
    """Simulates the piezoelectric atomizer misting transducer."""
    
    def __init__(self, pin: int = 12):
        super().__init__(name="Piezoelectric Atomizer", pin=pin)
        self.mode = "Manual"  # Manual vs Automated

    def set_mode(self, mode: str):
        """Sets control mode: 'Manual' or 'Auto'."""
        if mode in ["Manual", "Auto"]:
            self.mode = mode