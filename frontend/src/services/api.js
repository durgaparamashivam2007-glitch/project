const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const TOKEN_STORAGE_KEY = "ps07_auth_token";

export function getStoredToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function apiFetch(path, options = {}) {
  const token = getStoredToken();
  const headers = {
    ...(options.headers || {}),
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  if (
    options.body &&
    !(options.body instanceof FormData) &&
    !headers["Content-Type"]
  ) {
    headers["Content-Type"] = "application/json";
  }

  const timeoutMs = options.timeoutMs || 25000;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers,
      signal: options.signal || controller.signal,
    });
  } catch (err) {
    clearTimeout(timer);
    if (err && err.name === "AbortError") {
      throw new Error(
        "Request timed out while waiting for the backend server. Please click Retry."
      );
    }
    throw new Error(
      err?.message || "Network error: unable to reach the backend server."
    );
  } finally {
    clearTimeout(timer);
  }

  if (!response.ok) {
    if (response.status === 401 && path !== "/api/auth/login") {
      setStoredToken(null);
    }
    let errorMessage = `Request failed (${response.status})`;
    try {
      const errorData = await response.json();
      if (errorData && errorData.detail) {
        errorMessage =
          typeof errorData.detail === "string"
            ? errorData.detail
            : JSON.stringify(errorData.detail);
      }
    } catch {
      // Fallback to status message
    }
    const err = new Error(errorMessage);
    err.status = response.status;
    throw err;
  }

  return response.json();
}

export async function loginRequest(identifier, password) {
  return apiFetch("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ identifier, password }),
  });
}

export async function fetchCurrentUser() {
  return apiFetch("/api/auth/me");
}

export async function fetchHealthStatus() {
  return apiFetch("/api/health");
}

// Platform Admin & School Admin APIs
export async function fetchPlatformOverview() {
  return apiFetch("/api/platform/overview");
}

export async function fetchSchoolAdminOverview() {
  return apiFetch("/api/school-admin/overview");
}

export async function fetchSchools() {
  return apiFetch("/api/schools");
}

export async function createSchool(schoolName) {
  return apiFetch("/api/schools", {
    method: "POST",
    body: JSON.stringify({ school_name: schoolName }),
  });
}

export async function updateSchool(schoolId, schoolName) {
  return apiFetch(`/api/schools/${schoolId}`, {
    method: "PUT",
    body: JSON.stringify({ school_name: schoolName }),
  });
}

export async function updateSchoolSharing(schoolId, sharingEnabled) {
  return apiFetch(`/api/schools/${schoolId}/sharing`, {
    method: "PUT",
    body: JSON.stringify({ sharing_enabled: sharingEnabled }),
  });
}

export async function fetchUsers() {
  return apiFetch("/api/users");
}

