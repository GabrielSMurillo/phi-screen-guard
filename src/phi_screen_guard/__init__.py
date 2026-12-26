"""Set before ONNX Runtime loads: its official builds send usage events to Microsoft by default.

Turning them off through its Python API is too late, because it has already sent one by then.
"""

import os

os.environ["ORT_DISABLE_TELEMETRY"] = "1"
