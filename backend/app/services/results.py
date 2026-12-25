"""Mapping between AI outputs, BSON documents and the existing React API."""

import os
import re

from ..models.acoustic import Acoustic
from ..models.indicator import Indicator
from ..models.report import Report
from ..models.transcript import Segment
from ..repositories.acoustic_repository import AcousticRepository
from ..repositories.indicator_repository import IndicatorRepository
from ..repositories.report_repository import ReportRepository
from ..repositories.transcript_repository import TranscriptRepository


def redact(text):
    text = re.sub(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", "[email]", text)
    text = re.sub(r"(?<!\w)\+?\d(?:[ .()\-]*\d){3,}(?!\w)", "[number]", text)
    return re.sub(
        r"(?i)\b(password|passcode|pin|otp|verification code)\s*(?:is\b|[:=])\s*\S+",
        r"\1 [redacted]",
        text,
    )


def make_segments(rows):
    return [
        Segment(
            segment_id=f"seg_{i:06d}",
            speaker=r.get("speaker_label"),
            start_time=r["start"],
            end_time=r["end"],
            text=redact(r["text"]),
            confidence=r.get("confidence"),
        )
        for i, r in enumerate(rows)
    ]


def make_flags(refs, segments, flags):
    items = []
    for f in flags:
        phrase = redact(f["phrase"])
        segment = next(
            (
                s
                for s in segments
                if s.start_time == f["start"]
                and s.end_time == f["end"]
                and phrase in s.text
            ),
            None,
        )
        if not segment:
            raise ValueError("Missing transcript evidence")
        weight = f["severity"]
        items.append(
            Indicator(
                **refs,
                segment_id=segment.segment_id,
                indicator_type=f["kind"],
                category={
                    "Verification code": "otp_request",
                    "Credentials": "password_request",
                    "Personal information": "bank_details",
                    "Threat": "threat",
                    "Bank identity": "impersonation",
                    "Authority claim": "impersonation",
                    "Remote access": "remote_access",
                    "Urgency": "urgency",
                    "Guaranteed profit": "investment_fraud",
                    "Payment request": "payment_request",
                }.get(f["kind"], "financial_manipulation")
                if "digital arrest" not in phrase.lower()
                else "digital_arrest",
                suspicious_phrase=phrase,
                start_time=f["start"],
                end_time=f["end"],
                severity="high"
                if weight >= 40
                else "moderate"
                if weight >= 20
                else "low",
                points=weight,
                explanation=f["explanation"],
            )
        )
    return items


def acoustic_doc(refs, m):
    e = m["additional_features"]
    count = e.get("Pauses ≥ 300 ms", 0)
    return Acoustic(
        **refs,
        quality_metadata={
            **m["quality_metadata"],
            "recording_quality": m["quality_metadata"]["quality"],
            "background_noise": None,
        },
        observations=[
            dict(
                feature="voice_activity",
                observation=f"{e.get('Voice activity (%)')}% active frames",
                interpretation="Context only. No acoustic risk points.",
            )
        ],
        features=dict(
            mean_pitch_hz=m["mean_pitch"],
            pitch_std_hz=m["pitch_variation"],
            speech_rate_wpm=m["speech_rate"],
            rms_energy=m["rms_energy"],
            zero_crossing_rate=e.get("Zero crossing rate"),
            spectral_centroid=e.get("Centroid (Hz)"),
            spectral_bandwidth=e.get("Bandwidth (Hz)"),
            spectral_rolloff=e.get("Rolloff (Hz)"),
            mean_pause_duration_seconds=m["pause_duration"] / count if count else None,
            pause_count=count,
            pause_duration=m["pause_duration"],
            jitter=m["jitter"],
            shimmer=m["shimmer"],
            mfcc_mean=m["mfcc_features"],
            mfcc_std=m.get("mfcc_std"),
            additional=e,
        ),
    )


async def save_results(
    d, session, j, segments, flags, metrics, language, metadata, narrative
):
    refs = dict(analysis_id=j.id, user_id=j.user_id)
    items = make_flags(refs, segments, flags)
    features = acoustic_doc(refs, metrics)
    ai = narrative["summary"].startswith("AI interpretation")
    report = Report(
        **refs,
        risk_level=j.risk_level,
        risk_score=j.risk_score,
        scam_category=j.scam_category,
        summary=redact(narrative["summary"]),
        risk_explanation=narrative["risk_explanation"],
        key_findings=list(dict.fromkeys(i.indicator_type for i in items)),
        recommendations=narrative["recommendations"],
        limitations=[narrative["limitations"]],
        generation_metadata=dict(
            provider="openai" if ai else "local",
            model=os.getenv("OPENAI_MODEL", "gpt-4o-mini") if ai else "rules-v1",
            prompt_version="1.0",
        ),
    )
    await TranscriptRepository(d).save(
        j.user_id, j.id, language, segments, metadata, session
    )
    await AcousticRepository(d).add(features, session)
    await IndicatorRepository(d).save(items, segments, session)
    await ReportRepository(d).add(report, session)


async def read_results(d, j):
    refs = dict(user_id=j.user_id, analysis_id=j.id)
    parts = await TranscriptRepository(d).read(j.user_id, j.id)
    a = await AcousticRepository(d).find(refs)
    r = await ReportRepository(d).find(refs)
    if not parts or not a or not r:
        from fastapi import HTTPException

        raise HTTPException(404, "Report unavailable.")
    m = a.features
    return dict(
        language=parts[0].language,
        linguistic_context=parts[0].quality_metadata.get("context"),
        segments=[
            dict(
                id=s.segment_id,
                start=s.start_time,
                end=s.end_time,
                text=s.text,
                speaker_label=s.speaker,
                confidence=s.confidence,
            )
            for part in parts
            for s in part.segments
        ],
        flags=[
            dict(
                id=str(i["_id"]),
                start=i["start_time"],
                end=i["end_time"],
                kind=i["indicator_type"],
                phrase=i["suspicious_phrase"],
                severity=i["points"],
                explanation=i["explanation"],
            )
            async for i in d.scam_indicators.find(refs).sort("start_time", 1)
        ],
        metrics=dict(
            mean_pitch=m.mean_pitch_hz,
            pitch_variation=m.pitch_std_hz,
            speech_rate=m.speech_rate_wpm,
            rms_energy=m.rms_energy,
            pause_duration=m.pause_duration,
            mfcc_features=m.mfcc_mean,
            jitter=m.jitter,
            shimmer=m.shimmer,
            additional_features=m.additional,
            quality_metadata=a.quality_metadata,
        ),
        report=dict(
            summary=r.summary,
            risk_explanation=r.risk_explanation,
            recommendations=r.recommendations,
            limitations=" ".join(r.limitations),
            generation_metadata=r.generation_metadata,
        ),
    )
