from backend.actuators.base_actuator_template import BaseActuator


class MockBuzzer(BaseActuator):
    def __init__(self):
        super().__init__(name="Audio Buzzer", pin=26)

    def evaluate_ari(self, ari_level: str):
        self.is_active = (
            str(ari_level).strip().lower() == "high risk"
        )