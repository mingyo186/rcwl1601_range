# Copyright 2025 The rcwl1601_range Authors
#
# Use of this source code is governed by an MIT-style
# license that can be found in the LICENSE file or at
# https://opensource.org/licenses/MIT.
"""Launch file for rcwl1601_range package."""

import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    """Generate launch description for RCWL-1601 ultrasonic sensor node."""
    pkg_dir = get_package_share_directory('rcwl1601_range')
    default_params = os.path.join(pkg_dir, 'config', 'rcwl1601_params.yaml')

    return LaunchDescription([
        DeclareLaunchArgument(
            'params_file',
            default_value=default_params,
            description='Full path to the parameter YAML file',
        ),

        Node(
            package='rcwl1601_range',
            executable='rcwl1601_node.py',
            name='rcwl1601_range_node',
            output='screen',
            parameters=[LaunchConfiguration('params_file')],
            remappings=[
                ('rcwl1601/range', 'rcwl1601/range'),
            ],
        ),
    ])
