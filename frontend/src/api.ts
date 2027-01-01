const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";
let accessToken: string | null = null;

export function setApiAccessToken(token: string | null) {
  accessToken = token;
}

export type Profile = {
  id: number; full_name: string; email: string; phone: string; location: string; availability: string;
  total_experience_years: number | null; work_experience: Array<Record<string, unknown>>;
  education: Array<Record<string, unknown>>; skills: string[]; projects: Array<Record<string, unknown>>;
  github_url: string; linkedin_url: string; preferences: Record<string, unknown>;
};
export type Job = {
  id: number; source_kind: string; source_board: string; source_url: string; title: string;
  company_name: string; location: string; remote: boolean; employment_type: string | null;
  experience_text: string | null; required_skills: string[]; salary_min_monthly_inr: number | null;
  stipend_monthly_inr: number | null; compensation_disclosed: boolean; published_at: string | null;
  active: boolean; last_verified_at: string | null;
};
export type Match = {
  job_id: number; score: number; status: "eligible" | "unclear" | "rejected";
  breakdown: Record<string, number>; reasons: string[]; missing_skills: string[];
};
export type MatchRow = { job: Job; match: Match };
export type Application = {
  id: number; job_id: number; status: string; notes: string; follow_up_at: string | null; job: Job;
};
export type Research = {
  id: number; company_name: string; product_summary: string; technology_stack: string[];
  recent_initiatives: Array<Record<string, unknown>>; role_relevance: string;
  source_urls: string[]; created_at: string;
};
export type Contact = {
  id: number; company_name: string; name: string | null; designation: string | null;
  linkedin_url: string | null; public_email: string | null; evidence_url: string;
  verified: boolean; created_at: string;
};

export type SourceBoard = {
  id: number; kind: string; board_key: string; company_name: string;
  enabled: boolean; last_fetched_at: string | null;
};
export type SourceRefreshResult = {
  refreshed: number; failed: number;
  results: Array<Record<string, unknown>>;
};

export type DiscoveryResult = {
  roles_searched: string[];
  country: string | null;
  sources: Array<{ source: string; fetched: number; status: string; detail: string | null; attribution: string }>;
  fetched: number;
  inserted: number;
  duplicates: number;
  evaluated: number;
  eligible: number;
  unclear: number;
  rejected: number;
  created_shortlists: number;
};

