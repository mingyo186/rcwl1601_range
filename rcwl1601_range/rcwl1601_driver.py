# Copyright 2025 The rcwl1601_range Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""RCWL-1601 ultrasonic distance sensor driver (GPIO trigger/echo)."""

import random
import time


class FakeRCWL1601Driver:
    """Fake driver generating random range data without hardware."""

    def __init__(self, **kwargs):
        """Initialize fake driver (no hardware needed)."""
        self._base = 0.50

    def read_range_m(self):
        """Return distance in metres."""
        self._base += random.gauss(0.0, 0.02)
        self._base = max(0.02, min(4.50, self._base))
        return self._base + random.gauss(0.0, 0.005)

    def close(self):
        """Release resources (no-op for fake driver)."""


class RCWL1601Driver:
    """GPIO driver for RCWL-1601 ultrasonic distance sensor."""

    # Speed of sound in air at ~20 C (m/s)
    SPEED_OF_SOUND = 343.0

    # Measurement timeout: max ~4.5 m round-trip ~26 ms, use 30 ms
    ECHO_TIMEOUT = 0.030

    def __init__(self, trig_pin: int = 24, echo_pin: int = 23):
        """Initialize RCWL-1601 driver on given GPIO pins."""
        import RPi.GPIO as GPIO

        self.GPIO = GPIO
        self.trig_pin = trig_pin
        self.echo_pin = echo_pin

        GPIO.setmode(GPIO.BCM)
        GPIO.setwarnings(False)
        GPIO.setup(self.trig_pin, GPIO.OUT, initial=GPIO.LOW)
        GPIO.setup(self.echo_pin, GPIO.IN)

        # Let sensor settle
        time.sleep(0.05)

    def read_range_m(self):
        """Trigger measurement and return distance in metres."""
        GPIO = self.GPIO

        # Send 10 us trigger pulse
        GPIO.output(self.trig_pin, GPIO.HIGH)
        time.sleep(0.000010)
        GPIO.output(self.trig_pin, GPIO.LOW)

        # Wait for echo to go HIGH (start of return pulse)
        deadline = time.monotonic() + self.ECHO_TIMEOUT
        while GPIO.input(self.echo_pin) == 0:
            pulse_start = time.monotonic()
            if pulse_start > deadline:
                return float('inf')

        # Wait for echo to go LOW (end of return pulse)
        deadline = time.monotonic() + self.ECHO_TIMEOUT
        while GPIO.input(self.echo_pin) == 1:
            pulse_end = time.monotonic()
            if pulse_end > deadline:
                return float('inf')

        pulse_duration = pulse_end - pulse_start
        distance_m = (pulse_duration * self.SPEED_OF_SOUND) / 2.0

        return distance_m

    def close(self):
        """Release GPIO resources."""
        self.GPIO.cleanup([self.trig_pin, self.echo_pin])
