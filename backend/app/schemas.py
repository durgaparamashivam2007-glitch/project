from datetime import datetime
import re
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=1, max_length=255, description="Email ID or Username")
    password: str = Field(..., min_length=1, max_length=255)


class SchoolOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    school_name: str
    created_at: datetime
    sharing_enabled: bool = False
    user_count: int = 0
    paper_count: int = 0


class SchoolCreateRequest(BaseModel):
    school_name: str = Field(..., min_length=3, max_length=200)


class SchoolUpdateRequest(BaseModel):
    school_name: str = Field(..., min_length=3, max_length=200)


class SchoolSharingUpdateRequest(BaseModel):
    sharing_enabled: bool


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str
    phone_number: Optional[str] = None
    pending_email: Optional[str] = None
    school_id: Optional[int] = None
    school_name: Optional[str] = None
    created_at: datetime


class UserCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=150)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    role: str = Field(..., min_length=2, max_length=50)
    school_id: Optional[int] = None

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", cleaned):
            raise ValueError("Please provide a valid email address.")
        return cleaned


class UserUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    role: Optional[str] = Field(default=None, min_length=2, max_length=50)
    school_id: Optional[int] = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class PaperOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    original_filename: str
    board_name: str
    class_name: str
    group_id: Optional[int] = None
    group_name: Optional[str] = None
    subject_id: Optional[int] = None
    medium: str
    subject: str
    academic_year: str
    examination_type: str
    school_id: int
    school_name: str
    uploaded_by: int
    uploaded_by_name: str
    file_type: str
    file_size: int
    status: str
    uploaded_at: datetime
    pdf_type: Optional[str] = None
    page_count: Optional[int] = None
    ocr_engine: Optional[str] = None
    math_engine: Optional[str] = None
    extraction_status: Optional[str] = None
    extraction_error: Optional[str] = None
    extracted_at: Optional[datetime] = None
    extracted_question_count: int = 0


class PaperStatsOut(BaseModel):
    total_uploaded: int
    processing: int
    under_review: int
    approved: int
    rejected: int


class PaperListResponse(BaseModel):
    items: list[PaperOut]
    stats: PaperStatsOut
    total: int


class UploadMetadataOut(BaseModel):
    board_name: str
    classes: list[str]
    mediums: list[str]
    subjects: list[str]
    academic_years: list[str]
    examination_types: list[str]
    statuses: list[str]
    max_file_size_bytes: int
    max_participating_schools: int


class ActivityLogOut(BaseModel):
    id: int
    actor_id: Optional[int] = None
    actor_name: Optional[str] = None
    actor_role: Optional[str] = None
    school_id: Optional[int] = None
    school_name: Optional[str] = None
    action: str
    details: str
    created_at: datetime


class LabeledTextItem(BaseModel):
    label: str
    text: str


class ExtractedQuestionOut(BaseModel):
    id: int
    paper_id: int
    paper_name: str
    class_name: str
    group_name: Optional[str] = None
    subject: str
    academic_year: str
    school_id: int
    school_name: str
    order_index: int = 0
    page_number: Optional[int] = None
    section_name: Optional[str] = None
    question_number: str
    question_text: str
    marks: int
    question_type: str
    subquestions: list[LabeledTextItem] = []
    options: list[LabeledTextItem] = []
    has_or_alternative: bool = False
    or_alternative_text: Optional[str] = None
    math_expressions: list[str] = []
    extraction_source: Optional[str] = None
    ai_suggested_chapter: Optional[str] = None
    ai_suggested_topic: Optional[str] = None
    ai_difficulty: Optional[str] = None
    status: str
    verification_flag: str = "Clear"
    doubtful_reasons: list[str] = []
    teacher_verified_by_name: Optional[str] = None
    teacher_verified_at: Optional[datetime] = None
    teacher_verification_note: Optional[str] = None
    teacher_notes: Optional[str] = None
    submitted_by_name: Optional[str] = None
    submitted_at: Optional[datetime] = None
    hod_comment: Optional[str] = None
    reviewed_by_name: Optional[str] = None
    reviewed_at: Optional[datetime] = None
    updated_at: datetime
    created_at: datetime


class PaperExtractionResultOut(BaseModel):
    paper: PaperOut
    raw_extracted_text: Optional[str] = None
    questions: list[ExtractedQuestionOut] = []
    total_questions: int = 0
    mcq_count: int = 0
    or_count: int = 0
    math_question_count: int = 0


