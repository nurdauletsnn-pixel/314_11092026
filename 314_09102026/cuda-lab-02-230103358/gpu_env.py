"""
gpu_env.py - choose between a real NVIDIA GPU and the Numba CUDA *simulator*.

Import this module BEFORE `from numba import cuda`.

* Real GPU (Colab T4, Windows/Linux with NVIDIA driver): kernels run on the GPU with the
  full problem sizes from the handout.
* No NVIDIA driver (e.g. MacBook): NUMBA_ENABLE_CUDASIM=1 is set automatically; kernels run
  in the pure-Python simulator with SMALLER sizes (the simulator executes every CUDA thread
  as a Python thread). Set CUDA_LAB_FULL=1 to force the full sizes anyway (very slow).
"""
import os
import shutil
import ctypes.util


def _driver_present() -> bool:
    if shutil.which("nvidia-smi"):
        return True
    return bool(ctypes.util.find_library("cuda") or ctypes.util.find_library("nvcuda"))


if "NUMBA_ENABLE_CUDASIM" not in os.environ and not _driver_present():
    os.environ["NUMBA_ENABLE_CUDASIM"] = "1"

SIMULATED = os.environ.get("NUMBA_ENABLE_CUDASIM") == "1"
FULL = (not SIMULATED) or os.environ.get("CUDA_LAB_FULL") == "1"


def scale(full, sim):
    """Return the handout size on a real GPU, the reduced size in the simulator."""
    return full if FULL else sim


def device_info() -> dict:
    """Name / compute capability of the device that actually runs the kernels."""
    if SIMULATED:
        return {"name": "NONE - Numba CUDA simulator (no NVIDIA GPU on this machine)",
                "cc": "n/a (simulated)", "sms": "n/a", "simulated": True}
    from numba import cuda
    d = cuda.get_current_device()
    name = d.name.decode("utf-8") if isinstance(d.name, bytes) else str(d.name)
    cc = f"{d.compute_capability[0]}.{d.compute_capability[1]}"
    return {"name": name, "cc": cc, "sms": getattr(d, "MULTIPROCESSOR_COUNT", "n/a"),
            "simulated": False}
