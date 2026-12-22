from fastapi import FastAPI
from datetime import datetime, timezone
import psutil
import time

from prometheus_client import Gauge, generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response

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

# Prometheus metrics
cpu_gauge = Gauge(
    "devops_cpu_util_percent",
    "Current CPU utilization percentage"
)

memory_gauge = Gauge(
    "devops_memory_util_percent",
    "Current memory utilization percentage"
)

net_in_gauge = Gauge(
    "devops_net_in_bytes_per_sec",
    "Current network receive rate in bytes per second"
)

net_out_gauge = Gauge(
    "devops_net_out_bytes_per_sec",
    "Current network transmit rate in bytes per second"
)

disk_read_gauge = Gauge(
    "devops_disk_read_bytes_per_sec",
    "Current disk read rate in bytes per second"
)

disk_write_gauge = Gauge(
    "devops_disk_write_bytes_per_sec",
    "Current disk write rate in bytes per second"
)

reconstruction_error_gauge = Gauge(
    "devops_reconstruction_error",
    "Latest LSTM Autoencoder reconstruction error"
)

anomaly_status_gauge = Gauge(
    "devops_anomaly_status",
    "Latest anomaly status: 1 for anomaly, 0 for normal"
)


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

    cpu = psutil.cpu_percent(interval=1)
    memory = psutil.virtual_memory().percent
    net_in = round(net_in_rate, 2)
    net_out = round(net_out_rate, 2)
    disk_read = round(disk_read_rate, 2)
    disk_write = round(disk_write_rate, 2)

    # Update Prometheus infrastructure metrics
    cpu_gauge.set(cpu)
    memory_gauge.set(memory)
    net_in_gauge.set(net_in)
    net_out_gauge.set(net_out)
    disk_read_gauge.set(disk_read)
    disk_write_gauge.set(disk_write)

    return {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "cpu_util_percent": cpu,
        "mem_util_percent": memory,
        "net_in_bytes_per_sec": net_in,
        "net_out_bytes_per_sec": net_out,
        "disk_read_bytes_per_sec": disk_read,
        "disk_write_bytes_per_sec": disk_write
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

@app.get("/metrics/prometheus")
def prometheus_metrics():
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )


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

    # Update Prometheus AI metrics when LSTM inference is ready
    if result is not None:
        reconstruction_error_gauge.set(
            result["reconstruction_error"]
        )
        anomaly_status_gauge.set(
            1 if result["status"] == "ANOMALY" else 0
        )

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
