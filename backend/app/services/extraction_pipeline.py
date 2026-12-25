import json
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import ExtractedQuestion, QuestionPaper, User
from app.services.activity_service import record_activity
from app.services.ocr_service import OCRExtractionError, extract_document
from app.services.ocr_quality import assess_question_quality
from app.services.question_parser import parse_questions_from_pages


def run_paper_extraction(paper_id: int, actor_id: int | None = None) -> dict:
    """
    Execute the real OCR & question parsing pipeline for a question paper.
    Lifecycle:
      Uploaded -> Processing -> In review (when questions are extracted)
      Uploaded / Processing -> Failed extraction (with clear extraction_error if unreadable)

    Unapproved extracted questions are ALWAYS saved with status='Pending Review'
    and never placed directly into the Approved Question Bank.
    """
    db: Session = SessionLocal()
    try:
        paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
        if paper is None or paper.is_deleted:
            return {"ok": False, "error": f"Question paper #{paper_id} was deleted or not found."}

        actor = db.query(User).filter(User.id == actor_id).first() if actor_id else None

        # Step 1: Move paper into Processing state
        paper.status = "Processing"
        paper.extraction_status = "Processing"
        paper.extraction_error = None
        db.commit()

        # Step 2: Run real PyMuPDF / PaddleOCR (PP-OCR ONNX) / Pix2Text extraction
        doc_result = extract_document(paper.file_path, paper.file_type)
        parsed_questions = parse_questions_from_pages(doc_result.pages)

        if not parsed_questions:
            # Text was extracted but no numbered questions matched parser rules.
            # Save the real raw text so teachers can inspect what was extracted and see an honest notice.
            paper.pdf_type = doc_result.pdf_type
            paper.page_count = doc_result.page_count
            paper.ocr_engine = doc_result.ocr_engine
            paper.math_engine = doc_result.math_engine
            paper.raw_extracted_text = doc_result.raw_text
            paper.extraction_status = "Failed"
            paper.extraction_error = (
                "Text was extracted from the document, but no numbered questions "
                "(e.g. '1.', '2.', 'Q1.') could be identified. "
                "Please verify the file is a readable question paper."
            )
            paper.status = "Uploaded"
            paper.extracted_at = datetime.now(timezone.utc)
            db.commit()

            record_activity(
                db,
                actor=actor,
                action="PAPER_EXTRACTION_FAILED",
                details=(
                    f"Extracted text from '{paper.original_filename}', "
                    "but no numbered questions could be parsed."
                ),
                school_id=paper.school_id,
            )
            return {"ok": False, "error": paper.extraction_error, "question_count": 0}

        # Re-check in case the teacher deleted the paper while OCR was running
        db.refresh(paper)
        if paper.is_deleted:
            return {"ok": False, "error": "Processing cancelled because the paper was deleted."}

        # Step 3: Remove previous Pending Review questions on re-extraction (never touch Approved!)
        db.query(ExtractedQuestion).filter(
            ExtractedQuestion.paper_id == paper.id,
            ExtractedQuestion.status == "Pending Review",
        ).delete()

        # Step 4: Store extracted questions in exact original order with status='Pending Review'
        #         and real Clear / Doubtful OCR quality flags for Teacher verification
        now = datetime.now(timezone.utc)
        seen_numbers: set[str] = set()
        doubtful_count = 0
        for q in parsed_questions:
            v_flag, d_reasons = assess_question_quality(
                question_number=q.question_number,
                question_text=q.question_text,
                question_type=q.question_type,
                marks=q.marks,
                options=q.options,
                extraction_source=q.extraction_source,
                seen_numbers=seen_numbers,
            )
            if v_flag == "Doubtful":
                doubtful_count += 1
            db.add(
                ExtractedQuestion(
                    paper_id=paper.id,
                    school_id=paper.school_id,
                    created_by=actor.id if actor else paper.uploaded_by,
                    order_index=q.order_index,
                    page_number=q.page_number,
                    section_name=q.section_name,
                    question_number=q.question_number,
                    question_text=q.question_text,
                    marks=q.marks,
                    question_type=q.question_type,
                    subquestions_json=json.dumps(q.subquestions) if q.subquestions else None,
                    options_json=json.dumps(q.options) if q.options else None,
                    has_or_alternative=q.has_or_alternative,
                    or_alternative_text=q.or_alternative_text,
                    math_expressions_json=json.dumps(q.math_expressions)
                    if q.math_expressions
                    else None,
                    extraction_source=q.extraction_source,
                    status="Pending Review",
                    verification_flag=v_flag,
                    doubtful_reasons_json=json.dumps(d_reasons) if d_reasons else None,
                    updated_at=now,
                    created_at=now,
                )
            )

        paper.pdf_type = doc_result.pdf_type
        paper.page_count = doc_result.page_count
        paper.ocr_engine = doc_result.ocr_engine
        paper.math_engine = doc_result.math_engine
        paper.raw_extracted_text = doc_result.raw_text
        paper.extraction_status = "Completed"
        paper.extraction_error = None
        paper.status = "In review"
        paper.extracted_at = now
        db.commit()

        record_activity(
            db,
            actor=actor,
            action="PAPER_EXTRACTED",
            details=(
                f"Extracted {len(parsed_questions)} questions from '{paper.original_filename}' "
                f"({doc_result.pdf_type}, {doc_result.page_count} page(s)) using {doc_result.ocr_engine}."
            ),
            school_id=paper.school_id,
        )
        return {
            "ok": True,
            "question_count": len(parsed_questions),
            "pdf_type": doc_result.pdf_type,
            "ocr_engine": doc_result.ocr_engine,
        }

    except OCRExtractionError as exc:
        db.rollback()
        paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
        if paper is not None:
            paper.extraction_status = "Failed"
            paper.extraction_error = str(exc)
            paper.status = "Uploaded"
            paper.extracted_at = datetime.now(timezone.utc)
            db.commit()
            record_activity(
                db,
                actor=db.query(User).filter(User.id == actor_id).first() if actor_id else None,
                action="PAPER_EXTRACTION_FAILED",
                details=f"OCR failed for '{paper.original_filename}': {exc}",
                school_id=paper.school_id,
            )
        return {"ok": False, "error": str(exc)}
    except Exception as exc:
        db.rollback()
        paper = db.query(QuestionPaper).filter(QuestionPaper.id == paper_id).first()
        if paper is not None:
            paper.extraction_status = "Failed"
            paper.extraction_error = f"Unexpected extraction error: {exc}"
            paper.status = "Uploaded"
            paper.extracted_at = datetime.now(timezone.utc)
            db.commit()
        return {"ok": False, "error": str(exc)}
    finally:
        db.close()