class ExtractedQuestionCreateRequest(BaseModel):
    paper_id: int
    question_number: str = Field(..., min_length=1, max_length=30)
    question_text: str = Field(..., min_length=3)
    marks: int = Field(default=1, ge=1, le=50)
    question_type: str = Field(default="Short Answer", min_length=2, max_length=60)
    page_number: Optional[int] = Field(default=None, ge=1)
    section_name: Optional[str] = Field(default=None, max_length=100)
    ai_suggested_chapter: Optional[str] = Field(default=None, max_length=150)
    ai_suggested_topic: Optional[str] = Field(default=None, max_length=150)
    ai_difficulty: Optional[str] = Field(default=None, max_length=40)
    teacher_notes: Optional[str] = None


class ExtractedQuestionUpdateRequest(BaseModel):
    question_number: Optional[str] = Field(default=None, min_length=1, max_length=30)
    question_text: Optional[str] = Field(default=None, min_length=3)
    marks: Optional[int] = Field(default=None, ge=1, le=50)
    question_type: Optional[str] = Field(default=None, min_length=2, max_length=60)
    section_name: Optional[str] = Field(default=None, max_length=100)
    page_number: Optional[int] = Field(default=None, ge=1)
    options: Optional[list[LabeledTextItem]] = None
    subquestions: Optional[list[LabeledTextItem]] = None
    has_or_alternative: Optional[bool] = None
    or_alternative_text: Optional[str] = None
    ai_suggested_chapter: Optional[str] = Field(default=None, max_length=150)
    ai_suggested_topic: Optional[str] = Field(default=None, max_length=150)
    ai_difficulty: Optional[str] = Field(default=None, max_length=40)
    teacher_notes: Optional[str] = None


class QuestionSplitRequest(BaseModel):
    first_question_number: str = Field(..., min_length=1, max_length=30)
    first_text: str = Field(..., min_length=3)
    first_marks: int = Field(..., ge=1, le=50)
    second_question_number: str = Field(..., min_length=1, max_length=30)
    second_text: str = Field(..., min_length=3)
    second_marks: int = Field(..., ge=1, le=50)


class QuestionMergeRequest(BaseModel):
    primary_question_id: int
    secondary_question_id: int
    merged_question_number: Optional[str] = Field(default=None, min_length=1, max_length=30)
    merged_text: Optional[str] = Field(default=None, min_length=3)
    merged_marks: Optional[int] = Field(default=None, ge=1, le=50)


class QuestionReorderRequest(BaseModel):
    ordered_question_ids: list[int] = Field(..., min_length=1)


class DuplicatePairOut(BaseModel):
    question_a: ExtractedQuestionOut
    question_b: ExtractedQuestionOut
    similarity_score: float
    match_type: str  # Exact | Similar
    classification: Optional[str] = None  # Same | Variant | Different | None
    notes: Optional[str] = None
    classified_by_name: Optional[str] = None
    classified_at: Optional[datetime] = None


class DuplicateClassifyRequest(BaseModel):
    question_a_id: int
    question_b_id: int
    classification: str = Field(..., pattern="^(Same|Variant|Different)$")
    notes: Optional[str] = Field(default=None, max_length=500)


class QuestionBankFiltersOut(BaseModel):
    classes: list[str]
    subjects: list[str]
    chapters: list[str]
    topics: list[str]
    marks_options: list[int]
    question_types: list[str]
    difficulties: list[str]
    academic_years: list[str]


class TeacherVerifyQuestionRequest(BaseModel):
    decision: str = Field(..., pattern="^(Approved|Rejected)$")
    note: Optional[str] = Field(default=None, max_length=1000)


class QuestionApproveRequest(BaseModel):
    comment: Optional[str] = Field(default=None, max_length=1000)


class QuestionRejectRequest(BaseModel):
    comment: str = Field(..., min_length=3, max_length=1000)


class SchoolPaperSummaryOut(BaseModel):
    school_id: int
    school_name: str
    sharing_enabled: bool
    user_count: int
    total_papers: int
    uploaded_count: int
    processing_count: int
    in_review_count: int
    approved_count: int
    rejected_count: int


class PlatformOverviewOut(BaseModel):
    total_schools: int
    max_schools: int
    total_users: int
    paper_stats: PaperStatsOut
    schools_summary: list[SchoolPaperSummaryOut]


class SchoolAdminOverviewOut(BaseModel):
    school_id: int
    school_name: str
    sharing_enabled: bool
    teacher_count: int
    hod_count: int
    school_admin_count: int
    paper_stats: PaperStatsOut


class TeacherOverviewOut(BaseModel):
    school_name: Optional[str] = None
    my_papers_count: int
    my_paper_stats: PaperStatsOut
    extracted_pending_count: int
    submitted_to_hod_count: int = 0
    approved_bank_count: int


class SubjectApprovalSummaryOut(BaseModel):
    subject: str
    submitted_count: int = 0
    pending_count: int
    approved_count: int
    rejected_count: int


