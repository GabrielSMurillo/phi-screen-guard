import os
import subprocess
import sys


def test_telemetry_is_off_before_the_runtime_loads():
    code = (
        "import sys, os, phi_screen_guard\n"
        "assert 'onnxruntime' not in sys.modules\n"
        "assert os.environ['ORT_DISABLE_TELEMETRY'] == '1'\n"
        "import phi_screen_guard.guard"
    )
    env = {k: v for k, v in os.environ.items() if k != "ORT_DISABLE_TELEMETRY"}
    subprocess.run([sys.executable, "-c", code], env=env, check=True)
