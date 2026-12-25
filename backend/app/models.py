from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class School(Base):
    __tablename__ = "schools"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    school_name = Column(String(200), unique=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    users = relationship("User", back_populates="school")
    question_papers = relationship(
        "QuestionPaper", back_populates="school", cascade="all, delete-orphan"
    )
    sharing_policy = relationship(
        "SchoolSharingPolicy",
        back_populates="school",
        uselist=False,
        cascade="all, delete-orphan",
    )


class SchoolSharingPolicy(Base):
    __tablename__ = "school_sharing_policies"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    school_id = Column(
        Integer,
        ForeignKey("schools.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    sharing_enabled = Column(Boolean, nullable=False, default=False)
    updated_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    school = relationship("School", back_populates="sharing_policy")
    updater = relationship("User")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(50), nullable=False)
    phone_number = Column(String(30), nullable=True)
    pending_email = Column(String(255), nullable=True)
    email_verify_token = Column(String(128), nullable=True)
    email_verify_expires_at = Column(DateTime(timezone=True), nullable=True)
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    school = relationship("School", back_populates="users")
    uploaded_papers = relationship(
        "QuestionPaper",
        back_populates="uploader",
        foreign_keys="[QuestionPaper.uploaded_by]",
    )


class QuestionPaper(Base):
    __tablename__ = "question_papers"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    filename = Column(String(255), unique=True, nullable=False)
    original_filename = Column(String(255), nullable=False)
    board_name = Column(String(150), nullable=False)
    class_name = Column(String(50), nullable=False, index=True)
    group_id = Column(Integer, ForeignKey("school_groups.id", ondelete="SET NULL"), nullable=True, index=True)
    group_name = Column(String(150), nullable=True)
    subject_id = Column(Integer, ForeignKey("group_subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    medium = Column(String(50), nullable=False)
    subject = Column(String(100), nullable=False, index=True)
    academic_year = Column(String(20), nullable=False)
    examination_type = Column(String(100), nullable=False)
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    file_type = Column(String(20), nullable=False)
    file_size = Column(Integer, nullable=False)
    file_path = Column(String(500), nullable=False)
    status = Column(String(30), nullable=False, default="Uploaded", index=True)
    uploaded_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    is_deleted = Column(Boolean, nullable=False, default=False, index=True)
    deleted_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    # Day 2 OCR Extraction metadata
    pdf_type = Column(String(30), nullable=True)  # digital | scanned | mixed | image
    page_count = Column(Integer, nullable=True)
    ocr_engine = Column(String(150), nullable=True)
    math_engine = Column(String(150), nullable=True)
    extraction_status = Column(String(30), nullable=True, default="Pending")
    extraction_error = Column(Text, nullable=True)
    raw_extracted_text = Column(Text, nullable=True)
    extracted_at = Column(DateTime(timezone=True), nullable=True)

    school = relationship("School", back_populates="question_papers")
    uploader = relationship(
        "User",
        back_populates="uploaded_papers",
        foreign_keys=[uploaded_by],
    )
    deleter = relationship("User", foreign_keys=[deleted_by])
    extracted_questions = relationship(
        "ExtractedQuestion", back_populates="paper", cascade="all, delete-orphan"
    )


class ExtractedQuestion(Base):
    __tablename__ = "extracted_questions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    paper_id = Column(
        Integer,
        ForeignKey("question_papers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    order_index = Column(Integer, nullable=False, default=0)
    page_number = Column(Integer, nullable=True)
    section_name = Column(String(100), nullable=True)
    question_number = Column(String(30), nullable=False)
    question_text = Column(Text, nullable=False)
    marks = Column(Integer, nullable=False, default=1)
    question_type = Column(String(60), nullable=False, default="Short Answer")
    subquestions_json = Column(Text, nullable=True)
    options_json = Column(Text, nullable=True)
    has_or_alternative = Column(Boolean, nullable=False, default=False)
    or_alternative_text = Column(Text, nullable=True)
    math_expressions_json = Column(Text, nullable=True)
    extraction_source = Column(String(60), nullable=True)
    ai_suggested_chapter = Column(String(150), nullable=True)
    ai_suggested_topic = Column(String(150), nullable=True)
    ai_difficulty = Column(String(40), nullable=True)

    # Day 3 / Digitisation Verification tracking (Teacher responsibility — NOT sent to HOD)
    status = Column(String(30), nullable=False, default="Pending Review", index=True)
    verification_flag = Column(String(20), nullable=False, default="Clear", index=True)  # Clear | Doubtful
    doubtful_reasons_json = Column(Text, nullable=True)
    teacher_verified_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    teacher_verified_at = Column(DateTime(timezone=True), nullable=True)
    teacher_verification_note = Column(Text, nullable=True)
    # Soft-removal from Approved Question Bank (preserves record & historical generated papers)
    removed_from_bank = Column(Boolean, nullable=False, default=False, index=True)
    removed_from_bank_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    removed_from_bank_at = Column(DateTime(timezone=True), nullable=True)
    removed_from_bank_reason = Column(Text, nullable=True)
    teacher_notes = Column(Text, nullable=True)
    submitted_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    hod_comment = Column(Text, nullable=True)
    reviewed_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    paper = relationship("QuestionPaper", back_populates="extracted_questions")
    school = relationship("School")
    creator = relationship("User", foreign_keys=[created_by])
    teacher_verifier = relationship("User", foreign_keys=[teacher_verified_by])
    bank_remover = relationship("User", foreign_keys=[removed_from_bank_by])
    submitter = relationship("User", foreign_keys=[submitted_by])
    reviewer = relationship("User", foreign_keys=[reviewed_by])


class QuestionDuplicateReview(Base):
    __tablename__ = "question_duplicate_reviews"
    __table_args__ = (
        UniqueConstraint("question_a_id", "question_b_id", name="uq_dup_pair"),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_a_id = Column(
        Integer,
        ForeignKey("extracted_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_b_id = Column(
        Integer,
        ForeignKey("extracted_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    similarity_score = Column(Float, nullable=False)
    match_type = Column(String(20), nullable=False)  # Exact | Similar
    classification = Column(String(20), nullable=False)  # Same | Variant | Different
    notes = Column(Text, nullable=True)
    classified_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    classified_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    question_a = relationship("ExtractedQuestion", foreign_keys=[question_a_id])
    question_b = relationship("ExtractedQuestion", foreign_keys=[question_b_id])
    classifier = relationship("User", foreign_keys=[classified_by])


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    actor_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action = Column(String(80), nullable=False, index=True)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    actor = relationship("User")
    school = relationship("School")


class GeneratedQuestionPaper(Base):
    __tablename__ = "generated_question_papers"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    board_name = Column(String(150), nullable=False)
    class_name = Column(String(50), nullable=False)
    group_id = Column(Integer, ForeignKey("school_groups.id", ondelete="SET NULL"), nullable=True, index=True)
    group_name = Column(String(150), nullable=True)
    subject_id = Column(Integer, ForeignKey("group_subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    medium = Column(String(50), nullable=False)
    subject = Column(String(100), nullable=False)
    exam_name = Column(String(200), nullable=False)
    paper_heading = Column(String(250), nullable=False)
    school_name_heading = Column(String(200), nullable=False)
    academic_year = Column(String(20), nullable=False)
    exam_date = Column(String(30), nullable=True)
    duration = Column(String(60), nullable=False)
    max_marks = Column(Integer, nullable=False)
    instructions = Column(Text, nullable=True)
    generation_mode = Column(String(30), nullable=False, default="question_bank")
    syllabus_id = Column(Integer, ForeignKey("syllabuses.id", ondelete="SET NULL"), nullable=True)
    blueprint_id = Column(Integer, ForeignKey("blueprints.id", ondelete="SET NULL"), nullable=True)
    paper_status = Column(String(30), nullable=False, default="Draft")
    ai_provider = Column(String(80), nullable=True)
    source_previous_paper_ids_json = Column(Text, nullable=True)
    submitted_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    hod_decision_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    hod_decision_at = Column(DateTime(timezone=True), nullable=True)
    hod_comment = Column(Text, nullable=True)
    calculated_total_marks = Column(Integer, nullable=False, default=0)
    marks_valid = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    school = relationship("School")
    creator = relationship("User", foreign_keys=[created_by])
    submitter = relationship("User", foreign_keys=[submitted_by])
    hod_reviewer = relationship("User", foreign_keys=[hod_decision_by])
    sections = relationship(
        "GeneratedPaperSection",
        back_populates="generated_paper",
        cascade="all, delete-orphan",
        order_by="GeneratedPaperSection.section_order",
    )
    items = relationship(
        "GeneratedPaperItem",
        back_populates="generated_paper",
        cascade="all, delete-orphan",
        order_by="GeneratedPaperItem.sequential_number",
    )
    custom_questions = relationship(
        "GeneratedCustomQuestion",
        back_populates="generated_paper",
        cascade="all, delete-orphan",
        order_by="GeneratedCustomQuestion.sequential_number",
    )


class GeneratedPaperSection(Base):
    __tablename__ = "generated_paper_sections"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    generated_paper_id = Column(
        Integer,
        ForeignKey("generated_question_papers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_order = Column(Integer, nullable=False, default=1)
    section_name = Column(String(120), nullable=False)
    question_type = Column(String(60), nullable=False)
    num_questions = Column(Integer, nullable=False)
    marks_per_question = Column(Integer, nullable=False)
    allow_internal_or = Column(Boolean, nullable=False, default=False)
    allow_duplicates = Column(Boolean, nullable=False, default=False)
    section_total_marks = Column(Integer, nullable=False)

    generated_paper = relationship("GeneratedQuestionPaper", back_populates="sections")
    items = relationship(
        "GeneratedPaperItem",
        back_populates="section",
        cascade="all, delete-orphan",
        order_by="GeneratedPaperItem.sequential_number",
    )
    custom_questions = relationship(
        "GeneratedCustomQuestion",
        back_populates="section",
        cascade="all, delete-orphan",
        order_by="GeneratedCustomQuestion.sequential_number",
    )


class GeneratedPaperItem(Base):
    __tablename__ = "generated_paper_items"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    generated_paper_id = Column(
        Integer,
        ForeignKey("generated_question_papers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_id = Column(
        Integer,
        ForeignKey("generated_paper_sections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_id = Column(
        Integer,
        ForeignKey("extracted_questions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    or_question_id = Column(
        Integer,
        ForeignKey("extracted_questions.id", ondelete="SET NULL"),
        nullable=True,
    )
    sequential_number = Column(Integer, nullable=False)
    marks = Column(Integer, nullable=False)

    generated_paper = relationship("GeneratedQuestionPaper", back_populates="items")
    section = relationship("GeneratedPaperSection", back_populates="items")
    question = relationship("ExtractedQuestion", foreign_keys=[question_id])
    or_question = relationship("ExtractedQuestion", foreign_keys=[or_question_id])


# =====================================================================
# Module 1: System Administrator, Issues, Feedback, Updates, Error Logs
# =====================================================================
class SystemIssue(Base):
    __tablename__ = "system_issues"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    reported_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    category = Column(String(80), nullable=False, default="Bug")
    priority = Column(String(30), nullable=False, default="Medium")  # Low|Medium|High|Critical
    status = Column(String(30), nullable=False, default="New", index=True)  # New|In Progress|Resolved
    screenshot_filename = Column(String(255), nullable=True)
    screenshot_path = Column(String(500), nullable=True)
    admin_response = Column(Text, nullable=True)
    resolved_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    reporter = relationship("User", foreign_keys=[reported_by])
    resolver = relationship("User", foreign_keys=[resolved_by])


class SystemFeedback(Base):
    __tablename__ = "system_feedback"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    submitted_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    subject = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    category = Column(String(80), nullable=False, default="Suggestion")
    status = Column(String(30), nullable=False, default="Pending", index=True)
    admin_reply = Column(Text, nullable=True)
    replied_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    replied_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    submitter = relationship("User", foreign_keys=[submitted_by])
    replier = relationship("User", foreign_keys=[replied_by])


class SystemAnnouncement(Base):
    __tablename__ = "system_announcements"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    announcement_type = Column(String(40), nullable=False, default="Update")  # Update|Maintenance|Critical
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    creator = relationship("User")


class SystemNotification(Base):
    __tablename__ = "system_notifications"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    recipient_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    notification_type = Column(String(40), nullable=False, default="Info")
    reference_type = Column(String(50), nullable=True)
    reference_id = Column(Integer, nullable=True)
    is_read = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    recipient = relationship("User")


class SystemErrorLog(Base):
    __tablename__ = "system_error_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    method = Column(String(16), nullable=True)
    path = Column(String(300), nullable=True)
    status_code = Column(Integer, nullable=False, default=500)
    error_type = Column(String(150), nullable=False)
    message = Column(Text, nullable=False)
    traceback_text = Column(Text, nullable=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)



# =====================================================================
# Module 3: Teacher Syllabus Upload & Extraction
# =====================================================================
class Syllabus(Base):
    __tablename__ = "syllabuses"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    board_name = Column(String(150), nullable=False)
    class_name = Column(String(50), nullable=False)
    group_id = Column(Integer, ForeignKey("school_groups.id", ondelete="SET NULL"), nullable=True, index=True)
    group_name = Column(String(150), nullable=True)
    subject_id = Column(Integer, ForeignKey("group_subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    medium = Column(String(50), nullable=False)
    subject = Column(String(100), nullable=False)
    academic_year = Column(String(20), nullable=False)
    title = Column(String(200), nullable=False)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), unique=True, nullable=False)
    file_type = Column(String(20), nullable=False)
    file_size = Column(Integer, nullable=False)
    file_path = Column(String(500), nullable=False)
    extraction_status = Column(String(30), nullable=False, default="Completed")
    extraction_error = Column(Text, nullable=True)
    raw_text = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    school = relationship("School")
    uploader = relationship("User")
    units = relationship(
        "SyllabusUnit",
        back_populates="syllabus",
        cascade="all, delete-orphan",
        order_by="SyllabusUnit.order_index",
    )


class SyllabusUnit(Base):
    __tablename__ = "syllabus_units"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    syllabus_id = Column(
        Integer, ForeignKey("syllabuses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_number = Column(String(30), nullable=False)
    unit_name = Column(String(250), nullable=False)
    order_index = Column(Integer, nullable=False, default=1)

    syllabus = relationship("Syllabus", back_populates="units")
    chapters = relationship(
        "SyllabusChapter",
        back_populates="unit",
        cascade="all, delete-orphan",
        order_by="SyllabusChapter.order_index",
    )


class SyllabusChapter(Base):
    __tablename__ = "syllabus_chapters"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    syllabus_id = Column(
        Integer, ForeignKey("syllabuses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    unit_id = Column(
        Integer, ForeignKey("syllabus_units.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chapter_number = Column(String(30), nullable=True)
    chapter_name = Column(String(250), nullable=False)
    topics_json = Column(Text, nullable=True)
    order_index = Column(Integer, nullable=False, default=1)

    unit = relationship("SyllabusUnit", back_populates="chapters")


# =====================================================================
# Module 6: Reusable Blueprints
# =====================================================================
class Blueprint(Base):
    __tablename__ = "blueprints"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_by = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    name = Column(String(200), nullable=False)
    board_name = Column(String(150), nullable=False)
    class_name = Column(String(50), nullable=False)
    group_id = Column(Integer, ForeignKey("school_groups.id", ondelete="SET NULL"), nullable=True, index=True)
    group_name = Column(String(150), nullable=True)
    subject_id = Column(Integer, ForeignKey("group_subjects.id", ondelete="SET NULL"), nullable=True, index=True)
    medium = Column(String(50), nullable=False)
    subject = Column(String(100), nullable=False)
    academic_year = Column(String(20), nullable=False)
    exam_name = Column(String(200), nullable=False)
    max_marks = Column(Integer, nullable=False, default=100)
    duration = Column(String(60), nullable=False, default="3 Hours")
    instructions = Column(Text, nullable=True)
    syllabus_id = Column(Integer, ForeignKey("syllabuses.id", ondelete="SET NULL"), nullable=True)
    unit_weightage_json = Column(Text, nullable=True)
    chapter_weightage_json = Column(Text, nullable=True)
    difficulty_distribution_json = Column(Text, nullable=True)
    type_distribution_json = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    school = relationship("School")
    creator = relationship("User")
    syllabus = relationship("Syllabus")
    sections = relationship(
        "BlueprintSection",
        back_populates="blueprint",
        cascade="all, delete-orphan",
        order_by="BlueprintSection.section_order",
    )


class BlueprintSection(Base):
    __tablename__ = "blueprint_sections"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    blueprint_id = Column(
        Integer, ForeignKey("blueprints.id", ondelete="CASCADE"), nullable=False, index=True
    )
    section_order = Column(Integer, nullable=False, default=1)
    section_name = Column(String(120), nullable=False)
    question_type = Column(String(60), nullable=False)
    num_questions = Column(Integer, nullable=False)
    marks_per_question = Column(Integer, nullable=False)
    allow_internal_or = Column(Boolean, nullable=False, default=False)
    allow_duplicates = Column(Boolean, nullable=False, default=False)
    section_total_marks = Column(Integer, nullable=False)

    blueprint = relationship("Blueprint", back_populates="sections")


# =====================================================================
# Modules 4, 5 & 7: AI / Manual Generated Questions & History
# =====================================================================
class GeneratedCustomQuestion(Base):
    __tablename__ = "generated_custom_questions"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    generated_paper_id = Column(
        Integer,
        ForeignKey("generated_question_papers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_id = Column(
        Integer,
        ForeignKey("generated_paper_sections.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sequential_number = Column(Integer, nullable=False, default=1)
    question_text = Column(Text, nullable=False)
    or_alternative_text = Column(Text, nullable=True)
    options_json = Column(Text, nullable=True)
    subquestions_json = Column(Text, nullable=True)
    marks = Column(Integer, nullable=False, default=1)
    question_type = Column(String(60), nullable=False, default="Short Answer")
    difficulty = Column(String(30), nullable=False, default="Medium")
    unit_name = Column(String(200), nullable=True)
    chapter_name = Column(String(200), nullable=True)
    topic_name = Column(String(200), nullable=True)
    source_mode = Column(String(20), nullable=False, default="manual")  # ai | manual
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)


    generated_paper = relationship("GeneratedQuestionPaper", back_populates="custom_questions")
    section = relationship("GeneratedPaperSection", back_populates="custom_questions")


class PaperGenerationHistory(Base):
    __tablename__ = "paper_generation_history"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    generated_paper_id = Column(
        Integer,
        ForeignKey("generated_question_papers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    school_id = Column(Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False)
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    mode = Column(String(30), nullable=False)
    action = Column(String(80), nullable=False)
    details = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)



class SystemSetting(Base):
    __tablename__ = "system_settings"

    key = Column(String(100), primary_key=True, index=True)
    value = Column(String(255), nullable=False)
    description = Column(String(500), nullable=True)
    updated_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)



# =====================================================================
# School-Wise Flexible Class 12 Academic Groups & Group Subjects
# =====================================================================
class SchoolGroup(Base):
    __tablename__ = "school_groups"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    class_name = Column(String(50), nullable=False, default="Class 12")
    group_name = Column(String(150), nullable=False)
    group_code = Column(String(40), nullable=False)
    description = Column(String(300), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    school = relationship("School")
    creator = relationship("User")
    subjects = relationship(
        "GroupSubject",
        back_populates="group",
        cascade="all, delete-orphan",
        order_by="GroupSubject.subject_name",
    )


class GroupSubject(Base):
    __tablename__ = "group_subjects"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    group_id = Column(
        Integer, ForeignKey("school_groups.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject_name = Column(String(120), nullable=False)
    subject_code = Column(String(40), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    group = relationship("SchoolGroup", back_populates="subjects")


class PaperApprovalHistory(Base):
    __tablename__ = "paper_approval_history"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    generated_paper_id = Column(
        Integer,
        ForeignKey("generated_question_papers.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    actor_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    actor_role = Column(String(50), nullable=True)
    decision = Column(String(40), nullable=False)  # Submitted | Approved | Rejected | Returned for Correction
    comment = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    actor = relationship("User")


class QuestionBankRemovalLog(Base):
    __tablename__ = "question_bank_removal_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    question_id = Column(
        Integer,
        ForeignKey("extracted_questions.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    removed_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason = Column(Text, nullable=True)
    removed_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    question = relationship("ExtractedQuestion")
    remover = relationship("User")


class ModelExaminationPaper(Base):
    __tablename__ = "model_examination_papers"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="CASCADE"), nullable=False, index=True
    )
    uploaded_by = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    title = Column(String(200), nullable=False)
    original_filename = Column(String(255), nullable=False)
    stored_filename = Column(String(255), unique=True, nullable=False)
    file_path = Column(String(500), nullable=False)
    file_type = Column(String(20), nullable=False)
    file_size = Column(Integer, nullable=False)
    board_name = Column(String(150), nullable=False)
    class_name = Column(String(50), nullable=False, index=True)
    group_id = Column(
        Integer, ForeignKey("school_groups.id", ondelete="SET NULL"), nullable=True, index=True
    )
    group_name = Column(String(150), nullable=True)
    subject_id = Column(
        Integer, ForeignKey("group_subjects.id", ondelete="SET NULL"), nullable=True, index=True
    )
    subject = Column(String(100), nullable=False, index=True)
    medium = Column(String(50), nullable=False, default="English")
    academic_year = Column(String(20), nullable=False, index=True)
    examination_type = Column(String(100), nullable=False, default="Model Exam")
    max_marks = Column(Integer, nullable=False, default=100)
    duration = Column(String(60), nullable=False, default="3 Hours")
    status = Column(String(30), nullable=False, default="Active", index=True)  # Active | Archived
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    school = relationship("School")
    uploader = relationship("User")
