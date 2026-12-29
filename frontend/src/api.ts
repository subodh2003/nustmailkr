const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";

export type Profile = {
  id: number; full_name: string; email: string; location: string; availability: string;
  education: Array<Record<string, unknown>>; skills: string[]; projects: Array<Record<string, unknown>>;
  github_url: string; linkedin_url: string; preferences: Record<string, unknown>;
};
export type Job = {
  id: number; source_kind: string; source_url: string; title: string; company_name: string;
  location: string; remote: boolean; employment_type: string | null; experience_text: string | null;
  required_skills: string[]; salary_min_monthly_inr: number | null; stipend_monthly_inr: number | null;
  compensation_disclosed: boolean; published_at: string | null; active: boolean;
};
export type Match = {
  job_id: number; score: number; status: "eligible" | "unclear" | "rejected";
  breakdown: Record<string, number>; reasons: string[]; missing_skills: string[];
};
export type MatchRow = { job: Job; match: Match };
export type Application = {
  id: number; job_id: number; status: string; notes: string; follow_up_at: string | null; job: Job;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(API_BASE + path, {
    ...init, headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? "Request failed (" + response.status + ")");
  }
  return response.json() as Promise<T>;
}
export const api = {
  profile: () => request<Profile>("/profile"),
  updateProfile: (payload: Partial<Profile>) => request<Profile>("/profile", { method: "PUT", body: JSON.stringify(payload) }),
  jobs: (q = "") => request<Job[]>("/jobs?limit=200" + (q ? "&q=" + encodeURIComponent(q) : "")),
  matches: (status?: string) => request<MatchRow[]>("/matches?limit=200" + (status ? "&status=" + status : "")),
  evaluateAll: () => request<{ evaluated: number }>("/jobs/evaluate-all", { method: "POST" }),
  ingest: (kind: string, board: string) => request<{ fetched: number; inserted: number; duplicates: number; skipped: number }>(
    "/sources/" + kind + "/" + encodeURIComponent(board) + "/ingest", { method: "POST" }),
  applications: () => request<Application[]>("/applications"),
  createApplication: (job_id: number) => request<Application>("/applications", { method: "POST", body: JSON.stringify({ job_id, status: "Discovered" }) }),
  updateApplication: (id: number, status: string) => request<Application>("/applications/" + id, { method: "PATCH", body: JSON.stringify({ status }) }),
};
