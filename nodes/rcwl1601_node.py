#!/usr/bin/env python3
# Copyright 2025 The rcwl1601_range Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""ROS2 node for RCWL-1601 ultrasonic distance sensor."""

import time

from rcl_interfaces.msg import SetParametersResult
import rclpy
from rclpy.node import Node
from rcwl1601_range.rcwl1601_driver import FakeRCWL1601Driver, RCWL1601Driver
from sensor_msgs.msg import Range
from std_srvs.srv import Trigger


class RCWL1601RangeNode(Node):
    """ROS2 node for RCWL-1601 ultrasonic distance sensor."""

    def __init__(self):
        """Initialize the RCWL-1601 ultrasonic distance sensor node."""
        super().__init__('rcwl1601_range_node')

        # ── Declare parameters ────────────────────────────────────
        self.declare_parameter('fake_mode', True)
        self.declare_parameter('trig_pin', 24)
        self.declare_parameter('echo_pin', 23)
        self.declare_parameter('publish_rate', 10.0)
        self.declare_parameter('frame_id', 'ultrasonic_link')
        self.declare_parameter('min_range', 0.02)
        self.declare_parameter('max_range', 4.50)
        self.declare_parameter('field_of_view', 0.5236)

        # ── Read parameters ───────────────────────────────────────
        self.fake_mode = self.get_parameter('fake_mode').value
        self.trig_pin = self.get_parameter('trig_pin').value
        self.echo_pin = self.get_parameter('echo_pin').value
        rate = self.get_parameter('publish_rate').value
        self.frame_id = self.get_parameter('frame_id').value
        self.min_range = self.get_parameter('min_range').value
        self.max_range = self.get_parameter('max_range').value
        self.fov = self.get_parameter('field_of_view').value

        # ── Range bias (set by calibration) ───────────────────────
        self.range_bias = 0.0

        # ── Initialise driver ─────────────────────────────────────
        self._init_driver()

        # ── Publisher + timer ─────────────────────────────────────
        self.pub = self.create_publisher(
            Range, 'rcwl1601/range', 10)
        self.timer = self.create_timer(1.0 / rate, self._timer_cb)
        self.get_logger().info(
            f'Publishing on "rcwl1601/range" @ {rate} Hz')

        # ── Services ──────────────────────────────────────────────
        self.create_service(
            Trigger, 'rcwl1601/calibrate', self._calibrate_cb)
        self.create_service(
            Trigger, 'rcwl1601/reset', self._reset_cb)
        self.get_logger().info(
            'Services: "rcwl1601/calibrate", "rcwl1601/reset"')

        # ── Parameter change callback ─────────────────────────────
        self.add_on_set_parameters_callback(self._on_param_change)

    def _init_driver(self):
        """Initialize the RCWL-1601 driver in fake or real mode."""
        if self.fake_mode:
            self.driver = FakeRCWL1601Driver()
            self.get_logger().info(
                'FAKE MODE enabled — generating random range data')
        else:
            try:
                self.driver = RCWL1601Driver(
                    self.trig_pin, self.echo_pin)
                self.get_logger().info(
                    f'RCWL-1601 initialised  TRIG={self.trig_pin}  '
                    f'ECHO={self.echo_pin}')
            except Exception as e:
                self.get_logger().fatal(f'Failed to open RCWL-1601: {e}')
                raise

    def _timer_cb(self):
        """Read sensor data and publish range."""
        try:
            distance_m = self.driver.read_range_m()
        except OSError as e:
            self.get_logger().warn(
                f'Sensor read error: {e}', throttle_duration_sec=2.0)
            return

        # Apply bias correction for finite values
        if distance_m != float('inf'):
            distance_m -= self.range_bias

        msg = Range()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id
        msg.radiation_type = Range.ULTRASOUND
        msg.field_of_view = self.fov
        msg.min_range = self.min_range
        msg.max_range = self.max_range
        msg.range = distance_m
        self.pub.publish(msg)

    def _calibrate_cb(self, request, response):
        """Handle calibrate service: collect samples to compute bias."""
        if self.fake_mode:
            response.success = True
            response.message = 'Calibration complete (fake)'
            self.get_logger().info(
                'Calibration requested in fake mode — skipped')
            return response

        self.get_logger().info(
            'Calibrating — collecting data for 2 seconds...')
        samples = []
        end_time = time.monotonic() + 2.0
        while time.monotonic() < end_time:
            try:
                d = self.driver.read_range_m()
                if d != float('inf'):
                    samples.append(d)
            except OSError:
                pass
            time.sleep(0.05)

        if not samples:
            response.success = False
            response.message = 'Calibration failed — no samples collected'
            return response

        n = len(samples)
        avg_m = sum(samples) / n
        self.range_bias = 0.0

        response.success = True
        response.message = (
            f'Calibration complete — {n} samples, '
            f'avg_range={avg_m:.3f} m')
        self.get_logger().info(response.message)
        return response

    def _reset_cb(self, request, response):
        """Handle reset service: clear bias and reinitialize sensor."""
        self.range_bias = 0.0
        self.driver.close()
        self._init_driver()

        response.success = True
        response.message = 'Sensor reset complete'
        self.get_logger().info(response.message)
        return response

    def _on_param_change(self, params):
        """Handle runtime parameter changes such as publish_rate."""
        for param in params:
            if param.name == 'publish_rate':
                new_rate = param.value
                if new_rate <= 0.0:
                    return SetParametersResult(
                        successful=False,
                        reason='publish_rate must be > 0')
                self.timer.cancel()
                self.timer = self.create_timer(
                    1.0 / new_rate, self._timer_cb)
                self.get_logger().info(
                    f'publish_rate changed to {new_rate} Hz')
        return SetParametersResult(successful=True)


def main(args=None):
    """Entry point for the RCWL-1601 ultrasonic distance sensor node."""
    rclpy.init(args=args)
    node = RCWL1601RangeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.driver.close()
        node.destroy_node()
        try:
            rclpy.shutdown()
        except Exception:
            pass


if __name__ == '__main__':
    main()
