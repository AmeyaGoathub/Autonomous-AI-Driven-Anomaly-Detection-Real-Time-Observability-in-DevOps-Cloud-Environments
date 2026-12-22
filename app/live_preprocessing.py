import numpy as np
import joblib
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent

SCALER_PATH = (
    PROJECT_ROOT
    / "outputs"
    / "bitbrains"
    / "bitbrains_scaler.joblib"
)

# Use the scaler from the already-trained Bitbrains model.
scaler = joblib.load(SCALER_PATH)


def transform_live_metrics(
    cpu_util_percent,
    mem_util_percent,
    net_in_bytes_per_sec,
    net_out_bytes_per_sec,
    disk_read_bytes_per_sec,
    disk_write_bytes_per_sec
):
    """
    Convert raw live system metrics into the same five-feature
    representation used by the Bitbrains LSTM pipeline.

    Live network/disk rates arrive from psutil in bytes/sec.
    Bitbrains uses KB/s, so convert bytes/sec to KB/s first.

    Feature order:
        1. cpu_util_percent
        2. mem_util_percent
        3. net_in
        4. net_out
        5. disk_io
    """

    # CPU: direct percentage
    cpu = float(cpu_util_percent)

    # Memory: percentage, constrained to 0-100
    memory = float(np.clip(mem_util_percent, 0, 100))

    # Convert bytes/sec -> KB/sec to match Bitbrains units.
    net_in_kbps = max(float(net_in_bytes_per_sec), 0) / 1024.0
    net_out_kbps = max(float(net_out_bytes_per_sec), 0) / 1024.0

    # Same log1p transformation used during Bitbrains preprocessing.
    net_in = np.log1p(net_in_kbps)
    net_out = np.log1p(net_out_kbps)

    # Convert disk read/write from bytes/sec -> KB/sec.
    disk_read_kbps = max(float(disk_read_bytes_per_sec), 0) / 1024.0
    disk_write_kbps = max(float(disk_write_bytes_per_sec), 0) / 1024.0

    # Bitbrains disk feature = read + write, followed by log1p.
    disk_total_kbps = max(
        disk_read_kbps + disk_write_kbps,
        0
    )

    disk_io = np.log1p(disk_total_kbps)

    features = np.array(
        [[cpu, memory, net_in, net_out, disk_io]],
        dtype=np.float64
    )

    # Apply the existing Bitbrains StandardScaler.
    scaled = scaler.transform(features)

    return scaled.astype(np.float32)[0]
