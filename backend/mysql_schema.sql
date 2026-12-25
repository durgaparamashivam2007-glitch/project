-- MySQL Reference Schema for PS 07: Board Question Paper Digitisation & Academic Content Governance
-- SQLAlchemy also creates these tables automatically on startup via Base.metadata.create_all().

CREATE DATABASE IF NOT EXISTS ps07_question_papers
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE ps07_question_papers;

CREATE TABLE IF NOT EXISTS schools (
  id INT NOT NULL AUTO_INCREMENT,
  school_name VARCHAR(200) NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_schools_name (school_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS users (
  id INT NOT NULL AUTO_INCREMENT,
  name VARCHAR(150) NOT NULL,
  email VARCHAR(255) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role VARCHAR(50) NOT NULL,
  phone_number VARCHAR(30) NULL,
  pending_email VARCHAR(255) NULL,
  email_verify_token VARCHAR(128) NULL,
  email_verify_expires_at DATETIME NULL,
  school_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_users_email (email),
  KEY idx_users_school_id (school_id),
  CONSTRAINT fk_users_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS school_sharing_policies (
  id INT NOT NULL AUTO_INCREMENT,
  school_id INT NOT NULL,
  sharing_enabled TINYINT(1) NOT NULL DEFAULT 0,
  updated_by INT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_sharing_school (school_id),
  CONSTRAINT fk_sharing_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_sharing_updater FOREIGN KEY (updated_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS question_papers (
  id INT NOT NULL AUTO_INCREMENT,
  filename VARCHAR(255) NOT NULL,
  original_filename VARCHAR(255) NOT NULL,
  board_name VARCHAR(150) NOT NULL,
  class_name VARCHAR(50) NOT NULL,
  group_id INT NULL,
  group_name VARCHAR(150) NULL,
  subject_id INT NULL,
  medium VARCHAR(50) NOT NULL,
  subject VARCHAR(100) NOT NULL,
  academic_year VARCHAR(20) NOT NULL,
  examination_type VARCHAR(100) NOT NULL,
  school_id INT NOT NULL,
  uploaded_by INT NOT NULL,
  file_type VARCHAR(20) NOT NULL,
  file_size INT NOT NULL,
  file_path VARCHAR(500) NOT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'Uploaded',
  uploaded_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  is_deleted TINYINT(1) NOT NULL DEFAULT 0,
  deleted_by INT NULL,
  deleted_at DATETIME NULL,
  pdf_type VARCHAR(30) NULL,
  page_count INT NULL,
  ocr_engine VARCHAR(150) NULL,
  math_engine VARCHAR(150) NULL,
  extraction_status VARCHAR(30) NULL DEFAULT 'Pending',
  extraction_error TEXT NULL,
  raw_extracted_text LONGTEXT NULL,
  extracted_at DATETIME NULL,
  PRIMARY KEY (id),
  UNIQUE KEY uq_papers_filename (filename),
  KEY idx_papers_class (class_name),
  KEY idx_papers_subject (subject),
  KEY idx_papers_school (school_id),
  KEY idx_papers_uploaded_by (uploaded_by),
  KEY idx_papers_status (status),
  CONSTRAINT fk_papers_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_papers_user FOREIGN KEY (uploaded_by) REFERENCES users (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS extracted_questions (
  id INT NOT NULL AUTO_INCREMENT,
  paper_id INT NOT NULL,
  school_id INT NOT NULL,
  created_by INT NULL,
  order_index INT NOT NULL DEFAULT 0,
  page_number INT NULL,
  section_name VARCHAR(100) NULL,
  question_number VARCHAR(30) NOT NULL,
  question_text TEXT NOT NULL,
  marks INT NOT NULL DEFAULT 1,
  question_type VARCHAR(60) NOT NULL DEFAULT 'Short Answer',
  subquestions_json TEXT NULL,
  options_json TEXT NULL,
  has_or_alternative TINYINT(1) NOT NULL DEFAULT 0,
  or_alternative_text TEXT NULL,
  math_expressions_json TEXT NULL,
  extraction_source VARCHAR(60) NULL,
  ai_suggested_chapter VARCHAR(150) NULL,
  ai_suggested_topic VARCHAR(150) NULL,
  ai_difficulty VARCHAR(40) NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'Pending Review',
  verification_flag VARCHAR(20) NOT NULL DEFAULT 'Clear',
  doubtful_reasons_json TEXT NULL,
  teacher_verified_by INT NULL,
  teacher_verified_at DATETIME NULL,
  teacher_verification_note TEXT NULL,
  removed_from_bank TINYINT(1) NOT NULL DEFAULT 0,
  removed_from_bank_by INT NULL,
  removed_from_bank_at DATETIME NULL,
  removed_from_bank_reason TEXT NULL,
  teacher_notes TEXT NULL,
  submitted_by INT NULL,
  submitted_at DATETIME NULL,
  hod_comment TEXT NULL,
  reviewed_by INT NULL,
  reviewed_at DATETIME NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_eq_paper (paper_id),
  KEY idx_eq_school (school_id),
  KEY idx_eq_status (status),
  CONSTRAINT fk_eq_paper FOREIGN KEY (paper_id) REFERENCES question_papers (id) ON DELETE CASCADE,
  CONSTRAINT fk_eq_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_eq_creator FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE SET NULL,
  CONSTRAINT fk_eq_submitter FOREIGN KEY (submitted_by) REFERENCES users (id) ON DELETE SET NULL,
  CONSTRAINT fk_eq_reviewer FOREIGN KEY (reviewed_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS question_duplicate_reviews (
  id INT NOT NULL AUTO_INCREMENT,
  school_id INT NOT NULL,
  question_a_id INT NOT NULL,
  question_b_id INT NOT NULL,
  similarity_score FLOAT NOT NULL,
  match_type VARCHAR(20) NOT NULL,
  classification VARCHAR(20) NOT NULL,
  notes TEXT NULL,
  classified_by INT NULL,
  classified_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_dup_pair (question_a_id, question_b_id),
  CONSTRAINT fk_dup_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_dup_qa FOREIGN KEY (question_a_id) REFERENCES extracted_questions (id) ON DELETE CASCADE,
  CONSTRAINT fk_dup_qb FOREIGN KEY (question_b_id) REFERENCES extracted_questions (id) ON DELETE CASCADE,
  CONSTRAINT fk_dup_classifier FOREIGN KEY (classified_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS activity_logs (
  id INT NOT NULL AUTO_INCREMENT,
  actor_id INT NULL,
  school_id INT NULL,
  action VARCHAR(80) NOT NULL,
  details TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_logs_actor (actor_id),
  KEY idx_logs_school (school_id),
  KEY idx_logs_action (action),
  CONSTRAINT fk_logs_actor FOREIGN KEY (actor_id) REFERENCES users (id) ON DELETE SET NULL,
  CONSTRAINT fk_logs_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


CREATE TABLE IF NOT EXISTS generated_question_papers (
  id INT NOT NULL AUTO_INCREMENT,
  school_id INT NOT NULL,
  created_by INT NOT NULL,
  board_name VARCHAR(150) NOT NULL,
  class_name VARCHAR(50) NOT NULL,
  group_id INT NULL,
  group_name VARCHAR(150) NULL,
  subject_id INT NULL,
  medium VARCHAR(50) NOT NULL,
  subject VARCHAR(100) NOT NULL,
  exam_name VARCHAR(200) NOT NULL,
  paper_heading VARCHAR(250) NOT NULL,
  school_name_heading VARCHAR(200) NOT NULL,
  academic_year VARCHAR(20) NOT NULL,
  exam_date VARCHAR(30) NULL,
  duration VARCHAR(60) NOT NULL,
  max_marks INT NOT NULL,
  instructions TEXT NULL,
  generation_mode VARCHAR(30) NOT NULL DEFAULT 'question_bank',
  syllabus_id INT NULL,
  blueprint_id INT NULL,
  paper_status VARCHAR(30) NOT NULL DEFAULT 'Draft',
  ai_provider VARCHAR(80) NULL,
  source_previous_paper_ids_json TEXT NULL,
  submitted_by INT NULL,
  submitted_at DATETIME NULL,
  hod_decision_by INT NULL,
  hod_decision_at DATETIME NULL,
  hod_comment TEXT NULL,
  calculated_total_marks INT NOT NULL DEFAULT 0,
  marks_valid TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_gp_school (school_id),
  KEY idx_gp_creator (created_by),
  CONSTRAINT fk_gp_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_gp_creator FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS generated_paper_sections (
  id INT NOT NULL AUTO_INCREMENT,
  generated_paper_id INT NOT NULL,
  section_order INT NOT NULL DEFAULT 1,
  section_name VARCHAR(120) NOT NULL,
  question_type VARCHAR(60) NOT NULL,
  num_questions INT NOT NULL,
  marks_per_question INT NOT NULL,
  allow_internal_or TINYINT(1) NOT NULL DEFAULT 0,
  allow_duplicates TINYINT(1) NOT NULL DEFAULT 0,
  section_total_marks INT NOT NULL,
  PRIMARY KEY (id),
  KEY idx_gps_paper (generated_paper_id),
  CONSTRAINT fk_gps_paper FOREIGN KEY (generated_paper_id) REFERENCES generated_question_papers (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS generated_paper_items (
  id INT NOT NULL AUTO_INCREMENT,
  generated_paper_id INT NOT NULL,
  section_id INT NOT NULL,
  question_id INT NOT NULL,
  or_question_id INT NULL,
  sequential_number INT NOT NULL,
  marks INT NOT NULL,
  PRIMARY KEY (id),
  KEY idx_gpi_paper (generated_paper_id),
  KEY idx_gpi_section (section_id),
  CONSTRAINT fk_gpi_paper FOREIGN KEY (generated_paper_id) REFERENCES generated_question_papers (id) ON DELETE CASCADE,
  CONSTRAINT fk_gpi_section FOREIGN KEY (section_id) REFERENCES generated_paper_sections (id) ON DELETE CASCADE,
  CONSTRAINT fk_gpi_question FOREIGN KEY (question_id) REFERENCES extracted_questions (id) ON DELETE RESTRICT,
  CONSTRAINT fk_gpi_or_question FOREIGN KEY (or_question_id) REFERENCES extracted_questions (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Module 1: System Administrator, Issues, Feedback, Updates, Error Logs
-- =====================================================================
CREATE TABLE IF NOT EXISTS system_issues (
  id INT NOT NULL AUTO_INCREMENT,
  reported_by INT NULL,
  title VARCHAR(200) NOT NULL,
  description TEXT NOT NULL,
  category VARCHAR(80) NOT NULL DEFAULT 'Bug',
  priority VARCHAR(30) NOT NULL DEFAULT 'Medium',
  status VARCHAR(30) NOT NULL DEFAULT 'New',
  screenshot_filename VARCHAR(255) NULL,
  screenshot_path VARCHAR(500) NULL,
  admin_response TEXT NULL,
  resolved_by INT NULL,
  resolved_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_si_reported_by (reported_by),
  KEY idx_si_status (status),
  CONSTRAINT fk_si_reporter FOREIGN KEY (reported_by) REFERENCES users (id) ON DELETE SET NULL,
  CONSTRAINT fk_si_resolver FOREIGN KEY (resolved_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS system_feedback (
  id INT NOT NULL AUTO_INCREMENT,
  submitted_by INT NULL,
  subject VARCHAR(200) NOT NULL,
  message TEXT NOT NULL,
  category VARCHAR(80) NOT NULL DEFAULT 'Suggestion',
  status VARCHAR(30) NOT NULL DEFAULT 'Pending',
  admin_reply TEXT NULL,
  replied_by INT NULL,
  replied_at DATETIME NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_sf_submitted_by (submitted_by),
  KEY idx_sf_status (status),
  CONSTRAINT fk_sf_submitter FOREIGN KEY (submitted_by) REFERENCES users (id) ON DELETE SET NULL,
  CONSTRAINT fk_sf_replier FOREIGN KEY (replied_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS system_announcements (
  id INT NOT NULL AUTO_INCREMENT,
  created_by INT NULL,
  title VARCHAR(200) NOT NULL,
  message TEXT NOT NULL,
  announcement_type VARCHAR(40) NOT NULL DEFAULT 'Update',
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_sa_creator FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS system_notifications (
  id INT NOT NULL AUTO_INCREMENT,
  recipient_id INT NOT NULL,
  title VARCHAR(200) NOT NULL,
  message TEXT NOT NULL,
  notification_type VARCHAR(40) NOT NULL DEFAULT 'Info',
  reference_type VARCHAR(50) NULL,
  reference_id INT NULL,
  is_read TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_sn_recipient (recipient_id),
  CONSTRAINT fk_sn_recipient FOREIGN KEY (recipient_id) REFERENCES users (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS system_error_logs (
  id INT NOT NULL AUTO_INCREMENT,
  method VARCHAR(16) NULL,
  path VARCHAR(300) NULL,
  status_code INT NOT NULL DEFAULT 500,
  error_type VARCHAR(150) NOT NULL,
  message TEXT NOT NULL,
  traceback_text LONGTEXT NULL,
  user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  CONSTRAINT fk_sel_user FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Module 3: Teacher Syllabus Upload & Extraction
-- =====================================================================
CREATE TABLE IF NOT EXISTS syllabuses (
  id INT NOT NULL AUTO_INCREMENT,
  school_id INT NOT NULL,
  uploaded_by INT NOT NULL,
  board_name VARCHAR(150) NOT NULL,
  class_name VARCHAR(50) NOT NULL,
  group_id INT NULL,
  group_name VARCHAR(150) NULL,
  subject_id INT NULL,
  medium VARCHAR(50) NOT NULL,
  subject VARCHAR(100) NOT NULL,
  academic_year VARCHAR(20) NOT NULL,
  title VARCHAR(200) NOT NULL,
  original_filename VARCHAR(255) NOT NULL,
  stored_filename VARCHAR(255) NOT NULL,
  file_type VARCHAR(20) NOT NULL,
  file_size INT NOT NULL,
  file_path VARCHAR(500) NOT NULL,
  extraction_status VARCHAR(30) NOT NULL DEFAULT 'Completed',
  extraction_error TEXT NULL,
  raw_text LONGTEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_syllabuses_stored (stored_filename),
  KEY idx_syl_school (school_id),
  KEY idx_syl_uploader (uploaded_by),
  CONSTRAINT fk_syl_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_syl_uploader FOREIGN KEY (uploaded_by) REFERENCES users (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS syllabus_units (
  id INT NOT NULL AUTO_INCREMENT,
  syllabus_id INT NOT NULL,
  unit_number VARCHAR(30) NOT NULL,
  unit_name VARCHAR(250) NOT NULL,
  order_index INT NOT NULL DEFAULT 1,
  PRIMARY KEY (id),
  KEY idx_su_syllabus (syllabus_id),
  CONSTRAINT fk_su_syllabus FOREIGN KEY (syllabus_id) REFERENCES syllabuses (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS syllabus_chapters (
  id INT NOT NULL AUTO_INCREMENT,
  syllabus_id INT NOT NULL,
  unit_id INT NOT NULL,
  chapter_number VARCHAR(30) NULL,
  chapter_name VARCHAR(250) NOT NULL,
  topics_json TEXT NULL,
  order_index INT NOT NULL DEFAULT 1,
  PRIMARY KEY (id),
  KEY idx_sc_syllabus (syllabus_id),
  KEY idx_sc_unit (unit_id),
  CONSTRAINT fk_sc_syllabus FOREIGN KEY (syllabus_id) REFERENCES syllabuses (id) ON DELETE CASCADE,
  CONSTRAINT fk_sc_unit FOREIGN KEY (unit_id) REFERENCES syllabus_units (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Module 6: Reusable Blueprints
-- =====================================================================
CREATE TABLE IF NOT EXISTS blueprints (
  id INT NOT NULL AUTO_INCREMENT,
  school_id INT NOT NULL,
  created_by INT NOT NULL,
  name VARCHAR(200) NOT NULL,
  board_name VARCHAR(150) NOT NULL,
  class_name VARCHAR(50) NOT NULL,
  group_id INT NULL,
  group_name VARCHAR(150) NULL,
  subject_id INT NULL,
  medium VARCHAR(50) NOT NULL,
  subject VARCHAR(100) NOT NULL,
  academic_year VARCHAR(20) NOT NULL,
  exam_name VARCHAR(200) NOT NULL,
  max_marks INT NOT NULL DEFAULT 100,
  duration VARCHAR(60) NOT NULL DEFAULT '3 Hours',
  instructions TEXT NULL,
  syllabus_id INT NULL,
  unit_weightage_json TEXT NULL,
  chapter_weightage_json TEXT NULL,
  difficulty_distribution_json TEXT NULL,
  type_distribution_json TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_bp_school (school_id),
  KEY idx_bp_creator (created_by),
  CONSTRAINT fk_bp_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_bp_creator FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE RESTRICT,
  CONSTRAINT fk_bp_syllabus FOREIGN KEY (syllabus_id) REFERENCES syllabuses (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS blueprint_sections (
  id INT NOT NULL AUTO_INCREMENT,
  blueprint_id INT NOT NULL,
  section_order INT NOT NULL DEFAULT 1,
  section_name VARCHAR(120) NOT NULL,
  question_type VARCHAR(60) NOT NULL,
  num_questions INT NOT NULL,
  marks_per_question INT NOT NULL,
  allow_internal_or TINYINT(1) NOT NULL DEFAULT 0,
  allow_duplicates TINYINT(1) NOT NULL DEFAULT 0,
  section_total_marks INT NOT NULL,
  PRIMARY KEY (id),
  KEY idx_bps_blueprint (blueprint_id),
  CONSTRAINT fk_bps_blueprint FOREIGN KEY (blueprint_id) REFERENCES blueprints (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- Modules 4, 5 & 7: AI / Manual Generated Questions & History
-- =====================================================================
CREATE TABLE IF NOT EXISTS generated_custom_questions (
  id INT NOT NULL AUTO_INCREMENT,
  generated_paper_id INT NOT NULL,
  section_id INT NOT NULL,
  sequential_number INT NOT NULL DEFAULT 1,
  question_text TEXT NOT NULL,
  or_alternative_text TEXT NULL,
  options_json TEXT NULL,
  subquestions_json TEXT NULL,
  marks INT NOT NULL DEFAULT 1,
  question_type VARCHAR(60) NOT NULL DEFAULT 'Short Answer',
  difficulty VARCHAR(30) NOT NULL DEFAULT 'Medium',
  unit_name VARCHAR(200) NULL,
  chapter_name VARCHAR(200) NULL,
  topic_name VARCHAR(200) NULL,
  source_mode VARCHAR(20) NOT NULL DEFAULT 'manual',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_gcq_paper (generated_paper_id),
  KEY idx_gcq_section (section_id),
  CONSTRAINT fk_gcq_paper FOREIGN KEY (generated_paper_id) REFERENCES generated_question_papers (id) ON DELETE CASCADE,
  CONSTRAINT fk_gcq_section FOREIGN KEY (section_id) REFERENCES generated_paper_sections (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS paper_generation_history (
  id INT NOT NULL AUTO_INCREMENT,
  generated_paper_id INT NULL,
  school_id INT NOT NULL,
  actor_id INT NULL,
  mode VARCHAR(30) NOT NULL,
  action VARCHAR(80) NOT NULL,
  details TEXT NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_pgh_paper (generated_paper_id),
  KEY idx_pgh_school (school_id),
  CONSTRAINT fk_pgh_paper FOREIGN KEY (generated_paper_id) REFERENCES generated_question_papers (id) ON DELETE SET NULL,
  CONSTRAINT fk_pgh_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_pgh_actor FOREIGN KEY (actor_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS system_settings (
  `key` VARCHAR(100) NOT NULL,
  `value` VARCHAR(255) NOT NULL,
  description VARCHAR(500) NULL,
  updated_by INT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`key`),
  CONSTRAINT fk_ss_updater FOREIGN KEY (updated_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- =====================================================================
-- School-Wise Flexible Class 12 Academic Groups & Subjects
-- =====================================================================
CREATE TABLE IF NOT EXISTS school_groups (
  id INT NOT NULL AUTO_INCREMENT,
  school_id INT NOT NULL,
  class_name VARCHAR(50) NOT NULL DEFAULT 'Class 12',
  group_name VARCHAR(150) NOT NULL,
  group_code VARCHAR(40) NOT NULL,
  description VARCHAR(300) NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_by INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_school_group_code (school_id, class_name, group_code),
  UNIQUE KEY uq_school_group_name (school_id, class_name, group_name),
  KEY idx_sg_school (school_id),
  CONSTRAINT fk_sg_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_sg_creator FOREIGN KEY (created_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS group_subjects (
  id INT NOT NULL AUTO_INCREMENT,
  school_id INT NOT NULL,
  group_id INT NOT NULL,
  subject_name VARCHAR(120) NOT NULL,
  subject_code VARCHAR(40) NULL,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_group_subject_name (group_id, subject_name),
  KEY idx_gs_school (school_id),
  KEY idx_gs_group (group_id),
  CONSTRAINT fk_gs_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_gs_group FOREIGN KEY (group_id) REFERENCES school_groups (id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS paper_approval_history (
  id INT NOT NULL AUTO_INCREMENT,
  generated_paper_id INT NOT NULL,
  school_id INT NOT NULL,
  actor_id INT NULL,
  actor_role VARCHAR(50) NULL,
  decision VARCHAR(40) NOT NULL,
  comment TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_pah_paper (generated_paper_id),
  KEY idx_pah_school (school_id),
  CONSTRAINT fk_pah_paper FOREIGN KEY (generated_paper_id) REFERENCES generated_question_papers (id) ON DELETE CASCADE,
  CONSTRAINT fk_pah_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_pah_actor FOREIGN KEY (actor_id) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS question_bank_removal_logs (
  id INT NOT NULL AUTO_INCREMENT,
  question_id INT NOT NULL,
  school_id INT NOT NULL,
  removed_by INT NULL,
  reason TEXT NULL,
  removed_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  KEY idx_qbrl_question (question_id),
  KEY idx_qbrl_school (school_id),
  CONSTRAINT fk_qbrl_question FOREIGN KEY (question_id) REFERENCES extracted_questions (id) ON DELETE RESTRICT,
  CONSTRAINT fk_qbrl_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_qbrl_user FOREIGN KEY (removed_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS model_examination_papers (
  id INT NOT NULL AUTO_INCREMENT,
  school_id INT NOT NULL,
  uploaded_by INT NULL,
  title VARCHAR(200) NOT NULL,
  original_filename VARCHAR(255) NOT NULL,
  stored_filename VARCHAR(255) NOT NULL,
  file_path VARCHAR(500) NOT NULL,
  file_type VARCHAR(20) NOT NULL,
  file_size INT NOT NULL,
  board_name VARCHAR(150) NOT NULL,
  class_name VARCHAR(50) NOT NULL,
  group_id INT NULL,
  group_name VARCHAR(150) NULL,
  subject_id INT NULL,
  subject VARCHAR(100) NOT NULL,
  medium VARCHAR(50) NOT NULL DEFAULT 'English',
  academic_year VARCHAR(20) NOT NULL,
  examination_type VARCHAR(100) NOT NULL DEFAULT 'Model Exam',
  max_marks INT NOT NULL DEFAULT 100,
  duration VARCHAR(60) NOT NULL DEFAULT '3 Hours',
  status VARCHAR(30) NOT NULL DEFAULT 'Active',
  notes TEXT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uq_mep_stored (stored_filename),
  KEY idx_mep_school (school_id),
  KEY idx_mep_class (class_name),
  KEY idx_mep_subject (subject),
  KEY idx_mep_status (status),
  CONSTRAINT fk_mep_school FOREIGN KEY (school_id) REFERENCES schools (id) ON DELETE CASCADE,
  CONSTRAINT fk_mep_user FOREIGN KEY (uploaded_by) REFERENCES users (id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
