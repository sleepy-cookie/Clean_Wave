class BaseActuator:
    """Abstract base class for all CleanWave hardware actuators."""
    
    def __init__(self, name: str, pin: int = None):
        self.name = name
        self.pin = pin
        self.is_active = False

    def turn_on(self):
        """Activates the actuator."""
        self.is_active = True

    def turn_off(self):
        """Deactivates the actuator."""
        self.is_active = False

    def toggle(self):
        """Switches the actuator state."""
        self.is_active = not self.is_active

    def get_status(self) -> dict:
        """Returns the current state payload."""
        return {
            "name": self.name,
            "pin": self.pin,
            "active": self.is_active
        }