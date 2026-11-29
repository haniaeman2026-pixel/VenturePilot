from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, KeepTogether
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.units import mm
from xml.sax.saxutils import escape

SECTIONS = [
    ("01  Startup idea validation", "validation"),
    ("02  Market research", "market_research"),
    ("03  Competitor analysis", "competitor_analysis"),
    ("04  Business model", "business_model"),
    ("05  Financial planning", "financial_plan"),
    ("06  Investor pitch", "investor_pitch"),
]

def _flatten(value, depth=0):
    if isinstance(value, dict):
        chunks=[]
        for key,val in value.items():
            chunks.append(f"<b>{escape(str(key).replace('_',' ').title())}:</b> {_flatten(val, depth+1)}")
        return "<br/>".join(chunks)
    if isinstance(value, list):
        return "<br/>".join("&#8226; " + _flatten(item, depth+1) for item in value)
    if isinstance(value, (int,float)):
        return escape(str(value))
    return escape(str(value)).replace("\n","<br/>")

def _footer(canvas, doc):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#DCE5EA"))
    canvas.line(18*mm, 15*mm, 192*mm, 15*mm)
    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#718096"))
    canvas.drawString(18*mm, 10*mm, "VENTUREPILOT AI  |  STRATEGIC INTELLIGENCE")
    canvas.drawRightString(192*mm, 10*mm, f"Page {doc.page}")
    canvas.restoreState()

def build_pdf(payload: dict):
    buffer=BytesIO()
    doc=SimpleDocTemplate(buffer,pagesize=A4,rightMargin=18*mm,leftMargin=18*mm,topMargin=18*mm,bottomMargin=22*mm,
                          title="VenturePilot AI Startup Strategy Report",author="VenturePilot AI")
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name="BrandVP",parent=styles["Title"],textColor=colors.HexColor("#10283B"),
                              fontName="Helvetica-Bold",fontSize=23,leading=28,alignment=TA_LEFT,spaceAfter=5))
    styles.add(ParagraphStyle(name="SubVP",parent=styles["Heading2"],textColor=colors.HexColor("#178D82"),
                              fontSize=14,leading=18,spaceAfter=12))
    styles.add(ParagraphStyle(name="SectionVP",parent=styles["Heading2"],textColor=colors.HexColor("#178D82"),
                              fontSize=12,leading=16,spaceBefore=13,spaceAfter=7,keepWithNext=True))
    styles.add(ParagraphStyle(name="BodyVP",parent=styles["BodyText"],fontSize=8.5,leading=12.5,
                              textColor=colors.HexColor("#334155"),spaceAfter=5,wordWrap="CJK"))
    styles.add(ParagraphStyle(name="MetaVP",parent=styles["BodyText"],fontSize=8,leading=11,
                              textColor=colors.HexColor("#64748B"),spaceAfter=5))
    req=payload.get("request",{})
    story=[
        Paragraph("VENTUREPILOT AI",styles["BrandVP"]),
        Paragraph("Startup Strategy & Decision Report",styles["SubVP"]),
        Paragraph(f"<b>Startup idea</b><br/>{escape(req.get('idea',''))}",styles["BodyVP"]),
        Paragraph(f"<b>Industry:</b> {escape(req.get('industry','General'))} &nbsp;&nbsp; "
                  f"<b>Target customer:</b> {escape(req.get('target_market','Not specified'))}",styles["MetaVP"]),
        Paragraph(f"<b>Launch geography:</b> {escape(req.get('location','Global'))} &nbsp;&nbsp; "
                  f"<b>Planning budget:</b> {escape(str(req.get('budget','Not specified')))} "
                  f"{escape(req.get('currency','USD'))}",styles["MetaVP"]),
        Spacer(1,8),
        Paragraph("EXECUTIVE NOTE",styles["SectionVP"]),
        Paragraph("This report is AI-assisted strategic planning output. Market sizing, competitor examples, "
                  "pricing and financial projections may contain assumptions. Validate them with primary research "
                  "and qualified professional advice before acting.",styles["BodyVP"]),
    ]
    for title,key in SECTIONS:
        content=payload.get(key)
        if content:
            story.append(Paragraph(title,styles["SectionVP"]))
            story.append(Paragraph(_flatten(content),styles["BodyVP"]))
    pitch = payload.get("investor_pitch", {})
    if pitch.get("swot_analysis"):
        story.append(Paragraph("07  SWOT analysis", styles["SectionVP"]))
        story.append(Paragraph(_flatten(pitch["swot_analysis"]), styles["BodyVP"]))
    if pitch.get("business_model_canvas"):
        story.append(Paragraph("08  Business Model Canvas", styles["SectionVP"]))
        story.append(Paragraph(_flatten(pitch["business_model_canvas"]), styles["BodyVP"]))
    approval=payload.get("approval",{})
    story += [Spacer(1,10),Paragraph("FOUNDER REVIEW",styles["SectionVP"]),
              Paragraph(f"<b>Status:</b> {'Approved' if approval.get('approved') else 'Not approved'}",styles["BodyVP"])]
    if approval.get("notes"):
        story.append(Paragraph(f"<b>Review notes:</b> {_flatten(approval.get('notes'))}",styles["BodyVP"]))
    doc.build(story,onFirstPage=_footer,onLaterPages=_footer)
    buffer.seek(0)
    return buffer
