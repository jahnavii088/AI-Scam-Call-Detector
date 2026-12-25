"""Optional local transformers. Only coarse labels leave this module."""

import logging
import os
from collections import Counter
from functools import lru_cache


@lru_cache(maxsize=2)
def load(task, path):
    from transformers import pipeline

    return pipeline(task, model=path, device=-1, trust_remote_code=False)


def analyze(segments, flags):
    if not os.getenv("INTENT_MODEL") or not os.getenv("NER_MODEL"):
        return None
    try:
        ner = load("ner", os.environ["NER_MODEL"])
        nli = load("zero-shot-classification", os.environ["INTENT_MODEL"])
        types = Counter()
        for s in segments:
            types.update(
                e["entity_group"] for e in ner(s["text"], aggregation_strategy="simple")
            )
        times = {f["start"] for f in flags}
        excerpts = [s for s in segments if s["start"] in times] or segments
        if not excerpts:
            return None
        passage = " ".join(s["text"] for s in excerpts[:6])[:1200]
        result = nli(
            passage,
            candidate_labels=[
                "requesting sensitive information",
                "requesting a payment",
                "offering technical help",
                "giving safety advice",
                "ordinary conversation",
            ],
        )
        return dict(
            intent=result["labels"][0],
            entities=dict(types),
            starts=[s["start"] for s in excerpts[:6]],
        )
    except Exception as e:
        logging.warning("Optional language models unavailable (%s)", type(e).__name__)
        return None
