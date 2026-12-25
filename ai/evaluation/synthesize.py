import ctypes as c
from pathlib import Path

import espeakng_loader as loader
import numpy as np
from scipy.signal import resample_poly

lib = c.CDLL(str(loader.get_library_path()))
sr = lib.espeak_Initialize(2, 0, str(Path(loader.get_data_path()).parent).encode(), 0)
chunks = []


@c.CFUNCTYPE(c.c_int, c.POINTER(c.c_short), c.c_int, c.c_void_p)
def collect(data, n, events):
    if n:
        chunks.append(np.ctypeslib.as_array(data, shape=(n,)).copy())
    return 0


lib.espeak_SetSynthCallback(collect)


def synth(text, voice):
    chunks.clear()
    assert lib.espeak_SetVoiceByName(voice.encode()) == 0
    data = text.encode()
    assert lib.espeak_Synth(data, len(data) + 1, 0, 1, 0, 1, None, None) == 0
    return resample_poly(np.concatenate(chunks).astype("float32") / 32768, 16000, sr)


if __name__ == "__main__":
    import soundfile as sf

    sf.write(
        ".local/demo.wav",
        synth(
            "Hello, I am calling from your bank. Your account will be blocked immediately. Please tell me your password right now.",
            "en-us",
        ),
        16000,
    )
