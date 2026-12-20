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
    school_id = Column(
        Integer, ForeignKey("schools.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)

    school = relationship("School", back_populates="users")
    uploaded_papers = relationship("QuestionPaper", back_populates="uploader")


class QuestionPaper(Base):
    __tablename__ = "question_papers"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    filename = Column(String(255), unique=True, nullable=False)
    original_filename = Column(String(255), nullable=False)
    board_name = Column(String(150), nullable=False)
    class_name = Column(String(50), nullable=False, index=True)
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
    uploader = relationship("User", back_populates="uploaded_papers")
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

    # Day 3 Review & Submission tracking
    status = Column(String(30), nullable=False, default="Pending Review", index=True)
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
