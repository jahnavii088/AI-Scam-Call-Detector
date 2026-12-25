from .base import Model, Result


class Features(Model):
    mean_pitch_hz: float | None
    pitch_std_hz: float | None
    speech_rate_wpm: float | None
    rms_energy: float | None
    zero_crossing_rate: float | None
    spectral_centroid: float | None
    spectral_bandwidth: float | None
    spectral_rolloff: float | None
    mean_pause_duration_seconds: float | None
    pause_count: int
    pause_duration: float
    jitter: float | None
    shimmer: float | None
    mfcc_mean: list[float | None]
    mfcc_std: list[float | None] | None = None
    additional: dict


class Acoustic(Result):
    feature_extractor_version: str = "1.0.0"
    features: Features
    observations: list[dict[str, str]]
    quality_metadata: dict