export async function createUser(payload) {
  return apiFetch("/api/users", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateUser(userId, payload) {
  return apiFetch(`/api/users/${userId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function fetchActivityLogs() {
  return apiFetch("/api/activity-logs");
}

// Papers APIs
export async function fetchUploadMetadata() {
  return apiFetch("/api/papers/metadata");
}

export async function fetchPapers(filters = {}) {
  const params = new URLSearchParams();
  if (filters.search) params.set("search", filters.search);
  if (filters.class_name) params.set("class_name", filters.class_name);
  if (filters.subject) params.set("subject", filters.subject);
  if (filters.group_id) params.set("group_id", String(filters.group_id));
  if (filters.subject_id) params.set("subject_id", String(filters.subject_id));
  if (filters.academic_year) params.set("academic_year", filters.academic_year);
  if (filters.medium) params.set("medium", filters.medium);
  if (filters.status) params.set("status", filters.status);
  if (filters.mine_only) params.set("mine_only", "true");

  const query = params.toString();
  return apiFetch(`/api/papers${query ? `?${query}` : ""}`);
}

export async function detectPaperMetadata(formData) {
  return apiFetch("/api/papers/detect-metadata", {
    method: "POST",
    body: formData,
    timeoutMs: 60000,
  });
}

export async function fetchPaperDetail(paperId) {
  return apiFetch(`/api/papers/${paperId}`);
}

export async function fetchPaperExtraction(paperId) {
  return apiFetch(`/api/papers/${paperId}/extraction`);
}

export async function triggerPaperExtraction(paperId) {
  return apiFetch(`/api/papers/${paperId}/extract`, {
    method: "POST",
  });
}

export async function deleteQuestionPaper(paperId) {
  return apiFetch(`/api/papers/${paperId}`, {
    method: "DELETE",
  });
}

export async function fetchPaperPageImageBlobUrl(paperId, pageNumber) {
  const token = getStoredToken();
  const response = await fetch(
    `${API_BASE_URL}/api/papers/${paperId}/pages/${pageNumber}/image`,
    {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    }
  );
  if (!response.ok) {
    let message = `Could not load page ${pageNumber} (${response.status})`;
    try {
      const err = await response.json();
      if (err && err.detail) message = err.detail;
    } catch {
      // ignore non-JSON
    }
    throw new Error(message);
  }
  const blob = await response.blob();
  return window.URL.createObjectURL(blob);
}

export function uploadQuestionPaper(formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/api/papers/upload`);

    const token = getStoredToken();
    if (token) {
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    }

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && typeof onProgress === "function") {
        const percent = Math.round((event.loaded / event.total) * 100);
        onProgress(percent);
      }
    };

    xhr.onload = () => {
      let data = null;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        data = null;
      }

      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data);
      } else {
        const detail =
          data && data.detail
            ? data.detail
            : `Upload failed with status ${xhr.status}`;
        reject(new Error(detail));
      }
    };

    xhr.onerror = () => {
      reject(
        new Error(
          "Network error while uploading file. Please verify the backend server is running."
        )
      );
    };

    xhr.send(formData);
  });
}

