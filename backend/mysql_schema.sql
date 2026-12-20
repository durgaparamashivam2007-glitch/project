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
