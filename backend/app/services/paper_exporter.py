import io
import json
from xml.sax.saxutils import escape

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models import GeneratedQuestionPaper


def _safe_json_list(raw: str | None) -> list:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except (TypeError, ValueError):
        return []


def _format_pdf_text(text: str) -> str:
    """Escape XML entities safely while preserving line breaks for ReportLab Paragraph."""
    return escape(text or "").replace("\n", "<br/>")


def _render_question_block_pdf(
    story: list,
    seq_no: int,
    q,
    marks: int,
    styles: dict,
    prefix_label: str = "",
):
    q_label = f"{prefix_label}{seq_no}. " if not prefix_label else f"{prefix_label} "
    body_html = f"<b>{_format_pdf_text(q_label)}</b>{_format_pdf_text(q.question_text)}"
    marks_html = f"<b>[{marks}]</b>" if not prefix_label else ""

    row_table = Table(
        [
            [
                Paragraph(body_html, styles["q_text"]),
                Paragraph(marks_html, styles["q_marks"]),
            ]
        ],
        colWidths=[5.95 * inch, 0.65 * inch],
    )
    row_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    story.append(row_table)

    options = _safe_json_list(q.options_json)
    if options:
        opt_rows = []
        pair: list = []
        for opt in options:
            if not isinstance(opt, dict):
                continue
            label = str(opt.get("label", ""))
            text = str(opt.get("text", ""))
            pair.append(
                Paragraph(
                    f"<b>{_format_pdf_text(label)}</b> {_format_pdf_text(text)}",
                    styles["opt_text"],
                )
            )
            if len(pair) == 2:
                opt_rows.append(pair)
                pair = []
        if pair:
            pair.append(Paragraph("", styles["opt_text"]))
            opt_rows.append(pair)

        if opt_rows:
            opt_table = Table(opt_rows, colWidths=[3.15 * inch, 3.15 * inch])
            opt_table.setStyle(
                TableStyle(
                    [
                        ("LEFTPADDING", (0, 0), (-1, -1), 16),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                        ("TOPPADDING", (0, 0), (-1, -1), 1),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                    ]
                )
            )
            story.append(opt_table)

    subquestions = _safe_json_list(q.subquestions_json)
    if subquestions:
        for sub in subquestions:
            if not isinstance(sub, dict):
                continue
            story.append(
                Paragraph(
                    f"<b>{_format_pdf_text(str(sub.get('label', '')))}</b> "
                    f"{_format_pdf_text(str(sub.get('text', '')))}",
                    styles["sub_text"],
                )
            )

    # Preserve embedded OR alternative from source OCR question if present
    if q.has_or_alternative and q.or_alternative_text and not prefix_label:
        story.append(Paragraph("<b>(OR)</b>", styles["or_label"]))
        story.append(
            Paragraph(_format_pdf_text(q.or_alternative_text), styles["sub_text"])
        )


