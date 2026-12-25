"""Small reproducible synthetic stress test. Never use fitted models for production scoring."""

import csv
import json
import re
import time
from pathlib import Path

import numpy as np
from jiwer import wer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import StandardScaler

from ai import risk, speech

from .synthesize import synth


def clean(t):
    return re.sub(r"[^\w\s]", "", t.lower())


rows = list(csv.DictReader(open("datasets/scripts.csv")))
assert len(set(r["text"] for r in rows)) == len(rows)
for voice in set(r["voice"] for r in rows):
    assert len({r["split"] for r in rows if r["voice"] == voice}) == 1
rng = np.random.default_rng(17)
for idx, r in enumerate(rows):
    raw = synth(r["text"], r["voice"])
    r["noise"] = idx % 4 in (1, 2)
    if r["noise"]:
        raw += rng.normal(0, 0.006, len(raw))
    lang = r["voice"][:2]
    t = time.perf_counter()
    x = speech.prepare(raw)
    segments, _, _ = speech.transcribe(x, lang)
    text = " ".join(i["text"] for i in segments)
    features = speech.acoustic(raw, x, len(text.split()))
    flags, category = risk.extract(segments)
    score, level, _ = risk.assess(segments, lang, features, flags)
    r.update(
        seconds=round(time.perf_counter() - t, 3),
        asr=text,
        wer=wer(clean(r["text"]), clean(text)),
        score=score,
        level=level,
        flags=flags,
        interval=[0, len(x) / 16000],
        features=[
            features[k] or 0
            for k in (
                "mean_pitch",
                "pitch_variation",
                "speech_rate",
                "rms_energy",
                "pause_duration",
            )
        ]
        + features["mfcc_features"],
    )
Path("docs/predictions.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2))
english = [r for r in rows if r["voice"].startswith("en")]
train = [r for r in english if r["split"] == "train"]
tf = TfidfVectorizer(ngram_range=(1, 2)).fit([r["asr"] for r in train])
sc = StandardScaler().fit([r["features"] for r in train])


def matrices(batch):
    text = tf.transform([r["asr"] for r in batch]).toarray()
    audio = sc.transform([r["features"] for r in batch])
    return [text, audio, np.hstack([text, audio])]


def labels(batch):
    return [int(r["scam"]) for r in batch]


def measure(y, p, prob):
    tn, fp, fn, tp = confusion_matrix(y, p, labels=[0, 1]).ravel()
    return [
        round(float(v), 3)
        for v in (
            accuracy_score(y, p),
            precision_score(y, p, zero_division=0),
            recall_score(y, p),
            f1_score(y, p),
            roc_auc_score(y, prob),
            fp / (tn + fp),
            fn / (tp + fn),
        )
    ] + [str([int(n) for n in (tn, fp, fn, tp)])]


results = {}
for split in ["validation", "test"]:
    b = [r for r in english if r["split"] == split]
    for name, a, z in zip(["Text", "Audio", "Combined"], matrices(train), matrices(b)):
        model = LogisticRegression().fit(a, labels(train))
        results[split + " " + name] = measure(
            labels(b), model.predict(z), model.predict_proba(z)[:, 1]
        )
    scored = [r for r in b if r["score"] is not None]
    if len(set(labels(scored))) == 2:
        results[split + " rules"] = measure(
            labels(scored),
            [r["score"] > 30 for r in scored],
            [r["score"] for r in scored],
        )
    print(
        split,
        "scored",
        len(scored),
        len(b),
        "WER",
        np.mean([r["wer"] for r in b]),
        "median latency",
        np.median([r["seconds"] for r in b]),
    )
    print(
        "positive phrase matches",
        sum(
            bool(r["phrase"])
            and r["phrase"] in " ".join(f["phrase"].lower() for f in r["flags"])
            for r in b
        ),
    )
print(json.dumps(results))
print([(r["voice"], r["wer"]) for r in rows[-2:]])
