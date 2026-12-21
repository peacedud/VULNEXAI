from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

pdfmetrics.registerFont(TTFont("Vera", "Vera.ttf"))
pdfmetrics.registerFont(TTFont("VeraBold", "VeraBd.ttf"))
import csv, io, json
from html import escape
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    PageBreak,
    HRFlowable,
)

MIME = {
    "pdf": "application/pdf",
    "csv": "text/csv",
    "md": "text/markdown",
    "json": "application/json",
    "sarif": "application/sarif+json",
}


def sections(doc):
    yield "Executive summary", doc["summary"] + " " + doc["description"]
    yield "Scope and authorization", doc["scope"]
    yield "Methodology and coverage", doc["method"] + " " + doc["coverage"]
    yield "Tools", doc["tools"]
    yield (
        "Severity distribution",
        "   /   ".join(k + " " + str(n) for k, n in doc["severity"].items())
        or "No selected findings.",
    )
    for i, f in enumerate(doc["findings"], 1):
        yield (
            str(i).zfill(2) + "   " + f["title"],
            f["severity"]
            + "   /   "
            + f["state"]
            + "   /   Confidence "
            + f["confidence"],
        )
        yield (
            "Classification",
            " · ".join(str(f[k]) for k in ("source", "rule", "cwe", "cve") if f[k])
            + "   /   "
            + f["justification"],
        )
        yield (
            "Component",
            f["component"] + (" at line " + str(f["line"]) if f["line"] else ""),
        )
        yield (
            "Evidence",
            json.dumps(f["evidence"], ensure_ascii=False)
            if f["evidence"]
            else "Redacted by reviewer.",
        )
        yield "Review", f["review"] or "No review notes included."
        yield "Impact", f["impact"]
        yield "Remediation", f["recommendation"] + " " + f["advice"]
    yield "Limitations", doc["limitations"]
    yield "References", doc["references"]
    yield "Conclusion", doc["conclusion"]


def pdf(doc):
    buf = io.BytesIO()
    paper = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=48,
        rightMargin=48,
        topMargin=80,
        bottomMargin=62,
        title="VULNEX AI | Assessment",
    )

    def decorate(c, p):
        c.setFillColor(HexColor("#111111"))
        c.setFont("VeraBold", 15)
        c.drawString(52, 795, "VULNEX AI")
        c.setFillColor(HexColor("#E53935"))
        c.rect(148, 795, 5, 5, fill=1, stroke=0)
        c.setFont("Courier", 9)
        c.setFillColor(HexColor("#444444"))
        c.drawRightString(
            543, 795, "PRIVATE    /    " + ("REVIEWED" if doc["reviewed"] else "DRAFT")
        )
        c.setStrokeColor(HexColor("#CCCCCC"))
        c.line(52, 780, 543, 780)
        c.line(52, 51, 543, 51)
        c.drawString(52, 33, doc["assessment"])
        c.drawRightString(543, 33, str(p.page).zfill(2))

    def para(value, size=11, font="Vera", color="#252525", keep=False):
        return Paragraph(
            escape(str(value)),
            ParagraphStyle(
                "vx",
                fontName=font,
                fontSize=size,
                leading=size * 1.28,
                textColor=HexColor(color),
                spaceAfter=7,
                keepWithNext=keep,
                splitLongWords=True,
            ),
        )

    story = [
        Spacer(1, 52),
        para(
            "SECURITY REVIEW    /    " + doc["status"].upper(), 11, "Courier", "#C42824"
        ),
        Spacer(1, 12),
        para("Assessment", 54, "VeraBold"),
        para("report.", 54, "VeraBold", "#E53935"),
        Spacer(1, 42),
    ]
    for k in ["researcher", "assessment", "date", "target", "project"]:
        story.extend(
            [
                para(k.upper(), 9, "Courier", "#616161", True),
                para(doc[k] or "Unspecified", 13, "VeraBold"),
                Spacer(1, 7),
            ]
        )
    story.append(PageBreak())
    for name, value in sections(doc):
        if name[:2].isdigit():
            story.extend(
                [
                    Spacer(1, 12),
                    HRFlowable(width="100%", color=HexColor("#E53935"), spaceAfter=8),
                ]
            )
        story.extend(
            [
                para(
                    name,
                    15 if not name[:2].isdigit() else 20,
                    "VeraBold",
                    "#111111",
                    True,
                ),
                para(value),
                Spacer(1, 7),
            ]
        )
    paper.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return buf.getvalue()


def format_report(doc, fmt):
    if fmt == "pdf":
        return pdf(doc)
    if fmt == "md":

        def clean(s):
            return (
                escape(s)
                .replace("\\", "\\\\")
                .replace("[", "\\[")
                .replace(chr(96), "\\" + chr(96))
                .replace("\n", " ")
            )

        rows = ["# VULNEX AI  /  Security review"] + [
            f"**{k.title()}**  {clean(str(doc[k]))}"
            for k in (
                "status",
                "assessment",
                "project",
                "target",
                "researcher",
                "date",
                "reviewed",
            )
        ]
        for name, value in sections(doc):
            rows.extend(["## " + clean(name), clean(value)])
        return "\n\n".join(rows).encode()
    if fmt == "csv":
        buf = io.StringIO()
        cols = [
            "id",
            "title",
            "rule",
            "severity",
            "justification",
            "component",
            "line",
            "source",
            "cwe",
            "cve",
            "confidence",
            "state",
            "impact",
            "recommendation",
            "advice",
            "review",
            "evidence",
        ]
        writer = csv.writer(buf)
        writer.writerow(cols)
        for item in doc["findings"]:
            values = [str(item[k] or "") for k in cols]
            writer.writerow(
                [
                    "'" + x if x.lstrip().startswith(("=", "-", "+", "@")) else x
                    for x in values
                ]
            )
        return buf.getvalue().encode("utf-8-sig")
    if fmt == "sarif":
        results = [
            {
                "ruleId": f["rule"],
                "message": {"text": f["title"]},
                "level": {
                    "Critical": "error",
                    "High": "error",
                    "Medium": "warning",
                    "Low": "note",
                    "Informational": "none",
                }[f["severity"]],
                "properties": f,
            }
            for f in doc["findings"]
        ]
        doc = {
            "version": "2.1.0",
            "runs": [{"tool": {"driver": {"name": "VULNEX AI"}}, "results": results}],
        }
    return json.dumps(doc, ensure_ascii=False, indent=2).encode()
