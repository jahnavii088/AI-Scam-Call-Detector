import os
from functools import lru_cache
from io import BytesIO

import av
import numpy as np
from scipy.signal import butter, sosfilt

SR = 16000
MODEL = os.getenv("WHISPER_MODEL", "base")
LIMIT = int(os.getenv("MAX_SECONDS", "900"))


def decode(data, extension):
    with av.open(
        BytesIO(data),
        options={
            "protocol_whitelist": "pipe",
            "format_whitelist": "wav,mp3,mov,mp4,m4a,3gp,3g2,mj2",
        },
    ) as c:
        if {"wav": "wav", "mp3": "mp3", "m4a": "mov"}[
            extension
        ] not in c.format.name.split(",") or len(c.streams.audio) != 1:
            raise ValueError()
        resampler = av.AudioResampler(format="flt", layout="mono", rate=SR)
        chunks = []
        count = 0
        for frame in c.decode(audio=0):
            for block in resampler.resample(frame):
                count += block.samples
                if count > LIMIT * SR:
                    raise ValueError()
                chunks.append(block.to_ndarray().ravel())
        chunks.extend(b.to_ndarray().ravel() for b in resampler.resample(None))
        audio = np.concatenate(chunks)
        if not SR <= len(audio) <= LIMIT * SR or not np.isfinite(audio).all():
            raise ValueError()
        return audio


def prepare(raw):
    x = sosfilt(butter(2, 75, "highpass", fs=SR, output="sos"), raw)
    return (x / max(0.02, float(np.max(abs(x))))).astype("float32")


@lru_cache(maxsize=1)
def model():
    from faster_whisper import WhisperModel

    return WhisperModel(MODEL, device="cpu", compute_type="int8", cpu_threads=3)


def transcribe(x, language):
    if np.max(abs(x)) < 0.01:
        return [], "unknown", 0.0
    iterator, info = model().transcribe(
        x,
        language=None if language == "auto" else language,
        beam_size=3,
        condition_on_previous_text=False,
        word_timestamps=True,
    )
    segments = []
    for s in iterator:
        if s.text.strip():
            segments.append(
                dict(
                    start=float(s.start),
                    end=float(s.end),
                    text=s.text.strip(),
                    confidence=round(
                        float(np.exp(min(0, s.avg_logprob)) * (1 - s.no_speech_prob)), 3
                    ),
                )
            )
    return segments, info.language, float(info.language_probability)


def acoustic(raw, x, words):
    import librosa
    import opensmile
    import parselmouth as pm
    from parselmouth.praat import call

    sound = pm.Sound(x, SR)
    pitch = sound.to_pitch().selected_array["frequency"]
    voiced = pitch[pitch > 0]
    duration = len(x) / SR
    rms = librosa.feature.rms(y=x, frame_length=640, hop_length=320)[0]
    active = rms > max(0.008, np.percentile(rms, 90) * 0.1)
    edges = np.flatnonzero(np.diff(np.r_[False, ~active, False].astype(int)))
    pauses = [
        (b - a) * 0.02
        for a, b in edges.reshape(-1, 2)
        if a and b < len(active) and b - a >= 15
    ]
    clip = float(np.mean(abs(raw) >= 0.999))
    quality = (
        "Poor"
        if clip > 0.1
        or np.max(abs(raw)) < 0.003
        or len(voiced) < 40
        or active.mean() < 0.04
        else "Usable"
    )
    jitter = shimmer = None
    if quality == "Usable" and duration >= 3:
        pulses = call(sound, "To PointProcess (periodic, cc)", 75, 500)
        args = (0, 0, 0.0001, 0.02, 1.3)
        jitter = call(pulses, "Get jitter (local)", *args)
        shimmer = call([sound, pulses], "Get shimmer (local)", *args, 1.6)

    def num(v):
        return round(float(v), 5) if np.isfinite(v) else None

    extra = {
        "Voice activity (%)": num(100 * active.mean()),
        "Voiced frames (%)": num(100 * (pitch > 0).mean()),
        "Pauses ≥ 300 ms": len(pauses),
        "Pauses / min": num(len(pauses) * 60 / duration),
        "Zero crossing rate": num(librosa.feature.zero_crossing_rate(x).mean()),
    }
    # Bound spectral memory on long recordings.
    blocks = np.array_split(x, max(1, int(np.ceil(duration / 30))))
    mfcc = []
    values = []
    for block in blocks:
        mfcc.append(librosa.feature.mfcc(y=block, sr=SR, n_mfcc=13))
        values.append(
            [
                f(y=block, sr=SR).mean()
                for f in (
                    librosa.feature.spectral_centroid,
                    librosa.feature.spectral_bandwidth,
                    librosa.feature.spectral_rolloff,
                )
            ]
        )
    extra.update(
        zip(
            ["Centroid (Hz)", "Bandwidth (Hz)", "Rolloff (Hz)"],
            map(num, np.mean(values, axis=0)),
        )
    )
    if duration >= 2 and len(voiced):
        smile = opensmile.Smile(
            feature_set=opensmile.FeatureSet.eGeMAPSv02,
            feature_level=opensmile.FeatureLevel.Functionals,
        )
        result = smile.process_signal(x, SR)
        extra["Mean loudness (sone)"] = num(result["loudness_sma3_amean"].iloc[0])
    extra["energy"] = [num(a.mean()) for a in np.array_split(rms, min(80, len(rms)))]
    return dict(
        mean_pitch=num(voiced.mean()) if len(voiced) else None,
        pitch_variation=num(voiced.std()) if len(voiced) else None,
        speech_rate=num(words * 60 / duration),
        rms_energy=num(np.sqrt(np.mean(raw**2))),
        pause_duration=num(sum(pauses)),
        mfcc_features=list(map(num, np.concatenate(mfcc, axis=1).mean(axis=1))),
        mfcc_std=list(map(num, np.concatenate(mfcc, axis=1).std(axis=1))),
        jitter=num(jitter) if jitter else None,
        shimmer=num(shimmer) if shimmer else None,
        additional_features=extra,
        quality_metadata={"quality": quality, "clipping": num(clip)},
    )
