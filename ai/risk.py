import json
import os
import re
from statistics import mean

# Intent patterns require a request near a credential, not a simple mention.
ASK = r"(?:give|tell|share|provide|confirm|send|read|enter|need|verify|what(?:'s| is)|repeat|disclose|say)\b[^.!?;]{0,48}?"
RULES = [
    (
        "Verification code",
        ASK
        + r"(?:o[. ]?t[. ]?p|one[- ]time (?:code|pass(?:word|code))|(?:verification|security|login|authentication) code)",
        55,
        "A code could authorize a login or transaction.",
        "OTP",
    ),
    (
        "Credentials",
        ASK + r"(?:password|passcode|pin|cvv)",
        55,
        "A password or PIN could give access to your account.",
        "Banking",
    ),
    (
        "Personal information",
        ASK
        + r"(?:bank details|account number|card (?:number|details)|social security|aadhaar|pan number|date of birth)",
        42,
        "These details could be used to impersonate you.",
        "Banking",
    ),
    (
        "Urgency",
        r"immediately|right (?:away|now)|act (?:now|fast)|urgent(?:ly)?|within \w+ minutes|last chance|do it now",
        16,
        "Time pressure can discourage independent verification.",
        None,
    ),
    (
        "Threat",
        r"(?:will|shall|may|going to|has been|is|would).{0,18}(?:block(?:ed)?|suspend(?:ed)?|arrest(?:ed)?|freeze|frozen|closed|deactivated)|legal action|arrest warrant|digital arrest",
        32,
        "A threatened penalty can pressure someone to comply.",
        None,
    ),
    (
        "Bank identity",
        r"(?:from|representing|with) (?:your |the )?(?:\w+ ){0,2}bank",
        12,
        "The caller’s claimed affiliation is unverified.",
        "Banking",
    ),
    (
        "Authority claim",
        r"(?:from|with|representing) (?:the )?(?:police|irs|government|tax department|cbi|rbi)|digital arrest",
        27,
        "Claims of official authority can discourage questions.",
        "Government impersonation",
    ),
    (
        "Payment request",
        r"(?:transfer|wire|send|deposit|pay|buy)\b[^.!?]{0,34}?(?:money|funds|cash|dollars|rupees|fee|gift cards?|bitcoin|crypto|₹?\d+)|safe account",
        42,
        "The requested payment could be difficult to recover.",
        None,
    ),
    (
        "Remote access",
        r"(?:install|download|open|use)\b.{0,28}(?:any ?desk|team ?viewer|remote access|quick ?support)|share your screen",
        51,
        "Remote access may expose private data and controls.",
        "Technical support",
    ),
    (
        "Guaranteed profit",
        r"guaranteed (?:returns?|profit)|double your money|risk[- ]free investment",
        44,
        "Promises of certain returns warrant independent review.",
        "Investment",
    ),
    (
        "Prize claim",
        r"(?:won|claim) (?:a |the |your )?(?:lottery|prize|jackpot)",
        32,
        "Unexpected winnings may be used to solicit fees.",
        "Lottery",
    ),
    (
        "Advance fee",
        r"(?:registration|processing|upfront|training) fee",
        31,
        "Advance charges may be collected without providing a service.",
        None,
    ),
    (
        "Secrecy",
        r"do not tell anyone|keep (?:it|this) secret|don.t hang up",
        22,
        "Isolation can prevent a second opinion.",
        None,
    ),
]
WEIGHTS = json.loads(os.getenv("RISK_WEIGHTS", "{}"))
LOW = int(os.getenv("LOW_MAX", 30))
MID = int(os.getenv("MODERATE_MAX", 70))
if (
    not 0 <= LOW < MID < 100
    or not isinstance(WEIGHTS, dict)
    or any(type(v) != int or not 0 <= v <= 100 for v in WEIGHTS.values())
):
    raise ValueError("Invalid scoring thresholds or weights")


def extract(segments):
    flags = []
    categories = []
    for s in segments:
        for kind, pattern, weight, why, category in RULES:
            for match in re.finditer(r"\b(?:" + pattern + r")\b", s["text"], re.I):
                prefix = re.split(
                    r"[.!?;]|\bbut\b", s["text"][: match.start()].lower()
                )[-1]
                if re.search(
                    r"\b(?:never|not|don.t|won.t|avoid|shouldn.t|no need to)\b.{0,32}$",
                    prefix,
                ):
                    continue
                flags.append(
                    dict(
                        kind=kind,
                        phrase=match.group(),
                        start=s["start"],
                        end=s["end"],
                        severity=WEIGHTS.get(kind, weight),
                        explanation=why,
                    )
                )
                if category:
                    categories.append(category)
    text = " ".join(s["text"] for s in segments).lower()
    category = next(
        (
            cat
            for word, cat in [
                ("digital arrest", "Digital arrest"),
                ("job", "Job"),
                ("loan", "Loan"),
                ("insurance", "Insurance"),
                ("investment", "Investment"),
            ]
            if word in text and flags
        ),
        None,
    )
    return sorted(flags, key=lambda i: i["start"]), category or (
        "OTP" if "OTP" in categories else next(iter(categories), "Other / unknown")
    )


def assess(segments, language, features, flags):
    confidence = mean(s["confidence"] for s in segments) if segments else 0
    if (
        language != "en"
        or features["quality_metadata"]["quality"] == "Poor"
        or confidence < 0.38
        or sum(len(s["text"].split()) for s in segments) < 5
    ):
        return (
            None,
            "Inconclusive",
            "Insufficient evidence. Check audio quality, transcript length and language. Scoring currently supports English only.",
        )
    points = {i["kind"]: i["severity"] for i in flags}
    score = min(100, sum(points.values()))
    return (
        score,
        "Low" if score <= LOW else "Moderate" if score <= MID else "High",
        (
            "Each signal counts once, capped at 100. "
            + ", ".join(f"{k} +{v}" for k, v in points.items())
        )
        if points
        else "No configured request or pressure patterns matched this transcript.",
    )