export type GmailStatus = { configured: boolean; connected_accounts: string[] };
export type EmailDraft = {
  id: number; job_id: number; contact_id: number | null; recipient: string | null;
  subject: string; body: string; status: string; resume_attachment_required: boolean; recommended_resume: string | null; resume_filename: string | null;
  approved_at: string | null; sent_at: string | null; created_at: string;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(API_BASE + path, {
    ...init, headers: {
      "Content-Type": "application/json",
      ...(accessToken ? { Authorization: "Bearer " + accessToken } : {}),
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? "Request failed (" + response.status + ")");
  }
  return response.json() as Promise<T>;
}
export const api = {
  accountUsage: () => request<AccountUsage>("/account/usage"),
  accountMe: () => request<Account>("/account/me"),
  acceptConsent: () => request<Account>("/account/consent", { method: "POST", body: JSON.stringify({ accept_terms: true, accept_privacy: true }) }),
  profile: () => request<Profile>("/profile"),
  updateProfile: (payload: Partial<Profile>) => request<Profile>("/profile", { method: "PUT", body: JSON.stringify(payload) }),
  jobs: (q = "") => request<Job[]>("/jobs?limit=200" + (q ? "&q=" + encodeURIComponent(q) : "")),
  matches: (status?: string) => request<MatchRow[]>("/matches?limit=200" + (status ? "&status=" + status : "")),
  evaluateAll: () => request<{ evaluated: number }>("/jobs/evaluate-all", { method: "POST" }),
  discoverJobs: () => request<DiscoveryResult>("/discovery/search", { method: "POST" }),
  ingest: (kind: string, board: string, companyName = "") =>
    request<{ fetched: number; inserted: number; duplicates: number; skipped: number }>(
      "/sources/" + kind + "/" + encodeURIComponent(board) + "/ingest" +
      (companyName ? "?company_name=" + encodeURIComponent(companyName) : ""), { method: "POST" }),
  sources: () => request<SourceBoard[]>("/sources"),
  registerSource: (payload: { kind: string; board_key: string; company_name: string; enabled: boolean }) =>
    request<SourceBoard>("/sources", { method: "POST", body: JSON.stringify(payload) }),
  updateSource: (id: number, enabled: boolean) =>
    request<SourceBoard>("/sources/" + id, { method: "PATCH", body: JSON.stringify({ enabled }) }),
  deleteSource: (id: number) =>
    request<{ deleted: boolean }>("/sources/" + id, { method: "DELETE" }),
  refreshSources: () => request<SourceRefreshResult>("/sources/refresh", { method: "POST" }),
  applications: () => request<Application[]>("/applications"),
  createApplication: (job_id: number, status = "Discovered") => request<Application>("/applications", { method: "POST", body: JSON.stringify({ job_id, status }) }),
  updateApplication: (id: number, status: string) => request<Application>("/applications/" + id, { method: "PATCH", body: JSON.stringify({ status }) }),
  research: () => request<Research[]>("/companies/research"),
  createResearch: (payload: Omit<Research, "id" | "created_at">) =>
    request<Research>("/companies/research", { method: "POST", body: JSON.stringify(payload) }),
  contacts: () => request<Contact[]>("/contacts"),
  createContact: (payload: Omit<Contact, "id" | "verified" | "created_at">) =>
    request<Contact>("/contacts", { method: "POST", body: JSON.stringify(payload) }),
  verifyContact: (id: number, verified: boolean) =>
    request<Contact>("/contacts/" + id + "/verification", { method: "PATCH", body: JSON.stringify({ verified }) }),
  drafts: () => request<EmailDraft[]>("/email-drafts"),
  generateDraft: (jobId: number, contactId: number | null) =>
    request<EmailDraft>("/jobs/" + jobId + "/email-drafts", { method: "POST", body: JSON.stringify({ contact_id: contactId }) }),
  updateDraft: (id: number, subject: string, body: string) =>
    request<EmailDraft>("/email-drafts/" + id, { method: "PUT", body: JSON.stringify({ subject, body }) }),
  approveDraft: (id: number) =>
    request<EmailDraft>("/email-drafts/" + id + "/approve", { method: "POST" }),
  gmailStatus: () => request<GmailStatus>("/integrations/gmail/status"),
  gmailConnect: () => request<{ authorization_url: string }>("/integrations/gmail/connect"),
  disconnectGmail: () => request<{ disconnected: boolean; google_access_revoked: boolean; manual_revocation_url: string | null }>(
    "/integrations/gmail", { method: "DELETE" }),
  syncGmailReplies: () => request<{ new_replies: number }>("/integrations/gmail/replies/sync", { method: "POST" }),
  uploadResume: async (id: number, file: File) => {
    const data = new FormData();
    data.append("file", file);
    const response = await fetch(API_BASE + "/email-drafts/" + id + "/resume", {
      method: "POST",
      headers: accessToken ? { Authorization: "Bearer " + accessToken } : {},
      body: data,
    });
    if (!response.ok) {
      const body = await response.json().catch(() => null);
      throw new Error(body?.detail ?? "Resume upload failed (" + response.status + ")");
    }
    return response.json() as Promise<EmailDraft>;
  },
  sendDraft: (id: number) =>
    request<{ draft_id: number; message_id: string; thread_id: string }>("/email-drafts/" + id + "/send", { method: "POST" }),
};


export type AccountUsage = {
  active_applications: number; active_application_limit: number; active_applications_remaining: number;
  saved_job_boards: number; saved_job_board_limit: number; saved_job_boards_remaining: number;
  resume_storage_used_bytes: number; resume_storage_limit_bytes: number; resume_storage_remaining_bytes: number;
  email_sends_today: number; email_sends_limit: number; email_sends_remaining: number;
  email_sending_enabled: boolean; ai_drafts_today: number; ai_drafts_limit: number;
  ai_generation_enabled: boolean; template_drafts_available: boolean;
};

export type Account = {
  uid: string; email: string; email_verified: boolean; plan: string; status: string;
  terms_version: string | null; privacy_version: string | null;
  terms_accepted: boolean; privacy_accepted: boolean;
  required_terms_version: string; required_privacy_version: string;
};


export async function downloadAccountExport(): Promise<Blob> {
  const response = await fetch(API_BASE + "/account/export", {
    headers: accessToken ? { Authorization: "Bearer " + accessToken } : {},
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? "Account export failed (" + response.status + ")");
  }
  return response.blob();
}

export async function deleteAccountRequest(): Promise<void> {
  const response = await fetch(API_BASE + "/account/me", {
    method: "DELETE",
    headers: accessToken ? { Authorization: "Bearer " + accessToken } : {},
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? "Account deletion failed (" + response.status + ")");
  }
}