export async function downloadQuestionPaper(paperId, filename) {
  const token = getStoredToken();
  const response = await fetch(
    `${API_BASE_URL}/api/papers/${paperId}/download`,
    {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    }
  );

  if (!response.ok) {
    let message = `Download failed (${response.status})`;
    try {
      const data = await response.json();
      if (data && data.detail) message = data.detail;
    } catch {
      // ignore non-JSON body
    }
    throw new Error(message);
  }

  const blob = await response.blob();
  const blobUrl = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = filename || `question-paper-${paperId}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}

// Teacher & HOD Question Workflows
export async function fetchTeacherOverview() {
  return apiFetch("/api/teacher/overview");
}

export async function fetchHodOverview() {
  return apiFetch("/api/hod/overview");
}

export async function fetchQuestions(filters = {}) {
  const params = new URLSearchParams();
  if (filters.status) params.set("status", filters.status);
  if (filters.verification_flag) params.set("verification_flag", filters.verification_flag);
  if (filters.paper_id) params.set("paper_id", String(filters.paper_id));
  if (filters.subject) params.set("subject", filters.subject);
  if (filters.class_name) params.set("class_name", filters.class_name);
  if (filters.search) params.set("search", filters.search);

  const query = params.toString();
  return apiFetch(`/api/questions${query ? `?${query}` : ""}`);
}

export async function teacherVerifyQuestion(questionId, payload) {
  return apiFetch(`/api/questions/${questionId}/teacher-verify`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function teacherVerifyClearQuestions(paperId) {
  return apiFetch(`/api/papers/${paperId}/questions/teacher-verify-clear`, {
    method: "POST",
  });
}

export async function editQuestion(questionId, payload) {
  return apiFetch(`/api/questions/${questionId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function submitQuestionToHod(questionId) {
  return apiFetch(`/api/questions/${questionId}/submit`, {
    method: "POST",
  });
}

export async function submitPaperQuestionsToHod(paperId) {
  return apiFetch(`/api/papers/${paperId}/questions/submit`, {
    method: "POST",
  });
}

export async function splitQuestion(questionId, payload) {
  return apiFetch(`/api/questions/${questionId}/split`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function mergeQuestions(payload) {
  return apiFetch("/api/questions/merge", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function reorderPaperQuestions(paperId, orderedQuestionIds) {
  return apiFetch(`/api/papers/${paperId}/questions/reorder`, {
    method: "POST",
    body: JSON.stringify({ ordered_question_ids: orderedQuestionIds }),
  });
}

export async function approveQuestion(questionId, comment = "") {
  return apiFetch(`/api/questions/${questionId}/approve`, {
    method: "POST",
    body: JSON.stringify({ comment }),
  });
}

export async function rejectQuestion(questionId, comment) {
  return apiFetch(`/api/questions/${questionId}/reject`, {
    method: "POST",
    body: JSON.stringify({ comment }),
  });
}

export async function fetchQuestionBankFilters(includeShared = false) {
  const query = includeShared ? "?include_shared=true" : "";
  return apiFetch(`/api/questions/bank/filters${query}`);
}

export async function fetchQuestionBank(filters = {}) {
  const params = new URLSearchParams();
  if (filters.class_name) params.set("class_name", filters.class_name);
  if (filters.subject) params.set("subject", filters.subject);
  if (filters.chapter) params.set("chapter", filters.chapter);
  if (filters.topic) params.set("topic", filters.topic);
  if (filters.marks !== undefined && filters.marks !== "")
    params.set("marks", String(filters.marks));
  if (filters.question_type) params.set("question_type", filters.question_type);
  if (filters.difficulty) params.set("difficulty", filters.difficulty);
  if (filters.academic_year) params.set("academic_year", filters.academic_year);
  if (filters.search) params.set("search", filters.search);
  if (filters.include_shared) params.set("include_shared", "true");

  const query = params.toString();
  return apiFetch(`/api/questions/bank${query ? `?${query}` : ""}`);
}

export async function fetchDuplicates(includeApprovedOnly = false) {
  const query = includeApprovedOnly ? "?include_approved_only=true" : "";
  return apiFetch(`/api/questions/duplicates${query}`);
}

export async function classifyDuplicatePair(payload) {
  return apiFetch("/api/questions/duplicates/classify", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// Day 4: Generated Question Paper & PDF/DOCX Export APIs
export async function fetchGeneratedPapers() {
  return apiFetch("/api/generated-papers");
}

export async function createGeneratedPaper(payload) {
  return apiFetch("/api/generated-papers", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchGeneratedPaperDetail(paperId) {
  return apiFetch(`/api/generated-papers/${paperId}`);
}

export async function updateGeneratedPaper(paperId, payload) {
  return apiFetch(`/api/generated-papers/${paperId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function deleteGeneratedPaper(paperId) {
  return apiFetch(`/api/generated-papers/${paperId}`, {
    method: "DELETE",
  });
}

export async function downloadGeneratedPaperExport(
  paperId,
  format,
  fallbackName
) {
  const token = getStoredToken();
  const response = await fetch(
    `${API_BASE_URL}/api/generated-papers/${paperId}/export/${format}`,
    {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    }
  );

  if (!response.ok) {
    let message = `Export failed (${response.status})`;
    try {
      const data = await response.json();
      if (data && data.detail) message = data.detail;
    } catch {
      // ignore non-JSON
    }
    throw new Error(message);
  }

  const blob = await response.blob();
  const blobUrl = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = fallbackName || `question-paper-${paperId}.${format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}

// =====================================================================
// Profile Management APIs (All 5 roles)
// =====================================================================
export async function updateMyProfile(payload) {
  return apiFetch("/api/auth/me", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function changeMyPassword(payload) {
  return apiFetch("/api/auth/change-password", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function requestEmailChange(payload) {
  return apiFetch("/api/auth/request-email-change", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function verifyEmailChange(token) {
  return apiFetch("/api/auth/verify-email-change", {
    method: "POST",
    body: JSON.stringify({ token }),
  });
}

// =====================================================================
// Module 1: System Administrator, Issues, Feedback, Updates, Monitoring
// =====================================================================
export async function fetchSysAdminOverview() {
  return apiFetch("/api/sysadmin/overview");
}

export async function fetchSysAdminErrors() {
  return apiFetch("/api/sysadmin/errors");
}

export async function fetchSysAdminSettings() {
  return apiFetch("/api/sysadmin/settings");
}

export async function updateSysAdminSettings(payload) {
  return apiFetch("/api/sysadmin/settings", {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function reportIssue(formData) {
  return apiFetch("/api/issues", {
    method: "POST",
    body: formData,
  });
}

export async function fetchIssues() {
  return apiFetch("/api/issues");
}

export async function fetchIssueScreenshotBlobUrl(issueId) {
  const token = getStoredToken();
  const response = await fetch(`${API_BASE_URL}/api/issues/${issueId}/screenshot`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    throw new Error("Could not load issue screenshot.");
  }
  const blob = await response.blob();
  return window.URL.createObjectURL(blob);
}

export async function updateIssue(issueId, payload) {
  return apiFetch(`/api/issues/${issueId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function submitFeedback(payload) {
  return apiFetch("/api/feedback", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchFeedback() {
  return apiFetch("/api/feedback");
}

export async function replyFeedback(feedbackId, payload) {
  return apiFetch(`/api/feedback/${feedbackId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function createAnnouncement(payload) {
  return apiFetch("/api/announcements", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchAnnouncements() {
  return apiFetch("/api/announcements");
}

export async function fetchNotifications() {
  return apiFetch("/api/notifications");
}

export async function markNotificationRead(notificationId) {
  return apiFetch(`/api/notifications/${notificationId}/read`, {
    method: "POST",
  });
}

// =====================================================================
// Module 3: Syllabus Management APIs
// =====================================================================
export async function fetchSyllabusConfig() {
  return apiFetch("/api/syllabuses/config");
}

export async function fetchSyllabuses(filters = {}) {
  const params = new URLSearchParams();
  if (filters.class_name) params.set("class_name", filters.class_name);
  if (filters.subject) params.set("subject", filters.subject);
  if (filters.group_id) params.set("group_id", String(filters.group_id));
  if (filters.subject_id) params.set("subject_id", String(filters.subject_id));
  const query = params.toString();
  return apiFetch(`/api/syllabuses${query ? `?${query}` : ""}`);
}

export async function fetchSyllabusDetail(syllabusId) {
  return apiFetch(`/api/syllabuses/${syllabusId}`, { timeoutMs: 45000 });
}

export function uploadSyllabus(formData, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE_URL}/api/syllabuses/upload`);
    const token = getStoredToken();
    if (token) {
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    }
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && typeof onProgress === "function") {
        onProgress(Math.round((event.loaded / event.total) * 100));
      }
    };
    xhr.onload = () => {
      let data = null;
      try {
        data = JSON.parse(xhr.responseText);
      } catch {
        data = null;
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(data);
      } else {
        reject(
          new Error(
            (data && data.detail) || `Syllabus upload failed (${xhr.status})`
          )
        );
      }
    };
    xhr.onerror = () => {
      reject(new Error("Network error while uploading syllabus file."));
    };
    xhr.send(formData);
  });
}

export async function updateSyllabus(syllabusId, payload) {
  return apiFetch(`/api/syllabuses/${syllabusId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function replaceSyllabusFile(syllabusId, formData) {
  return apiFetch(`/api/syllabuses/${syllabusId}/replace`, {
    method: "POST",
    body: formData,
  });
}

export async function deleteSyllabus(syllabusId) {
  return apiFetch(`/api/syllabuses/${syllabusId}`, {
    method: "DELETE",
  });
}

export async function downloadSyllabus(syllabusId, filename) {
  const token = getStoredToken();
  const response = await fetch(`${API_BASE_URL}/api/syllabuses/${syllabusId}/download`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    throw new Error(`Failed to download syllabus (${response.status})`);
  }
  const blob = await response.blob();
  const blobUrl = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = filename || `syllabus-${syllabusId}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}

// =====================================================================
// Module 6: Blueprints APIs
// =====================================================================
export async function fetchBlueprints(filters = {}) {
  const params = new URLSearchParams();
  if (filters.class_name) params.set("class_name", filters.class_name);
  if (filters.subject) params.set("subject", filters.subject);
  if (filters.group_id) params.set("group_id", String(filters.group_id));
  if (filters.subject_id) params.set("subject_id", String(filters.subject_id));
  const query = params.toString();
  return apiFetch(`/api/blueprints${query ? `?${query}` : ""}`);
}

export async function createBlueprint(payload) {
  return apiFetch("/api/blueprints", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateBlueprint(blueprintId, payload) {
  return apiFetch(`/api/blueprints/${blueprintId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function deleteBlueprint(blueprintId) {
  return apiFetch(`/api/blueprints/${blueprintId}`, {
    method: "DELETE",
  });
}

export async function validateBlueprintPayload(payload) {
  return apiFetch("/api/blueprints/validate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

// =====================================================================
// Modules 4, 5 & 7: AI Syllabus Generation & Custom Question APIs
// =====================================================================
export async function fetchAIStatus() {
  return apiFetch("/api/generated-papers/ai-status");
}

export async function generateAIPaper(payload) {
  return apiFetch("/api/generated-papers/generate-ai", {
    method: "POST",
    body: JSON.stringify(payload),
    timeoutMs: 120000,
  });
}

export async function addCustomQuestion(paperId, payload) {
  return apiFetch(`/api/generated-papers/${paperId}/custom-questions`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateCustomQuestion(paperId, questionId, payload) {
  return apiFetch(`/api/generated-papers/${paperId}/custom-questions/${questionId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function deleteCustomQuestion(paperId, questionId) {
  return apiFetch(`/api/generated-papers/${paperId}/custom-questions/${questionId}`, {
    method: "DELETE",
  });
}

export async function reorderCustomQuestions(paperId, orderedQuestionIds) {
  return apiFetch(`/api/generated-papers/${paperId}/custom-questions/reorder`, {
    method: "POST",
    body: JSON.stringify({ ordered_question_ids: orderedQuestionIds }),
  });
}

export async function regenerateCustomQuestion(paperId, questionId) {
  return apiFetch(
    `/api/generated-papers/${paperId}/custom-questions/${questionId}/regenerate`,
    { method: "POST" }
  );
}

export async function regenerateAllAIQuestions(paperId) {
  return apiFetch(`/api/generated-papers/${paperId}/regenerate-all`, {
    method: "POST",
  });
}

export async function finalizeGeneratedPaper(paperId) {
  return apiFetch(`/api/generated-papers/${paperId}/finalize`, {
    method: "POST",
  });
}

export async function generateFromPreviousPapers(payload) {
  return apiFetch("/api/generated-papers/generate-from-previous-papers", {
    method: "POST",
    body: JSON.stringify(payload),
    timeoutMs: 120000,
  });
}

export async function submitPaperToHod(paperId) {
  return apiFetch(`/api/generated-papers/${paperId}/submit-to-hod`, {
    method: "POST",
  });
}

export async function submitHodPaperDecision(paperId, payload) {
  return apiFetch(`/api/generated-papers/${paperId}/hod-decision`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchPaperApprovalHistory(paperId) {
  return apiFetch(`/api/generated-papers/${paperId}/approval-history`);
}

export async function downloadGeneratedPaperImages(
  paperId,
  format = "png",
  fallbackName
) {
  const token = getStoredToken();
  const response = await fetch(
    `${API_BASE_URL}/api/generated-papers/${paperId}/export/images?format=${encodeURIComponent(
      format
    )}`,
    {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    }
  );
  if (!response.ok) {
    let message = `Image export failed (${response.status})`;
    try {
      const data = await response.json();
      if (data && data.detail) message = data.detail;
    } catch {
      // ignore non-JSON
    }
    throw new Error(message);
  }
  const contentType = response.headers.get("content-type") || "";
  const isZip = contentType.includes("zip");
  const blob = await response.blob();
  const blobUrl = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download =
    fallbackName ||
    `question-paper-${paperId}.${isZip ? `${format}_pages.zip` : format}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(blobUrl);
}

export async function fetchGeneratedPaperHistory(paperId) {
  return apiFetch(`/api/generated-papers/${paperId}/history`);
}

// =====================================================================
// School-Wise Flexible Class 12 Groups & Subjects APIs
// =====================================================================
export async function fetchClass10Subjects() {
  return apiFetch("/api/school-groups/class-10-subjects");
}

export async function fetchSchoolGroups(options = {}) {
  const params = new URLSearchParams();
  if (options.class_name) params.set("class_name", options.class_name);
  if (options.active_only) params.set("active_only", "true");
  if (options.school_id) params.set("school_id", String(options.school_id));
  const query = params.toString();
  return apiFetch(`/api/school-groups${query ? `?${query}` : ""}`);
}

export async function createSchoolGroup(payload) {
  return apiFetch("/api/school-groups", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateSchoolGroup(groupId, payload) {
  return apiFetch(`/api/school-groups/${groupId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function deleteSchoolGroup(groupId) {
  return apiFetch(`/api/school-groups/${groupId}`, {
    method: "DELETE",
  });
}

export async function addGroupSubject(groupId, payload) {
  return apiFetch(`/api/school-groups/${groupId}/subjects`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateGroupSubject(groupId, subjectId, payload) {
  return apiFetch(`/api/school-groups/${groupId}/subjects/${subjectId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function deleteGroupSubject(groupId, subjectId) {
  return apiFetch(`/api/school-groups/${groupId}/subjects/${subjectId}`, {
    method: "DELETE",
  });
}

// =====================================================================
// Approved Question Bank Removal (Soft-Archive + Audit Trail)
// =====================================================================
export async function removeQuestionFromBank(questionId, reason = "") {
  return apiFetch(`/api/questions/${questionId}/remove-from-bank`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export async function fetchBankRemovalHistory() {
  return apiFetch("/api/questions/bank/removal-history");
}

// =====================================================================
// Model Examination Paper Management APIs
// =====================================================================
export async function detectModelPaperMetadata(formData) {
  return apiFetch("/api/model-papers/detect-metadata", {
    method: "POST",
    body: formData,
    timeoutMs: 60000,
  });
}

export async function fetchModelPapers(filters = {}) {
  const params = new URLSearchParams();
  if (filters.search) params.set("search", filters.search);
  if (filters.class_name) params.set("class_name", filters.class_name);
  if (filters.group_id) params.set("group_id", String(filters.group_id));
  if (filters.subject) params.set("subject", filters.subject);
  if (filters.academic_year) params.set("academic_year", filters.academic_year);
  if (filters.examination_type) params.set("examination_type", filters.examination_type);
  if (filters.status) params.set("status", filters.status);
  const query = params.toString();
  return apiFetch(`/api/model-papers${query ? `?${query}` : ""}`);
}

export async function uploadModelPaper(formData) {
  return apiFetch("/api/model-papers", {
    method: "POST",
    body: formData,
    timeoutMs: 60000,
  });
}

export async function updateModelPaper(paperId, payload) {
  return apiFetch(`/api/model-papers/${paperId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export async function replaceModelPaperFile(paperId, formData) {
  return apiFetch(`/api/model-papers/${paperId}/replace-file`, {
    method: "POST",
    body: formData,
    timeoutMs: 60000,
  });
}

export async function toggleArchiveModelPaper(paperId) {
  return apiFetch(`/api/model-papers/${paperId}/archive`, {
    method: "POST",
  });
}

export async function deleteModelPaper(paperId) {
  return apiFetch(`/api/model-papers/${paperId}`, {
    method: "DELETE",
  });
}

export async function fetchModelPaperPreviewBlobUrl(paperId, page = 1) {
  const token = getStoredToken();
  const response = await fetch(
    `${API_BASE_URL}/api/model-papers/${paperId}/preview?page=${page}`,
    { headers: token ? { Authorization: `Bearer ${token}` } : {} }
  );
  if (!response.ok) {
    throw new Error(`Could not load preview (${response.status})`);
  }
  const blob = await response.blob();
  return window.URL.createObjectURL(blob);
}

export async function downloadModelPaper(paperId, filename) {
  const token = getStoredToken();
  const response = await fetch(
    `${API_BASE_URL}/api/model-papers/${paperId}/download`,
    { headers: token ? { Authorization: `Bearer ${token}` } : {} }
  );
  if (!response.ok) {
    let msg = `Download failed (${response.status})`;
    try {
      const data = await response.json();
      if (data?.detail) msg = data.detail;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  const blob = await response.blob();
  const url = window.URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename || `model-paper-${paperId}`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}
