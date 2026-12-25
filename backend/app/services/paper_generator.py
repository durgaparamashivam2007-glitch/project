from app.models import GeneratedQuestionPaper
from app.schemas import MarksValidationOut, SectionMarksSummaryOut

DEFAULT_INSTRUCTIONS = (
    "1. Read all questions carefully before answering.\n"
    "2. Check that the question paper is properly printed for all sections.\n"
    "3. Write neatly and show all necessary steps for numerical/problem questions.\n"
    "4. Internal OR choices carry marks once; attempt only one option where OR is given."
)


def validate_generated_paper(paper: GeneratedQuestionPaper) -> MarksValidationOut:
    """
    Strictly validate blueprint totals, section totals, question counts, duplicate rules,
    and overall maximum marks for BOTH Question Bank mode and AI/Manual custom question mode.

    IMPORTANT:
    - Maximum marks is fully configurable by the teacher / selected blueprint (no fixed 100-mark cap).
    - Internal OR alternatives are counted ONCE — never double-counted.
    """
    overall_errors: list[str] = []
    section_summaries: list[SectionMarksSummaryOut] = []
    blueprint_total = 0
    selected_total = 0
    seen_question_ids: set[int] = set()
    is_custom_mode = paper.generation_mode in {"ai_syllabus", "manual", "previous_papers"}

    if paper.max_marks <= 0:
        overall_errors.append("Maximum Marks must be greater than 0.")

    if not paper.sections:
        overall_errors.append("At least one section must be configured in the blueprint.")

    for sec in paper.sections:
        sec_errors: list[str] = []
        expected_total = sec.num_questions * sec.marks_per_question
        blueprint_total += expected_total

        sec_selected_total = 0
        if is_custom_mode:
            cqs = list(getattr(sec, "custom_questions", []) or [])
            seen_texts: set[str] = set()
            for cq in cqs:
                # OR alternative text is NOT double-counted
                sec_selected_total += cq.marks
                norm_txt = (cq.question_text or "").strip().lower()
                if not norm_txt:
                    sec_errors.append(
                        f"Question #{cq.sequential_number} in '{sec.section_name}' has empty text."
                    )
                if cq.or_alternative_text and cq.or_alternative_text.strip() and not sec.allow_internal_or:
                    sec_errors.append(
                        f"'{sec.section_name}' does not allow internal OR choices, "
                        f"but Q{cq.sequential_number} has an OR alternative."
                    )
                if not sec.allow_duplicates and norm_txt:
                    if norm_txt in seen_texts:
                        sec_errors.append(
                            f"Duplicate question text detected in '{sec.section_name}'."
                        )
                    seen_texts.add(norm_txt)

            count_in_section = len(cqs)
        else:
            for item in sec.items:
                # Count marks strictly ONCE even when item.or_question_id is present
                sec_selected_total += item.marks

                if item.question is None or item.question.status != "Approved":
                    sec_errors.append(
                        f"Question #{item.question_id} in '{sec.section_name}' is not HOD-approved."
                    )

                if item.or_question_id is not None:
                    if not sec.allow_internal_or:
                        sec_errors.append(
                            f"'{sec.section_name}' does not allow internal OR choices, "
                            f"but Q{item.sequential_number} has an OR alternative."
                        )
                    if item.or_question is None or item.or_question.status != "Approved":
                        sec_errors.append(
                            f"OR alternative question #{item.or_question_id} in '{sec.section_name}' "
                            "is not HOD-approved."
                        )
                    if item.or_question_id == item.question_id:
                        sec_errors.append(
                            f"Q{item.sequential_number} in '{sec.section_name}' cannot use the same question "
                            "as both main and OR alternative."
                        )

                if not sec.allow_duplicates:
                    if item.question_id in seen_question_ids:
                        sec_errors.append(
                            f"Duplicate question #{item.question_id} selected in '{sec.section_name}'."
                        )
                    if item.or_question_id is not None and item.or_question_id in seen_question_ids:
                        sec_errors.append(
                            f"Duplicate OR question #{item.or_question_id} selected in '{sec.section_name}'."
                        )

                seen_question_ids.add(item.question_id)
                if item.or_question_id is not None:
                    seen_question_ids.add(item.or_question_id)

            count_in_section = len(sec.items)

        selected_total += sec_selected_total

        if count_in_section != sec.num_questions:
            sec_errors.append(
                f"Section '{sec.section_name}' expects {sec.num_questions} question(s), "
                f"but {count_in_section} present."
            )

        if sec_selected_total != expected_total:
            sec_errors.append(
                f"Section '{sec.section_name}' total is {sec_selected_total} marks, "
                f"expected {expected_total} marks ({sec.num_questions} × {sec.marks_per_question})."
            )

        section_summaries.append(
            SectionMarksSummaryOut(
                section_name=sec.section_name,
                question_type=sec.question_type,
                expected_count=sec.num_questions,
                selected_count=count_in_section,
                marks_per_question=sec.marks_per_question,
                blueprint_total_marks=expected_total,
                selected_total_marks=sec_selected_total,
                valid=len(sec_errors) == 0,
                errors=sec_errors,
            )
        )
        overall_errors.extend(sec_errors)

    if blueprint_total != paper.max_marks:
        overall_errors.append(
            f"Blueprint total ({blueprint_total} marks) does not match Maximum Marks ({paper.max_marks})."
        )

    if selected_total != paper.max_marks:
        overall_errors.append(
            f"Selected/created questions total ({selected_total} marks) does not match Maximum Marks ({paper.max_marks})."
        )

    return MarksValidationOut(
        valid=len(overall_errors) == 0,
        max_marks=paper.max_marks,
        blueprint_total_marks=blueprint_total,
        selected_total_marks=selected_total,
        section_summaries=section_summaries,
        errors=overall_errors,
    )