def export_paper_to_pdf(paper: GeneratedQuestionPaper) -> bytes:
    """Generate a professionally formatted A4 PDF examination paper using ReportLab."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=paper.paper_heading,
    )

    base = getSampleStyleSheet()
    styles = {
        "school": ParagraphStyle(
            "SchoolTitle",
            parent=base["Heading1"],
            fontSize=15,
            leading=18,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#0f2942"),
            spaceAfter=2,
        ),
        "board": ParagraphStyle(
            "BoardTitle",
            parent=base["Normal"],
            fontSize=10.5,
            leading=13,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#334155"),
            spaceAfter=3,
        ),
        "heading": ParagraphStyle(
            "PaperHeading",
            parent=base["Heading2"],
            fontSize=12.5,
            leading=16,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#111827"),
            spaceAfter=8,
        ),
        "meta": ParagraphStyle(
            "MetaStyle",
            parent=base["Normal"],
            fontSize=9.5,
            leading=12,
            textColor=colors.HexColor("#1f2937"),
        ),
        "meta_right": ParagraphStyle(
            "MetaRightStyle",
            parent=base["Normal"],
            fontSize=9.5,
            leading=12,
            alignment=TA_RIGHT,
            textColor=colors.HexColor("#1f2937"),
        ),
        "inst_title": ParagraphStyle(
            "InstTitle",
            parent=base["Normal"],
            fontSize=9.5,
            leading=12,
            fontName="Helvetica-Bold",
            spaceBefore=6,
            spaceAfter=2,
        ),
        "inst": ParagraphStyle(
            "InstBody",
            parent=base["Normal"],
            fontSize=9,
            leading=12.5,
            textColor=colors.HexColor("#374151"),
        ),
        "sec_left": ParagraphStyle(
            "SecLeft",
            parent=base["Normal"],
            fontSize=10.5,
            leading=13,
            fontName="Helvetica-Bold",
            textColor=colors.HexColor("#0f2942"),
        ),
        "sec_right": ParagraphStyle(
            "SecRight",
            parent=base["Normal"],
            fontSize=9.5,
            leading=13,
            fontName="Helvetica-Bold",
            alignment=TA_RIGHT,
            textColor=colors.HexColor("#0f2942"),
        ),
        "q_text": ParagraphStyle(
            "QText",
            parent=base["Normal"],
            fontSize=10,
            leading=14,
            alignment=TA_LEFT,
        ),
        "q_marks": ParagraphStyle(
            "QMarks",
            parent=base["Normal"],
            fontSize=9.5,
            leading=14,
            alignment=TA_RIGHT,
        ),
        "opt_text": ParagraphStyle(
            "OptText",
            parent=base["Normal"],
            fontSize=9.5,
            leading=13,
        ),
        "sub_text": ParagraphStyle(
            "SubText",
            parent=base["Normal"],
            fontSize=9.5,
            leading=13,
            leftIndent=20,
            spaceBefore=1,
            spaceAfter=2,
        ),
        "or_label": ParagraphStyle(
            "OrLabel",
            parent=base["Normal"],
            fontSize=9,
            leading=11,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#334155"),
            spaceBefore=3,
            spaceAfter=2,
        ),
    }

    story: list = []
    story.append(Paragraph(_format_pdf_text(paper.school_name_heading), styles["school"]))
    story.append(Paragraph(_format_pdf_text(paper.board_name), styles["board"]))
    story.append(
        Paragraph(
            _format_pdf_text(f"{paper.paper_heading} ({paper.academic_year})"),
            styles["heading"],
        )
    )

    date_part = f"<b>Date:</b> {_format_pdf_text(paper.exam_date)}" if paper.exam_date else ""
    meta_table = Table(
        [
            [
                Paragraph(f"<b>Class:</b> {_format_pdf_text(paper.class_name)}{_format_pdf_text(f' ({paper.group_name})' if paper.group_name else '')} ({_format_pdf_text(paper.medium)})", styles["meta"]),
                Paragraph(f"<b>Duration:</b> {_format_pdf_text(paper.duration)}", styles["meta_right"]),
            ],
            [
                Paragraph(f"<b>Subject:</b> {_format_pdf_text(paper.subject)}", styles["meta"]),
                Paragraph(f"<b>Maximum Marks:</b> {paper.max_marks}", styles["meta_right"]),
            ],
            [
                Paragraph(f"<b>Examination:</b> {_format_pdf_text(paper.exam_name)}", styles["meta"]),
                Paragraph(date_part, styles["meta_right"]),
            ],
        ],
        colWidths=[3.4 * inch, 3.2 * inch],
    )
    meta_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#cbd5e1")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(meta_table)

    if paper.instructions and paper.instructions.strip():
        story.append(Paragraph("General Instructions:", styles["inst_title"]))
        story.append(Paragraph(_format_pdf_text(paper.instructions), styles["inst"]))

    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0f2942")))
    story.append(Spacer(1, 10))

    for sec in paper.sections:
        sec_header = Table(
            [
                [
                    Paragraph(
                        _format_pdf_text(f"{sec.section_name} — {sec.question_type}"),
                        styles["sec_left"],
                    ),
                    Paragraph(
                        f"{sec.num_questions} × {sec.marks_per_question} = {sec.section_total_marks} Marks",
                        styles["sec_right"],
                    ),
                ]
            ],
            colWidths=[4.5 * inch, 2.1 * inch],
        )
        sec_header.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#eef2f6")),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.75, colors.HexColor("#94a3b8")),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        story.append(sec_header)
        story.append(Spacer(1, 6))

        is_custom = paper.generation_mode in {"ai_syllabus", "manual", "previous_papers"}
        if is_custom:
            for cq in sec.custom_questions:
                class _Adapter:
                    pass
                adapter = _Adapter()
                adapter.question_text = cq.question_text
                adapter.options_json = cq.options_json
                adapter.subquestions_json = cq.subquestions_json
                adapter.has_or_alternative = bool(cq.or_alternative_text and cq.or_alternative_text.strip())
                adapter.or_alternative_text = cq.or_alternative_text
                _render_question_block_pdf(
                    story=story,
                    seq_no=cq.sequential_number,
                    q=adapter,
                    marks=cq.marks,
                    styles=styles,
                )
                story.append(Spacer(1, 6))
        else:
            for item in sec.items:
                if item.question is None:
                    continue
                _render_question_block_pdf(
                    story=story,
                    seq_no=item.sequential_number,
                    q=item.question,
                    marks=item.marks,
                    styles=styles,
                )
                if item.or_question is not None:
                    story.append(Paragraph("<b>(OR)</b>", styles["or_label"]))
                    _render_question_block_pdf(
                        story=story,
                        seq_no=item.sequential_number,
                        q=item.or_question,
                        marks=item.marks,
                        styles=styles,
                        prefix_label=f"{item.sequential_number}(b).",
                    )
                story.append(Spacer(1, 6))

        story.append(Spacer(1, 8))

    def _draw_footer(canvas, pdf_doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawCentredString(
            A4[0] / 2,
            0.35 * inch,
            f"Page {pdf_doc.page}  |  {paper.subject} - {paper.class_name} ({paper.academic_year})",
        )
        canvas.restoreState()

    doc.build(story, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buffer.getvalue()


def _render_question_docx(doc: Document, seq_no: int, q, marks: int, is_or_alt: bool = False):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.18

    prefix = f"{seq_no}(b). " if is_or_alt else f"{seq_no}. "
    r_num = p.add_run(prefix)
    r_num.bold = True
    r_num.font.size = Pt(10.5)

    r_body = p.add_run(q.question_text or "")
    r_body.font.size = Pt(10.5)

    if not is_or_alt:
        r_marks = p.add_run(f"   [{marks} {'Mark' if marks == 1 else 'Marks'}]")
        r_marks.bold = True
        r_marks.font.size = Pt(10)
        r_marks.font.color.rgb = RGBColor(0x0F, 0x29, 0x42)

    options = _safe_json_list(q.options_json)
    if options:
        opt_p = doc.add_paragraph()
        opt_p.paragraph_format.left_indent = Inches(0.35)
        opt_p.paragraph_format.space_after = Pt(2)
        for idx, opt in enumerate(options):
            if not isinstance(opt, dict):
                continue
            r_lbl = opt_p.add_run(f"{opt.get('label', '')} ")
            r_lbl.bold = True
            r_lbl.font.size = Pt(10)
            r_txt = opt_p.add_run(f"{opt.get('text', '')}    ")
            r_txt.font.size = Pt(10)
            if idx % 2 == 1 and idx < len(options) - 1:
                opt_p.add_run("\n")

    subquestions = _safe_json_list(q.subquestions_json)
    for sub in subquestions:
        if not isinstance(sub, dict):
            continue
        sp = doc.add_paragraph()
        sp.paragraph_format.left_indent = Inches(0.35)
        sp.paragraph_format.space_after = Pt(2)
        rl = sp.add_run(f"{sub.get('label', '')} ")
        rl.bold = True
        rl.font.size = Pt(10)
        rt = sp.add_run(str(sub.get("text", "")))
        rt.font.size = Pt(10)

    if q.has_or_alternative and q.or_alternative_text and not is_or_alt:
        orp = doc.add_paragraph()
        orp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        orp.paragraph_format.space_before = Pt(2)
        orp.paragraph_format.space_after = Pt(2)
        or_run = orp.add_run("(OR)")
        or_run.bold = True
        or_run.font.size = Pt(9.5)

        alt_p = doc.add_paragraph()
        alt_p.paragraph_format.left_indent = Inches(0.35)
        alt_p.paragraph_format.space_after = Pt(3)
        alt_r = alt_p.add_run(q.or_alternative_text)
        alt_r.font.size = Pt(10)


def export_paper_to_docx(paper: GeneratedQuestionPaper) -> bytes:
    """Generate a professionally formatted A4 DOCX examination paper using python-docx."""
    doc = Document()

    for section in doc.sections:
        section.page_width = Inches(8.27)
        section.page_height = Inches(11.69)
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.65)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)

    p_school = doc.add_paragraph()
    p_school.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_school.paragraph_format.space_after = Pt(2)
    rs = p_school.add_run(paper.school_name_heading)
    rs.bold = True
    rs.font.size = Pt(15)
    rs.font.color.rgb = RGBColor(0x0F, 0x29, 0x42)

    p_board = doc.add_paragraph()
    p_board.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_board.paragraph_format.space_after = Pt(2)
    rb = p_board.add_run(paper.board_name)
    rb.font.size = Pt(10.5)
    rb.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    p_heading = doc.add_paragraph()
    p_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_heading.paragraph_format.space_after = Pt(8)
    rh = p_heading.add_run(f"{paper.paper_heading} ({paper.academic_year})")
    rh.bold = True
    rh.font.size = Pt(12.5)

    meta_table = doc.add_table(rows=3, cols=2)
    meta_table.autofit = True
    rows_data = [
        (f"Class: {paper.class_name}{f' ({paper.group_name})' if paper.group_name else ''} ({paper.medium})", f"Duration: {paper.duration}"),
        (f"Subject: {paper.subject}", f"Maximum Marks: {paper.max_marks}"),
        (
            f"Examination: {paper.exam_name}",
            f"Date: {paper.exam_date}" if paper.exam_date else "",
        ),
    ]
    for r_idx, (left_text, right_text) in enumerate(rows_data):
        c0 = meta_table.rows[r_idx].cells[0]
        c1 = meta_table.rows[r_idx].cells[1]
        p0 = c0.paragraphs[0]
        p0.paragraph_format.space_after = Pt(2)
        p0.add_run(left_text).bold = True
        p1 = c1.paragraphs[0]
        p1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p1.paragraph_format.space_after = Pt(2)
        p1.add_run(right_text).bold = True

    if paper.instructions and paper.instructions.strip():
        inst_title = doc.add_paragraph()
        inst_title.paragraph_format.space_before = Pt(8)
        inst_title.paragraph_format.space_after = Pt(2)
        rt = inst_title.add_run("General Instructions:")
        rt.bold = True
        rt.font.size = Pt(10)

        inst_body = doc.add_paragraph()
        inst_body.paragraph_format.space_after = Pt(6)
        rb_inst = inst_body.add_run(paper.instructions)
        rb_inst.font.size = Pt(9.5)

    for sec in paper.sections:
        sp = doc.add_paragraph()
        sp.paragraph_format.space_before = Pt(10)
        sp.paragraph_format.space_after = Pt(4)
        rs_name = sp.add_run(
            f"{sec.section_name} — {sec.question_type}   "
            f"({sec.num_questions} × {sec.marks_per_question} = {sec.section_total_marks} Marks)"
        )
        rs_name.bold = True
        rs_name.font.size = Pt(11)
        rs_name.font.color.rgb = RGBColor(0x0F, 0x29, 0x42)

        is_custom = paper.generation_mode in {"ai_syllabus", "manual", "previous_papers"}
        if is_custom:
            for cq in sec.custom_questions:
                class _Adapter:
                    pass
                adapter = _Adapter()
                adapter.question_text = cq.question_text
                adapter.options_json = cq.options_json
                adapter.subquestions_json = cq.subquestions_json
                adapter.has_or_alternative = bool(cq.or_alternative_text and cq.or_alternative_text.strip())
                adapter.or_alternative_text = cq.or_alternative_text
                _render_question_docx(doc, cq.sequential_number, adapter, cq.marks)
        else:
            for item in sec.items:
                if item.question is None:
                    continue
                _render_question_docx(doc, item.sequential_number, item.question, item.marks)
                if item.or_question is not None:
                    orp = doc.add_paragraph()
                    orp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    orp.paragraph_format.space_before = Pt(2)
                    orp.paragraph_format.space_after = Pt(2)
                    r_or = orp.add_run("(OR)")
                    r_or.bold = True
                    r_or.font.size = Pt(9.5)
                    _render_question_docx(
                        doc,
                        item.sequential_number,
                        item.or_question,
                        item.marks,
                        is_or_alt=True,
                    )

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


def export_paper_to_images(
    paper: GeneratedQuestionPaper, image_format: str = "png", dpi: int = 150
) -> tuple[bytes, str, str]:
    """
    Render the approved/validated ReportLab PDF page-by-page into PNG or JPG images.
    - If 1 page: returns raw image bytes (image/png or image/jpeg)
    - If multiple pages: returns a ZIP archive containing page_1.<ext>, page_2.<ext>, ...
    Preserves the exact PDF layout, numbering, sections, marks, and instructions unchanged.
    """
    import zipfile
    import pymupdf as fitz

    fmt = (image_format or "png").strip().lower()
    if fmt == "jpeg":
        fmt = "jpg"
    if fmt not in {"png", "jpg"}:
        fmt = "png"

    pdf_bytes = export_paper_to_pdf(paper)
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        rendered: list[tuple[str, bytes]] = []
        pil_fmt = "png" if fmt == "png" else "jpeg"
        for idx, page in enumerate(doc, start=1):
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            img_bytes = pix.tobytes(pil_fmt)
            rendered.append((f"page_{idx}.{fmt}", img_bytes))
    finally:
        doc.close()

    if len(rendered) == 1:
        media = "image/png" if fmt == "png" else "image/jpeg"
        return rendered[0][1], media, fmt

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, data in rendered:
            zf.writestr(name, data)
    return zip_buf.getvalue(), "application/zip", f"{fmt}_pages.zip"
