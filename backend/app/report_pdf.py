"""The PDF report attached to the fixes email: score, areas, issues and every fix.

Built with fpdf2 and the DejaVu fonts in app/assets/fonts (free licence, see DejaVu-LICENSE.txt),
which cover far more characters than PDF's built-in fonts (₹, accents, Indian scripts' basics).
The PDF is for reading, printing and sharing; the email's private link is the place to copy code
from, because copying code out of a PDF can change quotes and line breaks.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from fpdf import FPDF

FONTS = Path(__file__).parent / "assets" / "fonts"
ORANGE = (200, 67, 26)
INK = (26, 33, 48)
MUTED = (90, 102, 120)
CODE_BG = (243, 245, 248)
SEVERITY_LABEL = {"critical": "Critical", "high": "High", "medium": "Medium"}


class _Report(FPDF):
    def footer(self) -> None:
        self.set_y(-14)
        self.set_font("DejaVu", size=8)
        self.set_text_color(*MUTED)
        self.cell(0, 6, f"ReadMySite · readmysite.in · page {self.page_no()}", align="C")


def _host(url: str) -> str:
    return url.split("://", 1)[-1].split("/", 1)[0].removeprefix("www.")


def _checked_on(created_at: str | None) -> str:
    try:
        when = datetime.fromisoformat(created_at) if created_at else datetime.now(UTC)
    except ValueError:
        when = datetime.now(UTC)
    return f"{when.day} {when:%B %Y}"


def build_report_pdf(result: dict, *, created_at: str | None) -> bytes:
    """The full report as PDF bytes. `result` is a finished audit report (with fix code)."""
    pdf = _Report(format="A4")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(18, 18, 18)
    pdf.add_font("DejaVu", "", str(FONTS / "DejaVuSans.ttf"))
    pdf.add_font("DejaVu", "B", str(FONTS / "DejaVuSans-Bold.ttf"))
    pdf.add_font("Mono", "", str(FONTS / "DejaVuSansMono.ttf"))
    site = _host(result.get("final_url") or result.get("url") or "")
    # Normal document details, like any PDF from Word or Google Docs. On purpose there are
    # no links, scripts or attachments inside: antivirus tools are wary of new files from new
    # senders, so the report stays as plain as a PDF can be.
    pdf.set_title(f"AI readiness report: {site}")
    pdf.set_author("ReadMySite")
    pdf.set_creator("ReadMySite (readmysite.in)")
    pdf.set_subject("AI readiness score, issues and fixes")
    pdf.add_page()
    width = pdf.epw

    score = result.get("score") or 0

    # ---- header ----
    pdf.set_font("DejaVu", "B", 11)
    pdf.set_text_color(*INK)
    pdf.cell(pdf.get_string_width("Read"), 6, "Read")
    pdf.set_text_color(*ORANGE)
    pdf.cell(0, 6, "MySite", align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", size=8)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 5, "AI READINESS REPORT", align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)

    pdf.set_font("DejaVu", "B", 20)
    pdf.set_text_color(*INK)
    pdf.multi_cell(width, 9, site, align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", size=9)
    pdf.set_text_color(*MUTED)
    pdf.cell(
        0, 6, f"Checked on {_checked_on(created_at)}", align="L", new_x="LMARGIN", new_y="NEXT"
    )
    pdf.ln(4)

    pdf.set_font("DejaVu", "B", 34)
    pdf.set_text_color(*ORANGE)
    pdf.cell(pdf.get_string_width(str(score)) + 2, 14, str(score))
    pdf.set_font("DejaVu", size=11)
    pdf.set_text_color(*INK)
    pdf.cell(0, 16, " / 100  AI readiness score", align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("DejaVu", size=8)
    pdf.set_text_color(*MUTED)
    pdf.multi_cell(
        width,
        4.5,
        "Measures how easily AI tools can find, read and quote this site, from fixed, published "
        "rules. It is not a ranking and can't guarantee a mention in any AI tool.",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.ln(4)

    # ---- areas ----
    _heading(pdf, "Score by area")
    pdf.set_font("DejaVu", size=10)
    for area in result.get("categories") or []:
        pdf.set_text_color(*INK)
        pdf.cell(width - 30, 7, area.get("label", ""))
        pdf.cell(30, 7, f"{area.get('points', 0)} / {area.get('max_points', 0)}", align="R")
        pdf.ln(7)
    pdf.ln(3)

    # ---- issues ----
    issues = sorted(result.get("issues") or [], key=lambda i: -i.get("points", 0))
    if issues:
        _heading(pdf, "What's holding you back")
        for issue in issues:
            pdf.set_font("DejaVu", "B", 10)
            pdf.set_text_color(*INK)
            severity = SEVERITY_LABEL.get(issue.get("severity", ""), "")
            title = f"{issue.get('title', '')}  (−{issue.get('points', 0)}"
            title += f", {severity})" if severity else ")"
            pdf.multi_cell(width, 5.5, title, align="L", new_x="LMARGIN", new_y="NEXT")
            if issue.get("detail"):
                pdf.set_font("DejaVu", size=9)
                pdf.set_text_color(*MUTED)
                pdf.multi_cell(
                    width, 4.8, issue["detail"], align="L", new_x="LMARGIN", new_y="NEXT"
                )
            pdf.ln(2.5)

    # ---- fixes ----
    fixes = result.get("fixes") or []
    if fixes:
        pdf.add_page()
        _heading(pdf, "Your fixes")
        pdf.set_font("DejaVu", size=9)
        pdf.set_text_color(*MUTED)
        pdf.multi_cell(
            width,
            4.8,
            "Copy the code from your private fixes page (the link in your email), not from "
            "this PDF: copying from a PDF can change quotes and line breaks. Replace every "
            "[placeholder] "
            "with your real details before you publish.",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.ln(3)
        points_of = {i["id"]: i.get("points", 0) for i in result.get("issues") or []}
        for number, fix in enumerate(fixes, start=1):
            points = sum(points_of.get(i, 0) for i in fix.get("issue_ids", []))
            pdf.set_font("DejaVu", "B", 11)
            pdf.set_text_color(*INK)
            label = f"{number}. {fix.get('title', '')}" + (f"  (+{points})" if points else "")
            pdf.multi_cell(width, 6, label, align="L", new_x="LMARGIN", new_y="NEXT")
            if fix.get("where"):
                pdf.set_font("DejaVu", size=9)
                pdf.set_text_color(*MUTED)
                pdf.multi_cell(
                    width, 4.8, f"Where: {fix['where']}", align="L", new_x="LMARGIN", new_y="NEXT"
                )
            if fix.get("code"):
                pdf.ln(1)
                pdf.set_font("Mono", size=7.5)
                pdf.set_text_color(*INK)
                pdf.set_fill_color(*CODE_BG)
                pdf.multi_cell(
                    width,
                    3.8,
                    fix["code"],
                    fill=True,
                    align="L",
                    new_x="LMARGIN",
                    new_y="NEXT",
                    padding=2,
                )
            pdf.ln(5)

    return bytes(pdf.output())


def _heading(pdf: FPDF, text: str) -> None:
    pdf.set_font("DejaVu", "B", 13)
    pdf.set_text_color(*INK)
    pdf.cell(0, 8, text, align="L", new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*ORANGE)
    pdf.set_line_width(0.6)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 18, pdf.get_y())
    pdf.ln(3)
