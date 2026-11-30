import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from lab_kernels import gpu_env  # noqa: E402,F401

SIM = gpu_env.SIMULATED


def big(full, sim):
    """Handout size on a real GPU, reduced size under the simulator."""
    return full if not SIM else sim