class HodOverviewOut(BaseModel):
    school_name: Optional[str] = None
    pending_reviews: int = 0
    submitted_reviews: int = 0
    approved_questions: int = 0
    rejected_questions: int = 0
    total_questions: int = 0
    approval_rate: float = 0.0
    subject_breakdown: list[SubjectApprovalSummaryOut] = []
    # Newly Generated Question Paper Approval metrics (HOD's primary workflow)
    pending_paper_approvals: int = 0
    returned_papers: int = 0
    approved_papers: int = 0
    rejected_papers: int = 0
    total_generated_papers: int = 0
    paper_approval_rate: float = 0.0


# Day 4: Generated Question Paper & Blueprint Schemas
class GeneratedPaperItemIn(BaseModel):
    question_id: int
    or_question_id: Optional[int] = None


class GeneratedPaperSectionIn(BaseModel):
    section_name: str = Field(..., min_length=1, max_length=120)
    question_type: str = Field(..., min_length=2, max_length=60)
    num_questions: int = Field(..., ge=1, le=100)
    marks_per_question: int = Field(..., ge=1, le=50)
    allow_internal_or: bool = False
    allow_duplicates: bool = False
    items: list[GeneratedPaperItemIn] = []


class GeneratedPaperCreateRequest(BaseModel):
    board_name: str = Field(..., min_length=3, max_length=150)
    class_name: str = Field(..., min_length=2, max_length=50)
    medium: str = Field(..., min_length=2, max_length=50)
    subject: str = Field(..., min_length=2, max_length=100)
    exam_name: str = Field(..., min_length=2, max_length=200)
    paper_heading: Optional[str] = Field(default=None, max_length=250)
    school_name_heading: Optional[str] = Field(default=None, max_length=200)
    academic_year: str = Field(..., min_length=4, max_length=20)
    exam_date: Optional[str] = Field(default=None, max_length=30)
    duration: str = Field(..., min_length=1, max_length=60)
    max_marks: int = Field(..., ge=1, le=500)
    instructions: Optional[str] = None
    include_shared_bank: bool = False
    sections: list[GeneratedPaperSectionIn] = Field(..., min_length=1)


class GeneratedPaperUpdateRequest(BaseModel):
    exam_name: Optional[str] = Field(default=None, min_length=2, max_length=200)
    paper_heading: Optional[str] = Field(default=None, min_length=2, max_length=250)
    school_name_heading: Optional[str] = Field(default=None, min_length=2, max_length=200)
    exam_date: Optional[str] = Field(default=None, max_length=30)
    duration: Optional[str] = Field(default=None, min_length=1, max_length=60)
    max_marks: Optional[int] = Field(default=None, ge=1, le=500)
    instructions: Optional[str] = None
    include_shared_bank: bool = False
    sections: Optional[list[GeneratedPaperSectionIn]] = None


class SectionMarksSummaryOut(BaseModel):
    section_name: str
    question_type: str
    expected_count: int
    selected_count: int
    marks_per_question: int
    blueprint_total_marks: int
    selected_total_marks: int
    valid: bool
    errors: list[str] = []


class MarksValidationOut(BaseModel):
    valid: bool
    max_marks: int
    blueprint_total_marks: int
    selected_total_marks: int
    section_summaries: list[SectionMarksSummaryOut] = []
    errors: list[str] = []


class GeneratedPaperItemOut(BaseModel):
    id: int
    sequential_number: int
    marks: int
    question: ExtractedQuestionOut
    or_question: Optional[ExtractedQuestionOut] = None


class GeneratedPaperSectionOut(BaseModel):
    id: int
    section_order: int
    section_name: str
    question_type: str
    num_questions: int
    marks_per_question: int
    allow_internal_or: bool
    allow_duplicates: bool
    section_total_marks: int
    items: list[GeneratedPaperItemOut] = []


class GeneratedPaperSummaryOut(BaseModel):
    id: int
    school_id: int
    school_name: str
    created_by_name: str
    board_name: str
    class_name: str
    medium: str
    subject: str
    exam_name: str
    paper_heading: str
    academic_year: str
    exam_date: Optional[str] = None
    duration: str
    max_marks: int
    calculated_total_marks: int
    marks_valid: bool
    section_count: int
    question_count: int
    created_at: datetime
    updated_at: datetime


class GeneratedPaperDetailOut(BaseModel):
    id: int
    school_id: int
    school_name: str
    created_by_name: str
    board_name: str
    class_name: str
    medium: str
    subject: str
    exam_name: str
    paper_heading: str
    school_name_heading: str
    academic_year: str
    exam_date: Optional[str] = None
    duration: str
    max_marks: int
    instructions: str
    calculated_total_marks: int
    marks_valid: bool
    sections: list[GeneratedPaperSectionOut] = []
    validation: MarksValidationOut
    created_at: datetime
    updated_at: datetime
