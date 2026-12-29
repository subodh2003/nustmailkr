import { FormEvent, useEffect, useMemo, useState } from "react";
import { api, Application, Job, MatchRow, Profile } from "./api";

type Page = "Overview" | "Discover Jobs" | "Shortlisted" | "Applications" | "Settings";
const pages: Page[] = ["Overview", "Discover Jobs", "Shortlisted", "Applications", "Settings"];
const statuses = ["Discovered", "Under Review", "Shortlisted", "Contact Found", "Email Drafted", "Email Sent", "Applied", "Follow-up Due", "Interview", "Rejected", "No Response", "Closed"];

function money(value: number | null) {
  return value == null ? "Not disclosed" : "₹" + value.toLocaleString("en-IN") + "/mo";
}
function Status({ value }: { value: string }) {
  return <span className={"status status-" + value.toLowerCase()}>{value}</span>;
}

export default function App() {
  const [page, setPage] = useState<Page>("Overview");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [matches, setMatches] = useState<MatchRow[]>([]);
  const [applications, setApplications] = useState<Application[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [board, setBoard] = useState("");
  const [source, setSource] = useState("greenhouse");

  async function refresh() {
    setLoading(true); setError("");
    try {
      const [p, j, m, a] = await Promise.all([api.profile(), api.jobs(), api.matches(), api.applications()]);
      setProfile(p); setJobs(j); setMatches(m); setApplications(a);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load the workspace.");
    } finally { setLoading(false); }
  }
  useEffect(() => { void refresh(); }, []);

  const eligible = useMemo(() => matches.filter((row) => row.match.status === "eligible"), [matches]);
  const unclear = useMemo(() => matches.filter((row) => row.match.status === "unclear"), [matches]);
  const activeApplications = applications.filter((a) => !["Rejected", "Closed"].includes(a.status));

  async function evaluate() {
    setBusy(true); setNotice(""); setError("");
    try {
      const result = await api.evaluateAll();
      await refresh();
      setNotice("Evaluated " + result.evaluated + " active listings.");
    } catch (e) { setError(e instanceof Error ? e.message : "Evaluation failed."); }
    finally { setBusy(false); }
  }
  async function ingest(event: FormEvent) {
    event.preventDefault();
    if (!board.trim()) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await api.ingest(source, board.trim());
      await refresh();
      setNotice("Fetched " + result.fetched + "; added " + result.inserted + "; duplicates " + result.duplicates + "; skipped " + result.skipped + ".");
      setBoard("");
    } catch (e) { setError(e instanceof Error ? e.message : "Import failed."); }
    finally { setBusy(false); }
  }
  async function apply(jobId: number) {
    setError(""); setNotice("");
    try {
      await api.createApplication(jobId); await refresh(); setNotice("Added to your application tracker.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not create application."); }
  }
  async function updateStatus(id: number, status: string) {
    try { await api.updateApplication(id, status); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not update status."); }
  }

  const visibleJobs = jobs.filter((job) => {
    const q = search.toLowerCase();
    return !q || (job.title + " " + job.company_name + " " + job.location).toLowerCase().includes(q);
  });

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark">J</div><div><b>Jobspace</b><small>PERSONAL WORKSPACE</small></div></div>
      <div className="nav-label">WORKSPACE</div>
      <nav>{pages.map((item) => <button key={item} className={"nav-item " + (page === item ? "active" : "")} onClick={() => setPage(item)}>
        <span className="nav-dot">{item === "Overview" ? "◫" : item === "Discover Jobs" ? "⌕" : item === "Shortlisted" ? "☆" : item === "Applications" ? "▤" : "⚙"}</span>{item}
        {item === "Applications" && applications.length > 0 && <span className="nav-count">{applications.length}</span>}
      </button>)}</nav>
      <div className="sidebar-bottom">
        <div className="candidate-mini"><div className="avatar">{profile?.full_name?.split(" ").map((x) => x[0]).join("").slice(0, 2) || "SW"}</div><div><b>{profile?.full_name ?? "Candidate"}</b><small>{profile?.location ?? "Loading profile"}</small></div></div>
        <span className="api-state"><i /> API workspace</span>
      </div>
    </aside>

    <main className="main-content">
      <header className="topbar"><div className="crumb">Workspace <span>/</span> {page}</div><div className="top-actions"><span className="today-label">Candidate workspace</span><button className="icon-btn" onClick={() => void refresh()} title="Refresh">↻</button></div></header>
      <div className="page-wrap">
        <div className="page-heading"><div><div className="eyebrow">JOB SEARCH AUTOMATION</div><h1>{page}</h1><p>{page === "Overview" ? "A clear view of opportunities, fit and your application pipeline." : page === "Discover Jobs" ? "Import live listings and inspect source-backed job details." : page === "Shortlisted" ? "Review eligible roles and listings that need human verification." : page === "Applications" ? "Keep every application and follow-up in one place." : "Keep your candidate profile and matching rules up to date."}</p></div>
          <div className="heading-actions">{page !== "Settings" && <button className="btn btn-primary" onClick={() => void evaluate()} disabled={busy}>{busy ? "Working…" : "↻  Re-evaluate jobs"}</button>}</div>
        </div>
        {error && <div className="alert alert-error">{error}</div>}
        {notice && <div className="alert alert-success">{notice}</div>}
        {loading ? <div className="panel loading">Loading workspace…</div> : <>
          {page === "Overview" && <Overview jobs={jobs} eligible={eligible} unclear={unclear} applications={applications} go={setPage} />}
          {page === "Discover Jobs" && <section className="stack">
            <form className="panel ingest-panel" onSubmit={ingest}>
              <div><h2>Import a company job board</h2><p>Fetch current public listings from Greenhouse, Lever or Ashby.</p></div>
              <div className="ingest-fields"><select value={source} onChange={(e) => setSource(e.target.value)}><option value="greenhouse">Greenhouse</option><option value="lever">Lever</option><option value="ashby">Ashby</option></select><input value={board} onChange={(e) => setBoard(e.target.value)} placeholder="Company board slug" required /><button className="btn btn-primary" disabled={busy}>{busy ? "Importing…" : "Import jobs"}</button></div>
            </form>
            <div className="panel table-panel"><div className="panel-head"><div><h2>Discovered listings</h2><p>{jobs.length} stored jobs · duplicate URLs are rejected</p></div><input className="search-input" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search title or company…" /></div><JobTable jobs={visibleJobs} matches={matches} applications={applications} onApply={apply} /></div>
          </section>}
          {page === "Shortlisted" && <section className="stack">
            <div className="split-head"><div><h2>Eligible opportunities</h2><p>Eligibility gates passed; review the original listing before applying.</p></div><span className="count-pill">{eligible.length} eligible</span></div>
            <MatchList rows={eligible} applications={applications} onApply={apply} />
            <div className="split-head"><div><h2>Needs verification</h2><p>Education, experience or remote-from-India eligibility is not explicit in the source.</p></div><span className="count-pill muted">{unclear.length} unclear</span></div>
            <MatchList rows={unclear} applications={applications} onApply={apply} />
          </section>}
          {page === "Applications" && <div className="panel table-panel"><div className="panel-head"><div><h2>Application tracker</h2><p>{activeApplications.length} active applications</p></div></div><ApplicationTable applications={applications} onStatus={updateStatus} /></div>}
          {page === "Settings" && profile && <ProfileSettings profile={profile} onSave={async (values) => {
            setBusy(true);
            try { const p = await api.updateProfile(values); setProfile(p); setNotice("Candidate profile saved."); }
            catch (e) { setError(e instanceof Error ? e.message : "Profile update failed."); }
            finally { setBusy(false); }
          }} busy={busy} />}
        </>}
        <footer>Jobspace · Public-source listings only · Email sending always requires approval</footer>
      </div>
    </main>
  </div>;
}

function Overview({ jobs, eligible, unclear, applications, go }: { jobs: Job[]; eligible: MatchRow[]; unclear: MatchRow[]; applications: Application[]; go: (p: Page) => void }) {
  const interviewCount = applications.filter((a) => a.status === "Interview").length;
  const followups = applications.filter((a) => a.status === "Follow-up Due").length;
  const stats = [
    { label: "Jobs discovered", value: jobs.length, meta: "Stored source listings", tone: "blue" },
    { label: "Eligible matches", value: eligible.length, meta: "All known gates passed", tone: "green" },
    { label: "Need verification", value: unclear.length, meta: "Manual review required", tone: "amber" },
    { label: "Applications", value: applications.length, meta: "Tracked opportunities", tone: "violet" },
  ];
  return <div className="stack">
    <div className="welcome-strip"><div><div className="eyebrow light">YOUR JOB SEARCH, IN ONE PLACE</div><h2>Focus on roles where your engineering work matters.</h2><p>Discover, evaluate and track opportunities without losing the source context.</p></div><button className="btn btn-light" onClick={() => go("Discover Jobs")}>Discover jobs →</button></div>
    <div className="stat-grid">{stats.map((s) => <div className="stat-card" key={s.label}><div className={"stat-icon " + s.tone}>◈</div><div className="stat-label">{s.label}</div><div className="stat-value">{s.value}</div><div className="stat-meta">{s.meta}</div></div>)}</div>
    <div className="two-col">
      <div className="panel"><div className="panel-head"><div><h2>Top compatible roles</h2><p>Based on profile skills and eligibility rules</p></div><button className="text-btn" onClick={() => go("Shortlisted")}>View all →</button></div>
        {eligible.length ? <div className="compact-list">{eligible.slice(0, 5).map(({ job, match }) => <div className="compact-row" key={job.id}><div className="company-avatar">{job.company_name.slice(0, 1).toUpperCase()}</div><div className="compact-main"><b>{job.title}</b><span>{job.company_name} · {job.location}</span></div><strong className="score">{match.score}%</strong></div>)}</div> : <Empty title="No eligible matches yet" detail="Import job boards and run the evaluation engine." action={() => go("Discover Jobs")} />}
      </div>
      <div className="panel"><div className="panel-head"><div><h2>Pipeline snapshot</h2><p>Application activity</p></div></div><div className="pipeline-stat"><div><span>Interviews</span><b>{interviewCount}</b></div><div><span>Follow-ups due</span><b>{followups}</b></div><div><span>Awaiting next step</span><b>{applications.filter((a) => ["Discovered", "Under Review", "Shortlisted", "Email Drafted", "Email Sent", "Applied"].includes(a.status)).length}</b></div></div><button className="btn btn-secondary full-btn" onClick={() => go("Applications")}>Open application tracker</button></div>
    </div>
    <div className="disclaimer">Match scores are rule-based screening signals, not guarantees. Listings with missing education, experience or remote eligibility stay marked as unclear.</div>
  </div>;
}

function JobTable({ jobs, matches, applications, onApply }: { jobs: Job[]; matches: MatchRow[]; applications: Application[]; onApply: (id: number) => void }) {
  const matchMap = new Map(matches.map((m) => [m.job.id, m.match]));
  const applied = new Set(applications.map((a) => a.job_id));
  return jobs.length ? <div className="table-scroll"><table><thead><tr><th>ROLE / COMPANY</th><th>LOCATION</th><th>COMPENSATION</th><th>FIT</th><th>SOURCE</th><th /></tr></thead><tbody>{jobs.map((job) => {
    const match = matchMap.get(job.id);
    return <tr key={job.id}><td><b>{job.title}</b><span className="cell-sub">{job.company_name}</span></td><td>{job.remote ? "Remote" : job.location}</td><td>{money(job.stipend_monthly_inr ?? job.salary_min_monthly_inr)}</td><td>{match ? <><b>{match.score}%</b><span className="cell-sub"><Status value={match.status} /></span></> : <span className="cell-sub">Not evaluated</span>}</td><td><a href={job.source_url} target="_blank" rel="noreferrer">Open listing ↗</a></td><td>{applied.has(job.id) ? <span className="cell-sub">Tracked</span> : <button className="small-btn" onClick={() => onApply(job.id)}>Track</button>}</td></tr>;
  })}</tbody></table></div> : <Empty title="No jobs found" detail="Import a Greenhouse, Lever or Ashby board to discover listings." />;
}

function MatchList({ rows, applications, onApply }: { rows: MatchRow[]; applications: Application[]; onApply: (id: number) => void }) {
  const applied = new Set(applications.map((a) => a.job_id));
  return rows.length ? <div className="match-grid">{rows.map(({ job, match }) => <article className="match-card" key={job.id}>
    <div className="match-top"><div className="company-avatar large">{job.company_name.slice(0, 1).toUpperCase()}</div><div className="match-score">{match.score}<small>/100</small></div></div>
    <h3>{job.title}</h3><p className="company-line">{job.company_name} · {job.location}</p>
    <div className="tag-row">{job.required_skills.slice(0, 4).map((s) => <span className="tag" key={s}>{s}</span>)}</div>
    <div className="reason-list">{match.reasons.slice(0, 2).map((r) => <span key={r}>• {r}</span>)}</div>
    <div className="match-actions"><a href={job.source_url} target="_blank" rel="noreferrer">View source ↗</a>{applied.has(job.id) ? <Status value="Tracked" /> : <button className="small-btn" onClick={() => onApply(job.id)}>Add to tracker</button>}</div>
  </article>)}</div> : <div className="panel"><Empty title="Nothing to review here" detail="Import jobs and evaluate them to populate this section." /></div>;
}

function ApplicationTable({ applications, onStatus }: { applications: Application[]; onStatus: (id: number, status: string) => void }) {
  return applications.length ? <div className="table-scroll"><table><thead><tr><th>ROLE / COMPANY</th><th>LOCATION</th><th>STATUS</th><th>FOLLOW-UP</th><th>SOURCE</th></tr></thead><tbody>{applications.map((a) => <tr key={a.id}>
    <td><b>{a.job.title}</b><span className="cell-sub">{a.job.company_name}</span></td><td>{a.job.location}</td>
    <td><select className="status-select" value={a.status} onChange={(e) => onStatus(a.id, e.target.value)}>{statuses.map((s) => <option key={s}>{s}</option>)}</select></td>
    <td>{a.follow_up_at ? new Date(a.follow_up_at).toLocaleDateString() : "—"}</td><td><a href={a.job.source_url} target="_blank" rel="noreferrer">Open ↗</a></td>
  </tr>)}</tbody></table></div> : <Empty title="No applications tracked yet" detail="Use Track on any discovered job to begin recording your pipeline." />;
}

function ProfileSettings({ profile, onSave, busy }: { profile: Profile; onSave: (v: Partial<Profile>) => Promise<void>; busy: boolean }) {
  const [name, setName] = useState(profile.full_name);
  const [email, setEmail] = useState(profile.email);
  const [location, setLocation] = useState(profile.location);
  const [availability, setAvailability] = useState(profile.availability);
  const [skills, setSkills] = useState(profile.skills.join(", "));
  const [github, setGithub] = useState(profile.github_url);
  const [linkedin, setLinkedin] = useState(profile.linkedin_url);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    void onSave({ full_name: name, email, location, availability, skills: skills.split(",").map((s) => s.trim()).filter(Boolean), github_url: github, linkedin_url: linkedin });
  };
  return <form className="settings-grid" onSubmit={submit}>
    <div className="panel settings-main"><div className="panel-head"><div><h2>Candidate profile</h2><p>These details drive eligibility checks and personalised outreach.</p></div></div>
      <div className="form-grid">
        <label>Full name<input value={name} onChange={(e) => setName(e.target.value)} required /></label>
        <label>Email<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        <label>Current location<input value={location} onChange={(e) => setLocation(e.target.value)} required /></label>
        <label>Availability<input value={availability} onChange={(e) => setAvailability(e.target.value)} /></label>
        <label className="span-two">Technical skills<textarea rows={4} value={skills} onChange={(e) => setSkills(e.target.value)} /><small>Separate skills with commas.</small></label>
        <label>GitHub profile<input type="url" value={github} onChange={(e) => setGithub(e.target.value)} /></label>
        <label>LinkedIn profile<input type="url" value={linkedin} onChange={(e) => setLinkedin(e.target.value)} /></label>
      </div>
      <div className="form-footer"><span>Profile changes are saved to the backend database.</span><button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save profile"}</button></div>
    </div>
    <div className="panel preference-panel"><h2>Matching preferences</h2><p>Initial preferences seeded from your specification.</p>
      <div className="preference-item"><span>Role focus</span><b>SDE · Backend · Systems · Networking</b></div>
      <div className="preference-item"><span>Locations</span><b>Pune, Mumbai, Bengaluru, Vijayawada, Hyderabad, Remote India</b></div>
      <div className="preference-item"><span>Minimum compensation</span><b>Pune ₹15,000/month · Other cities ₹30,000/month</b></div>
      <div className="preference-item"><span>Bond ceiling</span><b>1 year · Penalty below ₹1 lakh</b></div>
      <div className="preference-item"><span>Applied-company exclusions</span><b>8 companies excluded</b></div>
      <p className="settings-note">Preference editing will be added in the next settings iteration. The backend stores these rules on the candidate profile.</p>
    </div>
  </form>;
}

function Empty({ title, detail, action }: { title: string; detail: string; action?: () => void }) {
  return <div className="empty-state"><div className="empty-icon">⌕</div><b>{title}</b><p>{detail}</p>{action && <button className="text-btn" onClick={action}>Go to job discovery →</button>}</div>;
}
