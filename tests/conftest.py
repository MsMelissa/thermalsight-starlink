"""Pytest configuration — disable ROS 2 Jazzy plugins that crash Isaac Sim's Python.

System Jazzy (Python 3.12) pytest plugins like launch_testing try to load
packages incompatible with Isaac Sim's bundled Python 3.11. This conftest
strips them before they can cause ImportError on 'lark' or ABI crashes.
"""

import sys

# Block system Jazzy site-packages from sys.path before pytest discovers plugins
_sys_jazzy = "/opt/ros/jazzy/lib/python3.12/site-packages"
sys.path[:] = [p for p in sys.path if p != _sys_jazzy]

# List of pytest plugins installed by ROS 2 that conflict with Isaac Sim Python
collect_ignore_glob = []


def pytest_configure(config):
    """Unregister ROS 2 pytest plugins that were already loaded."""
    plugins_to_remove = [
        "launch_testing",
        "launch_testing_ros",
        "ament_copyright",
        "ament_flake8",
        "ament_pep257",
        "ament_xmllint",
        "ament_lint",
        "colcon_core",
    ]
    pm = config.pluginmanager
    for name in plugins_to_remove:
        if pm.has_plugin(name):
            pm.unregister(name=name)
