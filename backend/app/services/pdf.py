from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate


def pdf(d):
    buf = BytesIO()
    styles = getSampleStyleSheet()
    items = []

    def add(text, style="BodyText"):
        items.append(Paragraph(escape(str(text)), styles[style]))

    r = d["report"]
    add("CallSentry | Call analysis", "Title")
    add(d["file_name"])
    add(
        f"{d['risk_level']} · {d['risk_score'] if d['risk_score'] != None else 'Unscored'} · {d['scam_category']}",
        "Heading2",
    )
    for k in ["summary", "risk_explanation", "limitations"]:
        add(r[k])
    add("Next steps", "Heading2")
    for t in r["recommendations"]:
        add(t)
    add("Evidence", "Heading2")
    for i in d["flags"]:
        add(f"{i['start']:.1f}s · {i['kind']} · {i['phrase']} — {i['explanation']}")
    add("Acoustic context", "Heading2")
    for k, v in d["metrics"].items():
        if k not in ("id", "analysis_id", "additional_features"):
            add(f"{k.replace('_', ' ')} · {v}")
    add("Transcript", "Heading2")
    for i in d["segments"]:
        add(f"{i['start']:.1f}s · {i['text']}")
    SimpleDocTemplate(buf).build(items)
    return buf.getvalue()
