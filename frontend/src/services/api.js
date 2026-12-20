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

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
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
  if (filters.status) params.set("status", filters.status);
  if (filters.mine_only) params.set("mine_only", "true");

  const query = params.toString();
  return apiFetch(`/api/papers${query ? `?${query}` : ""}`);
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
  if (filters.paper_id) params.set("paper_id", String(filters.paper_id));
  if (filters.subject) params.set("subject", filters.subject);
  if (filters.class_name) params.set("class_name", filters.class_name);
  if (filters.search) params.set("search", filters.search);

  const query = params.toString();
  return apiFetch(`/api/questions${query ? `?${query}` : ""}`);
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
