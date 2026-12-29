import { ChangeEvent, FormEvent, useEffect, useMemo, useState } from "react";
import { onIdTokenChanged, signOut, type User } from "firebase/auth";
import { api, setApiAccessToken, Account, AccountUsage, Application, Contact, EmailDraft, GmailStatus, Job, MatchRow, Profile, Research, SourceBoard } from "./api";
import AccountSettings from "./AccountSettings";
import AuthGate from "./AuthGate";
import { auth } from "./firebase";

type Page = "Overview" | "Discover Jobs" | "Shortlisted" | "Company Research" | "Recruiter Contacts" | "Email Drafts" | "Applications" | "Settings";
const pages: Page[] = ["Overview", "Discover Jobs", "Shortlisted", "Company Research", "Recruiter Contacts", "Email Drafts", "Applications", "Settings"];
const statuses = ["Discovered", "Under Review", "Shortlisted", "Contact Found", "Email Drafted", "Email Sent", "Applied", "Follow-up Due", "Interview", "Rejected", "No Response", "Closed"];

function money(value: number | null) {
  return value == null ? "Not disclosed" : "₹" + value.toLocaleString("en-IN") + "/mo";
}
function Status({ value }: { value: string }) {
  return <span className={"status status-" + value.toLowerCase()}>{value}</span>;
}

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [account, setAccount] = useState<Account | null>(null);
  const [usage, setUsage] = useState<AccountUsage | null>(null);
  const [consentRequired, setConsentRequired] = useState(false);
  const [page, setPage] = useState<Page>("Overview");
  const [profile, setProfile] = useState<Profile | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [sourceBoards, setSourceBoards] = useState<SourceBoard[]>([]);
  const [matches, setMatches] = useState<MatchRow[]>([]);
  const [applications, setApplications] = useState<Application[]>([]);
  const [research, setResearch] = useState<Research[]>([]);
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [drafts, setDrafts] = useState<EmailDraft[]>([]);
  const [gmail, setGmail] = useState<GmailStatus | null>(null);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [board, setBoard] = useState("");
  const [companyLabel, setCompanyLabel] = useState("");
  const [source, setSource] = useState("greenhouse");

  async function refresh() {
    setLoading(true); setError("");
    try {
      const [p, j, s, m, a, r, c, d, g, u] = await Promise.all([
        api.profile(), api.jobs(), api.sources(), api.matches(), api.applications(), api.research(), api.contacts(), api.drafts(), api.gmailStatus(), api.accountUsage(),
      ]);
      setProfile(p); setJobs(j); setSourceBoards(s); setMatches(m); setApplications(a); setResearch(r); setContacts(c); setDrafts(d); setGmail(g); setUsage(u);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load the workspace.");
    } finally { setLoading(false); }
  }
  useEffect(() => {
    if (!auth) {
      setAuthReady(true);
      setLoading(false);
      return;
    }
    const unsubscribe = onIdTokenChanged(auth, async (nextUser) => {
      setUser(nextUser);
      setApiAccessToken(null);
      setAccount(null);
      setConsentRequired(false);
      if (!nextUser) {
        setProfile(null); setJobs([]); setApplications([]); setDrafts([]); setError(""); setNotice("");
        setLoading(false); setAuthReady(true);
        return;
      }
      if (!nextUser.emailVerified) {
        setLoading(false); setAuthReady(true);
        return;
      }
      setAuthReady(false);
      try {
        setApiAccessToken(await nextUser.getIdToken());
        const current = await api.accountMe();
        if (current.status !== "active") throw new Error("This account is not active. Contact support.");
        setAccount(current);
        const requiresConsent = current.required_terms_version !== "draft" &&
          (!current.terms_accepted || !current.privacy_accepted);
        setConsentRequired(requiresConsent);
        if (requiresConsent) setLoading(false);
        else await refresh();
      } catch (e) {
        setError(e instanceof Error ? e.message : "Could not open your account.");
        setLoading(false);
      } finally { setAuthReady(true); }
    });
    return unsubscribe;
  }, []);

  useEffect(() => {
    const gmailResult = new URLSearchParams(window.location.search).get("gmail");
    if (gmailResult) {
      setNotice(gmailResult === "connected" ? "Gmail account connected." : "Gmail connection failed. Check OAuth settings and try again.");
      window.history.replaceState({}, "", window.location.pathname);
    }
  }, []);

  const eligible = useMemo(() => matches.filter((row) => row.match.status === "eligible"), [matches]);
  const unclear = useMemo(() => matches.filter((row) => row.match.status === "unclear"), [matches]);
  const activeApplications = applications.filter((a) => !["Rejected", "Closed"].includes(a.status));

  async function evaluate() {
    setBusy(true); setNotice(""); setError("");
    try { const result = await api.evaluateAll(); await refresh(); setNotice("Evaluated " + result.evaluated + " active listings."); }
    catch (e) { setError(e instanceof Error ? e.message : "Evaluation failed."); }
    finally { setBusy(false); }
  }
  async function ingest(event: FormEvent) {
    event.preventDefault();
    if (!board.trim()) return;
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await api.ingest(source, board.trim(), companyLabel.trim());
      await refresh();
      setNotice("Fetched " + result.fetched + "; added " + result.inserted + "; duplicates " + result.duplicates + "; skipped " + result.skipped + ".");
      setBoard(""); setCompanyLabel("");
    } catch (e) { setError(e instanceof Error ? e.message : "Import failed."); }
    finally { setBusy(false); }
  }
  async function registerBoard() {
    if (!board.trim()) return;
    setBusy(true); setError(""); setNotice("");
    try {
      await api.registerSource({
        kind: source, board_key: board.trim(),
        company_name: companyLabel.trim() || board.trim(), enabled: true,
      });
      await refresh();
      setNotice("Job board saved for daily GitHub Actions refresh.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save job board."); }
    finally { setBusy(false); }
  }
  async function refreshBoards() {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await api.refreshSources();
      await refresh();
      setNotice("Daily refresh complete: " + result.refreshed + " boards refreshed; " + result.failed + " failed.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not refresh saved job boards."); }
    finally { setBusy(false); }
  }
  async function toggleBoard(id: number, enabled: boolean) {
    try { await api.updateSource(id, enabled); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not update board."); }
  }
  async function removeBoard(id: number) {
    if (!window.confirm("Remove this saved job board from your account? Imported public job listings and application history will remain.")) return;
    setBusy(true); setError(""); setNotice("");
    try { await api.deleteSource(id); await refresh(); setNotice("Saved job board removed. Its public job listings and your application history were kept."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not remove board."); }
    finally { setBusy(false); }
  }
  async function apply(jobId: number) {
    setError(""); setNotice("");
    try { await api.createApplication(jobId); await refresh(); setNotice("Added to your application tracker."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not create application."); }
  }
  async function shortlist(jobId: number, status: "Shortlisted" | "Under Review") {
    setError(""); setNotice("");
    try { await api.createApplication(jobId, status); await refresh(); setNotice(status === "Shortlisted" ? "Added to your shortlist. No email was created or sent." : "Added to your review queue. Verify the unclear details before proceeding."); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not add this opening to your queue."); }
  }
  async function updateStatus(id: number, status: string) {
    try { await api.updateApplication(id, status); await refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not update status."); }
  }
  async function connectGmail() {
    setBusy(true); setError("");
    try { const result = await api.gmailConnect(); window.location.assign(result.authorization_url); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not start Gmail connection."); }
    finally { setBusy(false); }
  }
  async function syncReplies() {
    setBusy(true); setError(""); setNotice("");
    try { const result = await api.syncGmailReplies(); await refresh(); setNotice("Synced " + result.new_replies + " new Gmail replies."); }
    catch (e) { setError(e instanceof Error ? e.message : "Gmail reply sync failed."); }
    finally { setBusy(false); }
  }
  async function disconnectGmail() {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await api.disconnectGmail();
      await refresh();
      setNotice(result.google_access_revoked
        ? "Gmail disconnected and Google access revoked."
        : "Gmail disconnected from NustMail. Google could not confirm revocation; revoke NustMail manually in your Google Account connections.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not disconnect Gmail."); }
    finally { setBusy(false); }
  }
  async function uploadResume(id: number, file: File) {
    await api.uploadResume(id, file); await refresh(); setNotice("Resume PDF attached to the draft.");
  }
  async function sendDraft(id: number) {
    setBusy(true); setError(""); setNotice("");
    try { await api.sendDraft(id); await refresh(); setNotice("Approved email sent through Gmail."); }
    catch (e) { setError(e instanceof Error ? e.message : "Email could not be sent."); }
    finally { setBusy(false); }
  }

  const visibleJobs = jobs.filter((job) => {
    const q = search.toLowerCase();
    return !q || (job.title + " " + job.company_name + " " + job.location).toLowerCase().includes(q);
  });
  const titles: Record<Page, string> = {
    Overview: "A clear view of opportunities, fit and your application pipeline.",
    "Discover Jobs": "Import live listings and inspect source-backed job details.",
    Shortlisted: "Review eligible roles and listings that need human verification.",
    "Company Research": "Store documented product, stack and engineering context for each employer.",
    "Recruiter Contacts": "Keep recruiter details linked to public evidence. Unverified addresses are never used.",
    "Email Drafts": "Generate, edit and approve role-specific emails. Sending is a separate integration step.",
    Applications: "Keep every application, status change and follow-up in one place.",
    Settings: "Keep your candidate profile and matching rules up to date.",
  };

  if (!user || !user.emailVerified || !account) {
    return <AuthGate user={user} ready={authReady} error={error} onRefresh={async () => {
      if (!auth?.currentUser) return;
      setError("");
      try {
        setApiAccessToken(await auth.currentUser.getIdToken(true));
        const current = await api.accountMe();
        if (current.status !== "active") throw new Error("This account is not active. Contact support.");
        setAccount(current);
        const requiresConsent = current.required_terms_version !== "draft" &&
          (!current.terms_accepted || !current.privacy_accepted);
        setConsentRequired(requiresConsent);
        if (!requiresConsent) await refresh();
      } catch (e) { setError(e instanceof Error ? e.message : "Could not open your account."); }
    }} />;
  }
  if (consentRequired && account) {
    return <ConsentGate account={account} onAccept={async () => {
      setBusy(true); setError("");
      try {
        const current = await api.acceptConsent();
        setAccount(current); setConsentRequired(false);
        await refresh();
      } catch (e) { setError(e instanceof Error ? e.message : "Could not save consent."); }
      finally { setBusy(false); }
    }} busy={busy} error={error} onDeleted={() => { setApiAccessToken(null); if (auth) void signOut(auth); }} />;
  }

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark">N</div><div><b>NustMail</b><small>YOUR PRIVATE WORKSPACE</small></div></div>
      <div className="nav-label">WORKSPACE</div>
      <nav>{pages.map((item) => <button key={item} className={"nav-item " + (page === item ? "active" : "")} onClick={() => setPage(item)}>
        <span className="nav-dot">{item === "Overview" ? "◫" : item === "Discover Jobs" ? "⌕" : item === "Shortlisted" ? "☆" : item === "Company Research" ? "◉" : item === "Recruiter Contacts" ? "♙" : item === "Email Drafts" ? "✉" : item === "Applications" ? "▤" : "⚙"}</span>{item}
        {item === "Applications" && applications.length > 0 && <span className="nav-count">{applications.length}</span>}
        {item === "Email Drafts" && drafts.some((d) => d.status === "Draft") && <span className="nav-count">{drafts.filter((d) => d.status === "Draft").length}</span>}
      </button>)}</nav>
      <div className="sidebar-bottom">
        <div className="candidate-mini"><div className="avatar">{profile?.full_name?.split(" ").map((x) => x[0]).join("").slice(0, 2) || "U"}</div><div><b>{profile?.full_name ?? "Candidate"}</b><small>{profile?.location ?? "Loading profile"}</small></div></div>
        <span className="api-state"><i /> Free account</span>
      </div>
    </aside>

    <main className="main-content">
      <header className="topbar"><div className="crumb">Workspace <span>/</span> {page}</div><div className="top-actions"><span className="today-label">Candidate workspace</span><button className="icon-btn" onClick={() => void refresh()} title="Refresh">↻</button><button className="small-btn" onClick={() => { setApiAccessToken(null); if (auth) void signOut(auth); }}>Sign out</button></div></header>
      <div className="page-wrap">
        <div className="page-heading"><div><div className="eyebrow">JOB SEARCH AUTOMATION</div><h1>{page}</h1><p>{titles[page]}</p></div>
          <div className="heading-actions">{page !== "Settings" && <button className="btn btn-primary" onClick={() => void evaluate()} disabled={busy}>{busy ? "Working…" : "↻  Re-evaluate jobs"}</button>}</div>
        </div>
        {error && <div className="alert alert-error">{error}</div>}
        {notice && <div className="alert alert-success">{notice}</div>}
        {loading ? <div className="panel loading">Loading workspace…</div> : <>
          {page === "Overview" && <Overview jobs={jobs} eligible={eligible} unclear={unclear} applications={applications} drafts={drafts} go={setPage} />}
          {page === "Discover Jobs" && <section className="stack">
            <form className="panel ingest-panel" onSubmit={ingest}>
              <div><h2>Import a company job board</h2><p>Fetch current public listings from Greenhouse, Lever or Ashby.</p></div>
              <div className="ingest-fields"><select value={source} onChange={(e) => setSource(e.target.value)}><option value="greenhouse">Greenhouse</option><option value="lever">Lever</option><option value="ashby">Ashby</option></select><input value={board} onChange={(e) => setBoard(e.target.value)} placeholder="Board slug" required /><input value={companyLabel} onChange={(e) => setCompanyLabel(e.target.value)} placeholder="Company display name (optional)" /><div className="ingest-actions"><button type="button" className="btn btn-secondary" disabled={busy || !board.trim()} onClick={() => void registerBoard()}>Save board</button><button className="btn btn-primary" disabled={busy}>{busy ? "Importing…" : "Import now"}</button></div></div>
            </form>
            <div className="panel source-board-panel">
              <div className="panel-head"><div><h2>Saved job boards</h2><p>{sourceBoards.length} configured · GitHub Actions can refresh enabled boards every day at 9:00 AM IST.</p></div><button className="btn btn-secondary" disabled={busy || !sourceBoards.some((item) => item.enabled)} onClick={() => void refreshBoards()}>{busy ? "Refreshing…" : "Refresh saved boards"}</button></div>
              {sourceBoards.length ? <div className="source-board-list">{sourceBoards.map((item) => <div className="source-board-row" key={item.id}>
                <div><b>{item.company_name}</b><span>{item.kind} · {item.board_key} · {item.last_fetched_at ? "Last refreshed " + new Date(item.last_fetched_at).toLocaleString() : "Not refreshed yet"}</span></div>
                <div className="source-board-actions"><Status value={item.enabled ? "Enabled" : "Paused"} /><button className="small-btn" disabled={busy} onClick={() => void toggleBoard(item.id, !item.enabled)}>{item.enabled ? "Pause" : "Enable"}</button><button className="small-btn" disabled={busy} onClick={() => void removeBoard(item.id)}>Remove</button></div>
              </div>)}</div> : <p className="source-empty">Save a board above to include it in the daily refresh.</p>}
            </div>
            <div className="panel table-panel"><div className="panel-head"><div><h2>Discovered listings</h2><p>{jobs.length} stored jobs · source refreshes mark missing listings inactive</p></div><input className="search-input" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search title or company…" /></div><JobTable jobs={visibleJobs} matches={matches} applications={applications} onApply={apply} /></div>
          </section>}
          {page === "Shortlisted" && <section className="stack">
            <div className="split-head"><div><h2>Eligible opportunities</h2><p>Eligibility gates passed; review the original listing before applying.</p></div><span className="count-pill">{eligible.length} eligible</span></div>
            <MatchList rows={eligible} applications={applications} onShortlist={shortlist} />
            <div className="split-head"><div><h2>Needs verification</h2><p>Education, experience or remote-from-India eligibility is not explicit in the source.</p></div><span className="count-pill muted">{unclear.length} unclear</span></div>
            <MatchList rows={unclear} applications={applications} onShortlist={shortlist} />
          </section>}
          {page === "Company Research" && <ResearchPage records={research} onCreated={async (data) => { await api.createResearch(data); await refresh(); setNotice("Company research saved with source URLs."); }} />}
          {page === "Recruiter Contacts" && <ContactsPage contacts={contacts} onCreated={async (data) => { await api.createContact(data); await refresh(); setNotice("Contact saved as unverified until you check the evidence."); }} onVerify={async (id, verified) => { await api.verifyContact(id, verified); await refresh(); }} />}
          {page === "Email Drafts" && <DraftsPage jobs={jobs} contacts={contacts} drafts={drafts} gmailConnected={Boolean(gmail?.connected_accounts.length)} onGenerate={async (jobId, contactId) => { await api.generateDraft(jobId, contactId); await refresh(); setNotice("Personalised draft generated. Review it before approval."); }} onSave={async (id, subject, body) => { await api.updateDraft(id, subject, body); await refresh(); setNotice("Draft updated."); }} onApprove={async (id) => { await api.approveDraft(id); await refresh(); setNotice("Draft approved. It has not been sent."); }} onUpload={uploadResume} onSend={sendDraft} />}
          {page === "Applications" && <div className="panel table-panel"><div className="panel-head"><div><h2>Application tracker</h2><p>{activeApplications.length} active applications</p></div></div><ApplicationTable applications={applications} onStatus={updateStatus} /></div>}
          {page === "Settings" && profile && <section className="stack">
            {usage && <UsageSettings usage={usage} />}
            <AccountSettings email={user.email ?? ""} onDeleted={() => { setApiAccessToken(null); if (auth) void signOut(auth); }} />
            <GmailSettings gmail={gmail} busy={busy} onConnect={connectGmail} onSync={syncReplies} onDisconnect={disconnectGmail} />
            <ProfileSettings profile={profile} onSave={async (values) => {
              setBusy(true);
              try { const p = await api.updateProfile(values); setProfile(p); setNotice("Candidate profile saved."); }
              catch (e) { setError(e instanceof Error ? e.message : "Profile update failed."); }
              finally { setBusy(false); }
            }} busy={busy} />
          </section>}
        </>}
        <footer>Jobspace · Public-source listings only · Email sending always requires approval</footer>
      </div>
    </main>
  </div>;
}

function Overview({ jobs, eligible, unclear, applications, drafts, go }: { jobs: Job[]; eligible: MatchRow[]; unclear: MatchRow[]; applications: Application[]; drafts: EmailDraft[]; go: (p: Page) => void }) {
  const interviews = applications.filter((a) => a.status === "Interview").length;
  const followups = applications.filter((a) => a.status === "Follow-up Due").length;
  const awaitingApproval = drafts.filter((d) => d.status === "Draft").length;
  const stats = [
    { label: "Jobs discovered", value: jobs.length, meta: "Stored source listings", tone: "blue" },
    { label: "Eligible matches", value: eligible.length, meta: "All known gates passed", tone: "green" },
    { label: "Need verification", value: unclear.length, meta: "Manual review required", tone: "amber" },
    { label: "Applications", value: applications.length, meta: "Tracked opportunities", tone: "violet" },
    { label: "Email drafts", value: awaitingApproval, meta: "Waiting for your review", tone: "blue" },
    { label: "Interviews", value: interviews, meta: "Active interview stages", tone: "green" },
  ];
  return <div className="stack">
    <div className="welcome-strip"><div><div className="eyebrow light">YOUR JOB SEARCH, IN ONE PLACE</div><h2>Focus on roles where your engineering work matters.</h2><p>Discover, evaluate and track opportunities without losing the source context.</p></div><button className="btn btn-light" onClick={() => go("Discover Jobs")}>Discover jobs →</button></div>
    <div className="stat-grid">{stats.map((s) => <div className="stat-card" key={s.label}><div className={"stat-icon " + s.tone}>◈</div><div className="stat-label">{s.label}</div><div className="stat-value">{s.value}</div><div className="stat-meta">{s.meta}</div></div>)}</div>
    <div className="two-col">
      <div className="panel"><div className="panel-head"><div><h2>Top compatible roles</h2><p>Based on profile skills and eligibility rules</p></div><button className="text-btn" onClick={() => go("Shortlisted")}>View all →</button></div>
        {eligible.length ? <div className="compact-list">{eligible.slice(0, 5).map(({ job, match }) => <div className="compact-row" key={job.id}><div className="company-avatar">{job.company_name.slice(0, 1).toUpperCase()}</div><div className="compact-main"><b>{job.title}</b><span>{job.company_name} · {job.location}</span></div><strong className="score">{match.score}%</strong></div>)}</div> : <Empty title="No eligible matches yet" detail="Import job boards and run the evaluation engine." action={() => go("Discover Jobs")} />}
      </div>
      <div className="panel"><div className="panel-head"><div><h2>Pipeline snapshot</h2><p>Application activity</p></div></div><div className="pipeline-stat"><div><span>Interviews</span><b>{interviews}</b></div><div><span>Follow-ups due</span><b>{followups}</b></div><div><span>Emails awaiting approval</span><b>{awaitingApproval}</b></div></div><button className="btn btn-secondary full-btn" onClick={() => go("Applications")}>Open application tracker</button></div>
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

function MatchList({ rows, applications, onShortlist }: { rows: MatchRow[]; applications: Application[]; onShortlist: (id: number, status: "Shortlisted" | "Under Review") => void }) {
  const tracked = new Set(applications.map((a) => a.job_id));
  return rows.length ? <div className="match-grid">{rows.map(({ job, match }) => <article className="match-card" key={job.id}>
    <div className="match-top"><div className="company-avatar large">{job.company_name.slice(0, 1).toUpperCase()}</div><div className="match-score">{match.score}<small>/100</small></div></div>
    <h3>{job.title}</h3><p className="company-line">{job.company_name} · {job.location}</p>
    <div className="tag-row">{job.required_skills.slice(0, 4).map((s) => <span className="tag" key={s}>{s}</span>)}</div>
    <div className="reason-list">{match.reasons.slice(0, 3).map((r) => <span key={r}>• {r}</span>)}</div>
    <div className="match-actions"><a href={job.source_url} target="_blank" rel="noreferrer">View source ↗</a>{tracked.has(job.id) ? <Status value="Tracked" /> : <button className="small-btn" onClick={() => onShortlist(job.id, match.status === "eligible" ? "Shortlisted" : "Under Review")}>{match.status === "eligible" ? "Shortlist" : "Review later"}</button>}</div>
  </article>)}</div> : <div className="panel"><Empty title="Nothing to review here" detail="Import jobs and evaluate them to populate this section." /></div>;
}

function ApplicationTable({ applications, onStatus }: { applications: Application[]; onStatus: (id: number, status: string) => void }) {
  return applications.length ? <div className="table-scroll"><table><thead><tr><th>ROLE / COMPANY</th><th>LOCATION</th><th>STATUS</th><th>FOLLOW-UP</th><th>SOURCE</th></tr></thead><tbody>{applications.map((a) => <tr key={a.id}>
    <td><b>{a.job.title}</b><span className="cell-sub">{a.job.company_name}</span></td><td>{a.job.location}</td>
    <td><select className="status-select" value={a.status} onChange={(e) => onStatus(a.id, e.target.value)}>{statuses.map((s) => <option key={s}>{s}</option>)}</select></td>
    <td>{a.follow_up_at ? new Date(a.follow_up_at).toLocaleDateString() : "—"}</td><td><a href={a.job.source_url} target="_blank" rel="noreferrer">Open ↗</a></td>
  </tr>)}</tbody></table></div> : <Empty title="No applications tracked yet" detail="Use Track on any discovered job to begin recording your pipeline." />;
}

function ResearchPage({ records, onCreated }: { records: Research[]; onCreated: (data: Omit<Research, "id" | "created_at">) => Promise<void> }) {
  const [company, setCompany] = useState("");
  const [summary, setSummary] = useState("");
  const [stack, setStack] = useState("");
  const [relevance, setRelevance] = useState("");
  const [sources, setSources] = useState("");
  const [initiatives, setInitiatives] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(e: FormEvent) {
    e.preventDefault(); setError(""); setBusy(true);
    try {
      const initiativesParsed = initiatives.trim() ? JSON.parse(initiatives) : [];
      if (!Array.isArray(initiativesParsed)) throw new Error("Recent initiatives must be a JSON array.");
      await onCreated({
        company_name: company.trim(), product_summary: summary.trim(),
        technology_stack: stack.split(",").map((x) => x.trim()).filter(Boolean),
        recent_initiatives: initiativesParsed, role_relevance: relevance.trim(),
        source_urls: sources.split(/\s*,\s*/).map((x) => x.trim()).filter(Boolean),
      });
      setCompany(""); setSummary(""); setStack(""); setRelevance(""); setSources(""); setInitiatives("");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save company research."); }
    finally { setBusy(false); }
  }
  return <div className="stack">
    <form className="panel research-form" onSubmit={submit}><div className="panel-head"><div><h2>Add source-backed company research</h2><p>Enter documented facts and links. The email generator is restricted to this saved context.</p></div></div>
      {error && <div className="alert alert-error">{error}</div>}
      <div className="form-grid">
        <label>Company name<input value={company} onChange={(e) => setCompany(e.target.value)} required /></label>
        <label>Technology stack<input value={stack} onChange={(e) => setStack(e.target.value)} placeholder="Go, PostgreSQL, Kubernetes" /></label>
        <label className="span-two">What the company builds<textarea rows={3} value={summary} onChange={(e) => setSummary(e.target.value)} required /></label>
        <label className="span-two">Relevance to the role<textarea rows={3} value={relevance} onChange={(e) => setRelevance(e.target.value)} placeholder="Role requirements and specific technical fit" /></label>
        <label className="span-two">Recent initiatives (optional JSON array)<textarea rows={2} value={initiatives} onChange={(e) => setInitiatives(e.target.value)} placeholder='[{"summary":"Documented product update","url":"https://..."}]' /></label>
        <label className="span-two">Source URLs (comma-separated)<textarea rows={2} value={sources} onChange={(e) => setSources(e.target.value)} required placeholder="https://company.com/about, https://company.com/careers" /></label>
      </div>
      <div className="form-footer"><span>Source URLs are required; avoid unverified assumptions about internal engineering problems.</span><button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save research"}</button></div>
    </form>
    <div className="panel"><div className="panel-head"><div><h2>Saved company research</h2><p>{records.length} research records</p></div></div>
      {records.length ? <div className="research-list">{records.map((r) => <article className="research-row" key={r.id}><div><b>{r.company_name}</b><p>{r.product_summary}</p><span className="cell-sub">Stack: {r.technology_stack.join(", ") || "Not listed"}</span><span className="cell-sub">{r.source_urls.map((url) => <a key={url} href={url} target="_blank" rel="noreferrer">{new URL(url).hostname} ↗　</a>)}</span></div></article>)}</div> : <Empty title="No company research saved" detail="Add documented company and role context before generating outreach." />}
    </div>
  </div>;
}

function ContactsPage({ contacts, onCreated, onVerify }: { contacts: Contact[]; onCreated: (data: Omit<Contact, "id" | "verified" | "created_at">) => Promise<void>; onVerify: (id: number, verified: boolean) => Promise<void> }) {
  const [company, setCompany] = useState("");
  const [name, setName] = useState("");
  const [designation, setDesignation] = useState("");
  const [email, setEmail] = useState("");
  const [linkedin, setLinkedin] = useState("");
  const [evidence, setEvidence] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(e: FormEvent) {
    e.preventDefault(); setError(""); setBusy(true);
    try {
      await onCreated({
        company_name: company.trim(), name: name.trim() || null,
        designation: designation.trim() || null, public_email: email.trim() || null,
        linkedin_url: linkedin.trim() || null, evidence_url: evidence.trim(),
      });
      setCompany(""); setName(""); setDesignation(""); setEmail(""); setLinkedin(""); setEvidence("");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save contact."); }
    finally { setBusy(false); }
  }
  return <div className="stack">
    <form className="panel" onSubmit={submit}><div className="panel-head"><div><h2>Add recruiter or hiring contact</h2><p>Evidence URL is required. New contacts stay unverified until you review the public source.</p></div></div>
      {error && <div className="alert alert-error">{error}</div>}
      <div className="form-grid">
        <label>Company<input value={company} onChange={(e) => setCompany(e.target.value)} required /></label>
        <label>Contact name<input value={name} onChange={(e) => setName(e.target.value)} /></label>
        <label>Designation<input value={designation} onChange={(e) => setDesignation(e.target.value)} /></label>
        <label>Public professional email<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} /></label>
        <label>LinkedIn URL<input type="url" value={linkedin} onChange={(e) => setLinkedin(e.target.value)} /></label>
        <label>Evidence URL<input type="url" value={evidence} onChange={(e) => setEvidence(e.target.value)} required /></label>
      </div>
      <div className="form-footer"><span>Never enter an inferred email address or generic support inbox.</span><button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save contact"}</button></div>
    </form>
    <div className="panel"><div className="panel-head"><div><h2>Recruiter contacts</h2><p>{contacts.length} saved contacts · review evidence before verification</p></div></div>
      {contacts.length ? <div className="contact-list">{contacts.map((c) => <div className="contact-row" key={c.id}><div className="company-avatar">{(c.name || c.company_name).slice(0, 1).toUpperCase()}</div><div className="contact-main"><b>{c.name || "Name not listed"}</b><span>{c.designation || "Designation not listed"} · {c.company_name}</span><span>{c.public_email || "No public email saved"}</span><a href={c.evidence_url} target="_blank" rel="noreferrer">View evidence ↗</a></div><div className="contact-actions"><Status value={c.verified ? "Verified" : "Unverified"} />{!c.verified && c.public_email && <button className="small-btn" onClick={() => void onVerify(c.id, true)}>Mark verified</button>}{c.verified && <button className="small-btn" onClick={() => void onVerify(c.id, false)}>Revoke</button>}</div></div>)}</div> : <Empty title="No recruiter contacts yet" detail="Save only publicly listed professional contact information with evidence." />}
    </div>
  </div>;
}

function DraftsPage({ jobs, contacts, drafts, gmailConnected, onGenerate, onSave, onApprove, onUpload, onSend }: {
  jobs: Job[]; contacts: Contact[]; drafts: EmailDraft[]; gmailConnected: boolean;
  onGenerate: (jobId: number, contactId: number | null) => Promise<void>;
  onSave: (id: number, subject: string, body: string) => Promise<void>;
  onApprove: (id: number) => Promise<void>;
  onUpload: (id: number, file: File) => Promise<void>;
  onSend: (id: number) => Promise<void>;
}) {
  const [jobId, setJobId] = useState("");
  const [contactId, setContactId] = useState("");
  const [busy, setBusy] = useState(false);
  const selectedJob = jobs.find((j) => j.id === Number(jobId));
  const companyContacts = contacts.filter((c) => selectedJob && c.company_name.toLowerCase() === selectedJob.company_name.toLowerCase());
  async function generate(e: FormEvent) {
    e.preventDefault(); if (!jobId) return;
    setBusy(true);
    try { await onGenerate(Number(jobId), contactId ? Number(contactId) : null); }
    catch (e) { alert(e instanceof Error ? e.message : "Draft generation failed."); }
    finally { setBusy(false); }
  }
  return <div className="stack">
    <form className="panel ingest-panel" onSubmit={generate}><div><h2>Generate personalised email</h2><p>Uses your saved profile and documented company research. This draft is generated with a free template; hosted AI is disabled until free quotas are verified.</p></div>
      <div className="ingest-fields"><select value={jobId} onChange={(e) => { setJobId(e.target.value); setContactId(""); }} required><option value="">Select job</option>{jobs.map((j) => <option value={j.id} key={j.id}>{j.company_name} — {j.title}</option>)}</select><select value={contactId} onChange={(e) => setContactId(e.target.value)}><option value="">No named contact</option>{companyContacts.map((c) => <option value={c.id} key={c.id}>{c.name || c.designation || "Contact"} {c.verified ? "· verified" : "· unverified"}</option>)}</select><button className="btn btn-primary" disabled={busy || !jobId}>{busy ? "Generating…" : "Generate draft"}</button></div>
    </form>
    <div className="panel"><div className="panel-head"><div><h2>Email drafts</h2><p>{drafts.length} saved · Gmail {gmailConnected ? "connected" : "not connected"}</p></div></div>
      {drafts.length ? <div className="draft-list">{drafts.map((d) => {
        const contact = contacts.find((item) => item.id === d.contact_id);
        return <DraftCard key={d.id} draft={d} job={jobs.find((j) => j.id === d.job_id)}
          recipient={d.recipient ?? (contact?.verified ? contact.public_email : null)}
          contactVerified={Boolean(contact?.verified && contact.public_email)}
          gmailConnected={gmailConnected} onSave={onSave} onApprove={onApprove}
          onUpload={onUpload} onSend={onSend} />;
      })}</div> : <Empty title="No email drafts yet" detail="Save company research and generate a role-specific draft." />}
    </div>
  </div>;
}

function DraftCard({ draft, job, recipient, contactVerified, gmailConnected, onSave, onApprove, onUpload, onSend }: {
  draft: EmailDraft; job?: Job; recipient: string | null; contactVerified: boolean; gmailConnected: boolean;
  onSave: (id: number, subject: string, body: string) => Promise<void>;
  onApprove: (id: number) => Promise<void>;
  onUpload: (id: number, file: File) => Promise<void>;
  onSend: (id: number) => Promise<void>;
}) {
  const [subject, setSubject] = useState(draft.subject);
  const [body, setBody] = useState(draft.body);
  const [busy, setBusy] = useState(false);
  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const input = event.currentTarget;
    const file = input.files?.[0];
    if (!file) return;
    setBusy(true);
    try { await onUpload(draft.id, file); }
    catch (e) { alert(e instanceof Error ? e.message : "Resume upload failed."); }
    finally { setBusy(false); input.value = ""; }
  }
  return <article className="draft-card"><div className="draft-header"><div><b>{job?.title || "Job"} · {job?.company_name || "Company"}</b><span>{recipient || "No verified recipient email"} · {new Date(draft.created_at).toLocaleString()}</span>{draft.recommended_resume && <span>Recommended resume: {draft.recommended_resume}</span>}</div><Status value={draft.status} /></div>
    <label>Subject<input value={subject} disabled={draft.status !== "Draft"} onChange={(e) => setSubject(e.target.value)} /></label>
    <label>Message<textarea rows={8} value={body} disabled={draft.status !== "Draft"} onChange={(e) => setBody(e.target.value)} /></label>
    {draft.status !== "Sent" && <label>Resume PDF<input type="file" accept="application/pdf,.pdf" onChange={upload} disabled={busy} /><small>{draft.resume_filename ? "Attached: " + draft.resume_filename : "A PDF resume is required before sending."}</small></label>}
    <div className="form-footer"><span>{draft.status === "Sent" ? "Email sent through Gmail." : "Approval does not send the message."}</span>
      {draft.status === "Draft" && <div className="draft-buttons">
        <button type="button" className="btn btn-secondary" disabled={busy} onClick={async () => { setBusy(true); try { await onSave(draft.id, subject, body); } finally { setBusy(false); } }}>Save changes</button>
        <button type="button" className="btn btn-primary" disabled={busy || !contactVerified} onClick={async () => { setBusy(true); try { await onApprove(draft.id); } finally { setBusy(false); } }}>Approve draft</button>
      </div>}
      {draft.status === "Approved" && <div className="draft-buttons"><button type="button" className="btn btn-primary" disabled={busy || !gmailConnected || (draft.resume_attachment_required && !draft.resume_filename)} onClick={async () => { setBusy(true); try { await onSend(draft.id); } finally { setBusy(false); } }}>Send approved email</button></div>}
    </div>
  </article>;
}

function GmailSettings({ gmail, busy, onConnect, onSync, onDisconnect }: {
  gmail: GmailStatus | null; busy: boolean; onConnect: () => void; onSync: () => void; onDisconnect: () => void;
}) {
  const accounts = gmail?.connected_accounts ?? [];
  return <div className="panel gmail-settings">
    <div className="panel-head"><div><h2>Gmail integration</h2><p>Google OAuth for approved drafts, sending and reply sync.</p></div><Status value={accounts.length ? "Connected" : "Not connected"} /></div>
    {!gmail?.configured && <div className="draft-warning">Configure GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI, APP_SECRET_KEY and TOKEN_ENCRYPTION_KEY in the backend environment.</div>}
    {accounts.map((email) => <div className="preference-item" key={email}><span>Connected account</span><b>{email}</b></div>)}
    <div className="gmail-actions">
      {gmail?.configured && accounts.length === 0 && <button className="btn btn-primary" disabled={busy} onClick={onConnect}>Connect Gmail with Google OAuth</button>}
      {accounts.length > 0 && <>
        <button className="btn btn-secondary" disabled={busy} onClick={onSync}>Sync Gmail replies</button>
        <button className="btn btn-danger" disabled={busy} onClick={() => {
          if (window.confirm("Disconnect Gmail from NustMail? Stored Gmail tokens will be removed.")) onDisconnect();
        }}>Disconnect Gmail</button>
      </>}
    </div>
    <p className="settings-note">Tokens are encrypted at rest. Sending is available only for drafts you explicitly approve and requires a PDF resume.</p>
  </div>;
}

function ProfileSettings({ profile, onSave, busy }: { profile: Profile; onSave: (v: Partial<Profile>) => Promise<void>; busy: boolean }) {
  const prefs = profile.preferences || {};
  const [name, setName] = useState(profile.full_name);
  const [email, setEmail] = useState(profile.email);
  const [phone, setPhone] = useState(profile.phone || "");
  const [location, setLocation] = useState(profile.location);
  const [availability, setAvailability] = useState(profile.availability);
  const [experienceYears, setExperienceYears] = useState(profile.total_experience_years == null ? "" : String(profile.total_experience_years));
  const [skills, setSkills] = useState(profile.skills.join(", "));
  const [github, setGithub] = useState(profile.github_url);
  const [linkedin, setLinkedin] = useState(profile.linkedin_url);
  const [education, setEducation] = useState(JSON.stringify(profile.education, null, 2));
  const [workExperience, setWorkExperience] = useState(JSON.stringify(profile.work_experience || [], null, 2));
  const [projects, setProjects] = useState(JSON.stringify(profile.projects, null, 2));
  const [mode, setMode] = useState(String(prefs.search_mode || "assisted"));
  const [roles, setRoles] = useState(Array.isArray(prefs.preferred_roles) ? (prefs.preferred_roles as string[]).join(", ") : "");
  const [locations, setLocations] = useState(Array.isArray(prefs.preferred_locations) ? (prefs.preferred_locations as string[]).join(", ") : "");
  const [workModes, setWorkModes] = useState(Array.isArray(prefs.work_modes) ? (prefs.work_modes as string[]).join(", ") : "onsite, hybrid, remote");
  const minimum = (prefs.minimum_monthly_inr && typeof prefs.minimum_monthly_inr === "object" ? prefs.minimum_monthly_inr : {}) as Record<string, number>;
  const [puneMinimum, setPuneMinimum] = useState(String(minimum.Pune ?? minimum.default ?? 0));
  const [otherMinimum, setOtherMinimum] = useState(String(minimum.other ?? minimum.default ?? 0));
  const [excluded, setExcluded] = useState(Array.isArray(prefs.excluded_companies) ? (prefs.excluded_companies as string[]).join(", ") : "");
  const [previouslyApplied, setPreviouslyApplied] = useState(Array.isArray(prefs.previously_applied_companies) ? (prefs.previously_applied_companies as string[]).join(", ") : "");
  const [maxAge, setMaxAge] = useState(String(prefs.max_posting_age_days ?? 14));
  const [maxBondMonths, setMaxBondMonths] = useState(String(prefs.max_bond_months ?? 12));
  const [maxBondPenalty, setMaxBondPenalty] = useState(String(prefs.max_bond_penalty_inr ?? 99999));
  const [allowUndisclosedComp, setAllowUndisclosedComp] = useState(Boolean(prefs.allow_undisclosed_compensation));
  const [allowUndisclosedBond, setAllowUndisclosedBond] = useState(Boolean(prefs.allow_undisclosed_bond));
  const [relocationOpen, setRelocationOpen] = useState(Boolean(prefs.relocation_open));
  const [resumeProfiles, setResumeProfiles] = useState(JSON.stringify(prefs.resume_profiles || [], null, 2));
  const [formError, setFormError] = useState("");

  const split = (value: string) => value.split(",").map((item) => item.trim()).filter(Boolean);
  const submit = (event: FormEvent) => {
    event.preventDefault(); setFormError("");
    try {
      const parsedEducation = JSON.parse(education);
      const parsedWork = JSON.parse(workExperience);
      const parsedProjects = JSON.parse(projects);
      const parsedResumeProfiles = JSON.parse(resumeProfiles);
      if (![parsedEducation, parsedWork, parsedProjects, parsedResumeProfiles].every(Array.isArray)) {
        throw new Error("Education, work history, projects and resume profiles must be JSON arrays.");
      }
      if ([puneMinimum, otherMinimum, maxAge, maxBondMonths, maxBondPenalty].some((value) => !Number.isFinite(Number(value)) || Number(value) < 0) ||
          (experienceYears.trim() && (!Number.isFinite(Number(experienceYears)) || Number(experienceYears) < 0))) {
        throw new Error("Experience, salary, posting age and bond limits must be non-negative numbers.");
      }
      const nextPreferences = {
        ...prefs,
        search_mode: mode,
        preferred_roles: split(roles),
        preferred_locations: split(locations),
        work_modes: split(workModes.toLowerCase()),
        minimum_monthly_inr: { Pune: Number(puneMinimum), other: Number(otherMinimum) },
        excluded_companies: split(excluded),
        previously_applied_companies: split(previouslyApplied),
        max_posting_age_days: Number(maxAge),
        max_bond_months: Number(maxBondMonths),
        max_bond_penalty_inr: Number(maxBondPenalty),
        allow_undisclosed_compensation: allowUndisclosedComp,
        allow_undisclosed_bond: allowUndisclosedBond,
        relocation_open: relocationOpen,
        resume_profiles: parsedResumeProfiles,
      };
      void onSave({
        full_name: name, email, phone, location, availability,
        total_experience_years: experienceYears.trim() ? Number(experienceYears) : null,
        skills: split(skills), github_url: github, linkedin_url: linkedin,
        education: parsedEducation, work_experience: parsedWork, projects: parsedProjects,
        preferences: nextPreferences,
      });
    } catch (error) { setFormError(error instanceof Error ? error.message : "Check the profile fields."); }
  };

  return <form className="settings-grid" onSubmit={submit}>
    <div className="panel settings-main">
      <div className="panel-head"><div><h2>Professional profile</h2><p>Complete this once; NustMail uses it for job matching and tailored outreach.</p></div></div>
      {formError && <div className="alert alert-error">{formError}</div>}
      <div className="form-grid">
        <label>Full name<input value={name} onChange={(e) => setName(e.target.value)} required /></label>
        <label>Email<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required /></label>
        <label>Phone<input value={phone} onChange={(e) => setPhone(e.target.value)} /></label>
        <label>Current location<input value={location} onChange={(e) => setLocation(e.target.value)} required /></label>
        <label>Availability<input value={availability} onChange={(e) => setAvailability(e.target.value)} placeholder="Immediate, 30 days, etc." /></label>
        <label>Total relevant experience (years)<input type="number" min="0" max="60" step="0.1" value={experienceYears} onChange={(e) => setExperienceYears(e.target.value)} /></label>
        <label className="span-two">Technical skills<textarea rows={3} value={skills} onChange={(e) => setSkills(e.target.value)} /><small>Separate skills with commas.</small></label>
        <label>GitHub profile<input type="url" value={github} onChange={(e) => setGithub(e.target.value)} /></label>
        <label>LinkedIn profile<input type="url" value={linkedin} onChange={(e) => setLinkedin(e.target.value)} /></label>
        <label className="span-two">Education (JSON array)<textarea rows={4} value={education} onChange={(e) => setEducation(e.target.value)} /><small>Include degree, field, institution and graduation year.</small></label>
        <label className="span-two">Work experience (JSON array)<textarea rows={4} value={workExperience} onChange={(e) => setWorkExperience(e.target.value)} /><small>Include employer, title, dates, responsibilities and technologies where applicable.</small></label>
        <label className="span-two">Projects (JSON array)<textarea rows={5} value={projects} onChange={(e) => setProjects(e.target.value)} /><small>Include project name, description, technologies and measurable impact.</small></label>
      </div>
    </div>
    <div className="panel settings-main">
      <div className="panel-head"><div><h2>Opportunity preferences</h2><p>These filters belong only to this account.</p></div></div>
      <div className="form-grid">
        <label>Search mode<select value={mode} onChange={(e) => setMode(e.target.value)}><option value="assisted">Assisted — I choose opportunities</option><option value="automatic">Automatic — shortlist eligible opportunities</option></select><small>Automatic mode only adds recently verified eligible listings to your tracker. It never emails employers.</small></label>
        <label>Preferred role titles<input value={roles} onChange={(e) => setRoles(e.target.value)} placeholder="Backend Developer, Software Engineer" /><small>Comma-separated. Leave blank to use default software-development roles.</small></label>
        <label>Preferred cities<input value={locations} onChange={(e) => setLocations(e.target.value)} placeholder="Pune, Mumbai, Bengaluru" /></label>
        <label>Work modes<input value={workModes} onChange={(e) => setWorkModes(e.target.value)} placeholder="onsite, hybrid, remote" /></label>
        <label>Minimum monthly compensation — Pune (₹)<input type="number" min="0" value={puneMinimum} onChange={(e) => setPuneMinimum(e.target.value)} /></label>
        <label>Minimum monthly compensation — other locations (₹)<input type="number" min="0" value={otherMinimum} onChange={(e) => setOtherMinimum(e.target.value)} /></label>
        <label>Maximum posting age (days)<input type="number" min="0" value={maxAge} onChange={(e) => setMaxAge(e.target.value)} /><small>Use 0 to disable this filter.</small></label>
        <label>Maximum bond duration (months)<input type="number" min="0" value={maxBondMonths} onChange={(e) => setMaxBondMonths(e.target.value)} /></label>
        <label>Maximum bond penalty (₹)<input type="number" min="0" value={maxBondPenalty} onChange={(e) => setMaxBondPenalty(e.target.value)} /></label>
        <label className="span-two">Excluded companies<input value={excluded} onChange={(e) => setExcluded(e.target.value)} placeholder="Companies you do not want to see" /></label>
        <label className="span-two">Previously applied companies<input value={previouslyApplied} onChange={(e) => setPreviouslyApplied(e.target.value)} placeholder="Company A, Company B" /></label>
        <label className="check-setting"><input type="checkbox" checked={allowUndisclosedComp} onChange={(e) => setAllowUndisclosedComp(e.target.checked)} /> Allow listings with undisclosed compensation (will require manual confirmation).</label>
        <label className="check-setting"><input type="checkbox" checked={allowUndisclosedBond} onChange={(e) => setAllowUndisclosedBond(e.target.checked)} /> Allow listings with undisclosed bond terms (will require manual confirmation).</label>
        <label className="check-setting"><input type="checkbox" checked={relocationOpen} onChange={(e) => setRelocationOpen(e.target.checked)} /> Open to relocation.</label>
        <label className="span-two">Resume selection rules (JSON array)<textarea rows={4} value={resumeProfiles} onChange={(e) => setResumeProfiles(e.target.value)} /><small>Example: [{"label":"Backend resume","keywords":["backend","Go","PostgreSQL"]}]</small></label>
      </div>
      <div className="form-footer"><span>Automatic mode only shortlists; human review remains required before outreach.</span><button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save profile & rules"}</button></div>
    </div>
  </form>;
}
function ConsentGate({ account, onAccept, busy, error, onDeleted }: {
  account: Account; onAccept: () => Promise<void>; busy: boolean; error: string; onDeleted: () => void;
}) {
  const [accepted, setAccepted] = useState(false);
  return <div className="login-shell"><section className="panel login-panel">
    <div className="brand"><div className="brand-mark">N</div><div><b>NustMail</b><small>ACCOUNT CONSENT</small></div></div>
    <h1>Review updated policies</h1>
    <p>Before using your workspace, review the current legal documents and confirm your acceptance. Your consent version and timestamp are recorded with your account.</p>
    <p><a href="/legal/terms-of-service.html" target="_blank" rel="noreferrer">Terms of Service · {account.required_terms_version}</a></p>
    <p><a href="/legal/privacy-policy.html" target="_blank" rel="noreferrer">Privacy Policy · {account.required_privacy_version}</a></p>
    {error && <div className="alert alert-error">{error}</div>}
    <label className="consent-check"><input type="checkbox" checked={accepted} onChange={(event) => setAccepted(event.target.checked)} /><span>I have read and agree to both documents.</span></label>
    <button type="button" className="btn btn-primary" disabled={busy || !accepted} onClick={() => void onAccept()}>{busy ? "Saving…" : "Accept and continue"}</button>
    <AccountSettings email={account.email} onDeleted={onDeleted} />
  </section></div>;
}

function UsageSettings({ usage }: { usage: AccountUsage }) {
  return <section className="panel usage-panel">
    <div className="panel-head"><div><h2>Free account usage</h2><p>No payment method, paid fallback or automatic charges.</p></div><span className="count-pill">FREE</span></div>
    <div className="usage-grid">
      <div><b>Active applications</b><strong>{usage.active_applications} / {usage.active_application_limit}</strong><small>{usage.active_applications_remaining} remaining · closed/rejected records stay in history but do not count.</small></div>
      <div><b>Saved job boards</b><strong>{usage.saved_job_boards} / {usage.saved_job_board_limit}</strong><small>{usage.saved_job_boards_remaining} remaining for this account.</small></div>
      <div><b>Email sends</b><strong>{usage.email_sends_limit > 0 ? `${usage.email_sends_today} / ${usage.email_sends_limit}` : "Disabled"}</strong><small>{usage.email_sends_limit > 0 ? `${usage.email_sends_remaining} remaining today` : "A daily free limit must be configured before sending is enabled."}</small></div>
      <div><b>Resume storage</b><strong>{(usage.resume_storage_used_bytes / (1024 * 1024)).toFixed(1)} / {(usage.resume_storage_limit_bytes / (1024 * 1024)).toFixed(0)} MiB</strong><small>{(usage.resume_storage_remaining_bytes / (1024 * 1024)).toFixed(1)} MiB remaining across all draft attachments.</small></div>
      <div><b>Cloud AI drafts</b><strong>{usage.ai_generation_enabled ? String(usage.ai_drafts_today) + " / " + String(usage.ai_drafts_limit) : "Unavailable"}</strong><small>{usage.ai_generation_enabled ? String(Math.max(0, usage.ai_drafts_limit - usage.ai_drafts_today)) + " remaining today" : "No free hosted AI provider is enabled. Free template drafts remain available."}</small></div>
      <div><b>AI generation</b><strong>Unavailable</strong><small>Cloud AI is off until a free provider and both account/global quotas are verified.</small></div>
    </div>
    <p className="usage-note">Template-based email drafts remain available at no API cost. If a configured limit is reached, that feature stops instead of switching to a paid service.</p>
  </section>;
}

function Empty({ title, detail, action }: { title: string; detail: string; action?: () => void }) {
  return <div className="empty-state"><div className="empty-icon">⌕</div><b>{title}</b><p>{detail}</p>{action && <button className="text-btn" onClick={action}>Go to job discovery →</button>}</div>;
}
