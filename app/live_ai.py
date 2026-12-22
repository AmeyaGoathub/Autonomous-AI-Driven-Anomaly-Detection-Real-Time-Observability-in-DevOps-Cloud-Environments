import numpy as np
from pathlib import Path
from collections import deque
from tensorflow import keras


PROJECT_ROOT = Path(__file__).resolve().parent.parent

MODEL_PATH = (
    PROJECT_ROOT
    / "outputs"
    / "bitbrains"
    / "lstm_model"
    / "lstm_autoencoder.keras"
)

# Validation-derived threshold from the final Bitbrains LSTM experiment.
ANOMALY_THRESHOLD = 0.277209

SEQUENCE_LENGTH = 12
FEATURE_COUNT = 5

# Rolling buffer: newest samples are added to the right.
sequence_buffer = deque(maxlen=SEQUENCE_LENGTH)

# Load the already-trained model.
model = keras.models.load_model(MODEL_PATH)


def add_sample(scaled_features):
    """
    Add one scaled 5-feature observation to the rolling sequence.

    Returns:
        None until 12 observations are available.
        Otherwise returns an inference result dictionary.
    """

    values = np.asarray(scaled_features, dtype=np.float32)

    if values.shape != (FEATURE_COUNT,):
        raise ValueError(
            f"Expected {FEATURE_COUNT} features, got shape {values.shape}"
        )

    sequence_buffer.append(values)

    if len(sequence_buffer) < SEQUENCE_LENGTH:
        return None

    sequence = np.asarray(sequence_buffer, dtype=np.float32)
    sequence = np.expand_dims(sequence, axis=0)

    reconstruction = model.predict(sequence, verbose=0)

    reconstruction_error = float(
        np.mean(np.square(sequence - reconstruction))
    )

    is_anomaly = reconstruction_error > ANOMALY_THRESHOLD

    return {
        "reconstruction_error": reconstruction_error,
        "threshold": ANOMALY_THRESHOLD,
        "status": "ANOMALY" if is_anomaly else "NORMAL",
        "sequence_length": SEQUENCE_LENGTH
    }


def get_buffer_status():
    """
    Return the current rolling-buffer status.
    """

    return {
        "samples_collected": len(sequence_buffer),
        "samples_required": SEQUENCE_LENGTH,
        "ready_for_inference": len(sequence_buffer) >= SEQUENCE_LENGTH
    }
