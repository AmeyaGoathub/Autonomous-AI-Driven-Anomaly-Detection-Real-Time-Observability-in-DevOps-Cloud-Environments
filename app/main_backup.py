from fastapi import FastAPI
from datetime import datetime, timezone
import psutil
import time

from app.live_preprocessing import transform_live_metrics
from app.live_ai import add_sample, get_buffer_status


app = FastAPI(
    title="AI DevOps Anomaly Detection",
    description="Live telemetry and AI anomaly detection service",
    version="1.0.0"
)


_previous_network = psutil.net_io_counters()
_previous_disk = psutil.disk_io_counters()
_previous_time = time.time()


def collect_metrics():
    global _previous_network, _previous_disk, _previous_time

    current_network = psutil.net_io_counters()
    current_disk = psutil.disk_io_counters()
    current_time = time.time()

    elapsed = max(current_time - _previous_time, 0.001)

    net_in_rate = max(
        current_network.bytes_recv - _previous_network.bytes_recv,
        0
    ) / elapsed

    net_out_rate = max(
        current_network.bytes_sent - _previous_network.bytes_sent,
        0
    ) / elapsed

    disk_read_rate = max(
        current_disk.read_bytes - _previous_disk.read_bytes,
        0
    ) / elapsed

    disk_write_rate = max(
        current_disk.write_bytes - _previous_disk.write_bytes,
        0
    ) / elapsed

    _previous_network = current_network
    _previous_disk = current_disk
    _previous_time = current_time

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cpu_util_percent": psutil.cpu_percent(interval=1),
        "mem_util_percent": psutil.virtual_memory().percent,
        "net_in_bytes_per_sec": round(net_in_rate, 2),
        "net_out_bytes_per_sec": round(net_out_rate, 2),
        "disk_read_bytes_per_sec": round(disk_read_rate, 2),
        "disk_write_bytes_per_sec": round(disk_write_rate, 2)
    }


@app.get("/")
def root():
    return {
        "service": "AI DevOps Anomaly Detection",
        "status": "running",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }


@app.get("/metrics")
def metrics():
    return collect_metrics()


@app.get("/ai")
def ai_detection():
    data = collect_metrics()

    scaled_features = transform_live_metrics(
        data["cpu_util_percent"],
        data["mem_util_percent"],
        data["net_in_bytes_per_sec"],
        data["net_out_bytes_per_sec"],
        data["disk_read_bytes_per_sec"],
        data["disk_write_bytes_per_sec"]
    )

    result = add_sample(scaled_features)
    buffer_status = get_buffer_status()

    response = {
        "timestamp": data["timestamp"],
        "metrics": data,
        "buffer": buffer_status
    }

    if result is None:
        response["ai"] = {
            "status": "BUFFERING",
            "message": "Collecting samples before LSTM inference"
        }
    else:
        response["ai"] = result

    return response
