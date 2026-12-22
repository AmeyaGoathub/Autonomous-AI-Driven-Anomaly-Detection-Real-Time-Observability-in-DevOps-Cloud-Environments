import time
import requests

from app.live_preprocessing import transform_live_metrics
from app.live_ai import add_sample


URL = "http://127.0.0.1:8000/metrics"

print("Collecting live metrics...")
print("12 samples are required before LSTM inference starts.\n")

for i in range(12):
    data = requests.get(URL, timeout=10).json()

    scaled = transform_live_metrics(
        data["cpu_util_percent"],
        data["mem_util_percent"],
        data["net_in_bytes_per_sec"],
        data["net_out_bytes_per_sec"],
        data["disk_read_bytes_per_sec"],
        data["disk_write_bytes_per_sec"],
    )

    result = add_sample(scaled)

    print(
        f"Sample {i+1:02d} | "
        f"CPU={data['cpu_util_percent']:.1f}% | "
        f"MEM={data['mem_util_percent']:.1f}% | "
        f"AI={result if result else 'buffering'}"
    )

    time.sleep(1)

print("\nLive inference test completed.")
