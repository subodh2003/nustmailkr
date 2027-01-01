import { ChangeEvent, FormEvent, useEffect, useMemo, useState, type Dispatch, type SetStateAction } from "react";
import { onIdTokenChanged, signOut, type User } from "firebase/auth";
import { api, setApiAccessToken, Account, AccountUsage, Application, Contact, EmailDraft, GmailStatus, Job, MatchRow, Profile, Research, SourceBoard } from "./api";
import AccountSettings from "./AccountSettings";
import AuthGate from "./AuthGate";
import { auth } from "./firebase";

type Page = "Home" | "Find Jobs" | "Shortlist" | "Auto Apply" | "Outreach" | "Applications" | "Settings";
const pages: Page[] = ["Home", "Find Jobs", "Shortlist", "Auto Apply", "Outreach", "Applications", "Settings"];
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
  const [page, setPage] = useState<Page>("Home");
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
  const [showRejected, setShowRejected] = useState(false);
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

  async function discoverJobs() {
    setBusy(true); setNotice(""); setError("");
    try {
      const result = await api.discoverJobs();
      await refresh();
      const sourceNames = result.sources.map((item) => item.source + ": " + item.status).join(" · ");
      setNotice(
        "Found " + result.fetched + " unique openings; added " + result.inserted +
        "; " + result.eligible + " eligible; " + result.unclear + " need review. " + sourceNames
      );
      if (!result.fetched && result.sources.every((item) => item.status !== "available")) {
        setError("The free public job sources could not be reached. Try again later or import a company board manually.");
        setNotice("");
      }
    } catch (e) { setError(e instanceof Error ? e.message : "Job discovery failed."); }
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
  async function prepareAutoApply(jobId: number) {
    const job = jobs.find((item) => item.id === jobId);
    const match = matches.find((item) => item.job.id === jobId)?.match;
    if (!job || !match || match.status !== "eligible" || !job.active || !job.last_verified_at) {
      setError("Only active, recently verified eligible jobs can be prepared.");
      return;
    }
    const applyWindow = window.open("about:blank", "_blank");
    if (!applyWindow) {
      setError("Allow pop-ups for NustMail to open the employer's application page.");
      return;
    }
    applyWindow.opener = null;
    const entryValue = (entry: Record<string, unknown>, key: string) => {
      const value = entry[key];
      return Array.isArray(value) ? value.join(", ") : String(value ?? "");
    };
    const education = profile?.education.map((item, index) => [
      "Education " + (index + 1),
      "Qualification: " + entryValue(item, "degree"),
      "Field: " + entryValue(item, "field"),
      "Institution: " + entryValue(item, "institution"),
      "Location: " + entryValue(item, "location"),
      "Study period: " + [entryValue(item, "start_year"), entryValue(item, "graduation_year")].filter(Boolean).join("–"),
      "Grade: " + [entryValue(item, "grade_value"), entryValue(item, "grade_type"), entryValue(item, "grade_scale")].filter(Boolean).join(" "),
      "Relevant coursework: " + entryValue(item, "coursework"),
      "Academic highlights: " + entryValue(item, "honors"),
    ].filter((line) => !line.endsWith(": ")).join("\n")).join("\n\n") || "";
    const experience = profile?.work_experience.map((item) => Object.values(item).filter(Boolean).join(" · ")).join("\n") || "";
    const projects = profile?.projects.map((item, index) => [
      "Project " + (index + 1) + ": " + entryValue(item, "name"),
      "Role: " + entryValue(item, "role"),
      "Summary: " + entryValue(item, "description"),
      "Technologies: " + entryValue(item, "technologies"),
      "Contributions: " + entryValue(item, "responsibilities"),
      "Impact: " + entryValue(item, "impact"),
      "Dates: " + [entryValue(item, "start_date"), entryValue(item, "end_date")].filter(Boolean).join(" – "),
      "Project URL: " + entryValue(item, "project_url"),
      "GitHub: " + entryValue(item, "github_url"),
    ].filter((line) => !line.endsWith(": ")).join("\n")).join("\n\n") || "";
    const packet = [
      "CANDIDATE DETAILS",
      "Name: " + (profile?.full_name || ""),
      "Email: " + (profile?.email || user?.email || ""),
      "Phone: " + (profile?.phone || ""),
      "Location: " + (profile?.location || ""),
      "Experience (years): " + (profile?.total_experience_years ?? ""),
      "Skills: " + (profile?.skills || []).join(", "),
      "GitHub: " + (profile?.github_url || ""),
      "LinkedIn: " + (profile?.linkedin_url || ""),
      "EDUCATION",
      education,
      "WORK EXPERIENCE",
      experience,
      "PROJECTS",
      projects,
    ].join("\n");
    try {
      const copying = navigator.clipboard.writeText(packet);
      const existing = applications.some((item) => item.job_id === jobId);
      const tracking = existing ? Promise.resolve() : api.createApplication(jobId, "Shortlisted");
      await Promise.all([copying, tracking]);
      applyWindow.location.href = job.source_url;
      await refresh();
      setNotice("Application details copied and the job page opened. Review all answers and submit on the employer's site; NustMail does not bypass employer forms or assessments.");
    } catch (e) {
      applyWindow.close();
      setError(e instanceof Error ? e.message : "Could not prepare this application.");
    }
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

  const matchStatusByJob = new Map(matches.map((item) => [item.job.id, item.match.status]));
  const rejectedCount = jobs.filter((job) => matchStatusByJob.get(job.id) === "rejected").length;
  const visibleJobs = jobs.filter((job) => {
    const q = search.toLowerCase();
    const textMatches = !q || (job.title + " " + job.company_name + " " + job.location).toLowerCase().includes(q);
    const suitable = showRejected || matchStatusByJob.get(job.id) !== "rejected";
    return textMatches && suitable;
  });
  const titles: Record<Page, string> = {
    Home: "Your job search at a glance.",
    "Find Jobs": "Discover openings that match your profile and preferences.",
    Shortlist: "See the roles that match your preferences.",
    "Auto Apply": "Prepare applications for active, verified matches.",
    Outreach: "Research companies, check contacts and prepare emails.",
    Applications: "Keep track of every opportunity you pursue.",
    Settings: "Update your profile and job preferences.",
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
      <div className="nav-label">MENU</div>
      <nav aria-label="Main navigation">{pages.map((item) => <button key={item} className={"nav-item " + (page === item ? "active" : "")} aria-current={page === item ? "page" : undefined} onClick={() => setPage(item)}>
        <span className="nav-dot">{item === "Home" ? "⌂" : item === "Find Jobs" ? "⌕" : item === "Shortlist" ? "☆" : item === "Outreach" ? "✉" : item === "Applications" ? "▤" : item === "Auto Apply" ? "↗" : "⚙"}</span>{item}
        {item === "Applications" && applications.length > 0 && <span className="nav-count">{applications.length}</span>}
        {item === "Outreach" && drafts.some((d) => d.status === "Draft") && <span className="nav-count">{drafts.filter((d) => d.status === "Draft").length}</span>}
      </button>)}</nav>
      <div className="sidebar-bottom">
        <div className="candidate-mini"><div className="avatar">{profile?.full_name?.split(" ").map((x) => x[0]).join("").slice(0, 2) || "U"}</div><div><b>{profile?.full_name ?? "Candidate"}</b><small>{profile?.location ?? "Loading profile"}</small></div></div>
        <span className="api-state"><i /> Free account</span>
      </div>
    </aside>

    <main className="main-content">
      <header className="topbar"><div className="crumb">{page}</div><div className="top-actions"><span className="today-label">Free private workspace</span><button className="icon-btn" onClick={() => void refresh()} title="Refresh workspace" aria-label="Refresh workspace">↻</button><button className="small-btn" onClick={() => { setApiAccessToken(null); if (auth) void signOut(auth); }}>Sign out</button></div></header>
      <div className="page-wrap">
        <div className="page-heading"><div><div className="eyebrow">NUSTMAIL</div><h1>{page}</h1><p>{titles[page]}</p></div>
          <div className="heading-actions">{page === "Shortlist" && <button className="btn btn-primary" onClick={() => void evaluate()} disabled={busy}>{busy ? "Checking…" : "Refresh matches"}</button>}</div>
        </div>
        {error && <div className="alert alert-error">{error}</div>}
        {notice && <div className="alert alert-success">{notice}</div>}
        {loading ? <div className="panel loading">Loading workspace…</div> : <>
          {page === "Home" && <Overview profile={profile} jobs={jobs} eligible={eligible} unclear={unclear} applications={applications} drafts={drafts} go={setPage} />}
          {page === "Find Jobs" && <section className="stack">
            <div className="panel">
              <div className="panel-head">
                <div><h2>Discover jobs automatically</h2><p>Search free public job sources using your saved roles, location and work-mode preferences.</p></div>
                <button className="btn btn-primary" type="button" onClick={() => void discoverJobs()} disabled={busy}>
                  {busy ? "Searching…" : "Discover Jobs"}
                </button>
              </div>
              <p className="helper-note">No API key, credits or company board IDs required. Results are checked against your profile; missing details go to Needs a closer look, not automatic approval.</p>
              <p className="helper-note">Sources: <a href="https://yubhub.co" target="_blank" rel="noreferrer">Data by YubHub</a> · <a href="https://jobicy.com/jobs-rss-feed" target="_blank" rel="noreferrer">Jobicy</a>. Jobicy public results link to Jobicy listings; check the employer's original posting before applying.</p>
            </div>
            <details className="panel advanced-source-details">
              <summary>Advanced: import a company's career board manually</summary>
              <form className="job-source-form" onSubmit={ingest}>
              <div className="section-intro"><div className="step-number">1</div><div><h2>Add a company's job board</h2><p>Import current openings from supported career pages. You'll need the board ID shown in the company's careers URL.</p></div></div>
              <div className="job-source-fields">
                <label>Career platform<select value={source} onChange={(e) => setSource(e.target.value)}><option value="greenhouse">Greenhouse</option><option value="lever">Lever</option><option value="ashby">Ashby</option></select></label>
                <label>Company board ID<input value={board} onChange={(e) => setBoard(e.target.value)} placeholder="e.g. stripe" required /><small>Usually the short company name from its job-board URL.</small></label>
                <label>Company name<input value={companyLabel} onChange={(e) => setCompanyLabel(e.target.value)} placeholder="Company name" /></label>
              </div>
              <div className="job-source-actions"><button className="btn btn-primary" disabled={busy || !board.trim()}>{busy ? "Importing jobs…" : "Import jobs"}</button><button type="button" className="btn btn-secondary" disabled={busy || !board.trim()} onClick={() => void registerBoard()}>Save board for later</button></div>
              <p className="helper-note">Use this only when you already know the company's Greenhouse, Lever or Ashby board ID.</p>
              </form>
            </details>
            <div className="panel source-board-panel">
              <div className="panel-head"><div><h2>Your manually saved job boards</h2><p>{sourceBoards.length} boards saved</p></div><button className="btn btn-secondary" disabled={busy || !sourceBoards.some((item) => item.enabled)} onClick={() => void refreshBoards()}>{busy ? "Refreshing…" : "Refresh all"}</button></div>
              {sourceBoards.length ? <div className="source-board-list">{sourceBoards.map((item) => <div className="source-board-row" key={item.id}>
                <div><b>{item.company_name}</b><span>{item.kind} · {item.board_key} · {item.last_fetched_at ? "Last checked " + new Date(item.last_fetched_at).toLocaleString() : "Not checked yet"}</span></div>
                <div className="source-board-actions"><Status value={item.enabled ? "Enabled" : "Paused"} /><button className="small-btn" disabled={busy} onClick={() => void toggleBoard(item.id, !item.enabled)}>{item.enabled ? "Pause" : "Enable"}</button><button className="small-btn" disabled={busy} onClick={() => void removeBoard(item.id)}>Remove</button></div>
              </div>)}</div> : <Empty title="No manual boards saved" detail="Automatic discovery does not require you to add any company boards." />}
            </div>
            <div className="panel table-panel"><div className="panel-head"><div><h2>Relevant jobs</h2><p>{visibleJobs.length} relevant listings shown · {rejectedCount} rejected listings hidden by default.</p></div><div className="heading-actions"><label className="check-setting"><input type="checkbox" checked={showRejected} onChange={(e) => setShowRejected(e.target.checked)} /> Include rejected</label><input className="search-input" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search jobs or companies…" aria-label="Search jobs or companies" /></div></div><JobTable jobs={visibleJobs} matches={matches} applications={applications} onApply={apply} /></div>
          </section>}
          {page === "Auto Apply" && <AutoApplyPage rows={eligible} applications={applications} onPrepare={(id) => void prepareAutoApply(id)} />}
          {page === "Shortlist" && <section className="stack">
            <div className="split-head"><div><h2>Good matches</h2><p>These listings pass the filters you have confirmed.</p></div><span className="count-pill">{eligible.length} matches</span></div>
            <MatchList rows={eligible} applications={applications} onShortlist={shortlist} />
            <div className="split-head"><div><h2>Needs a closer look</h2><p>Some job details are missing. Check the original listing before deciding.</p></div><span className="count-pill muted">{unclear.length} to review</span></div>
            <MatchList rows={unclear} applications={applications} onShortlist={shortlist} />
            {!jobs.length && <div className="panel"><Empty title="Discover jobs to build your shortlist" detail="Run Discover Jobs to search public sources and evaluate openings against your profile." action={() => setPage("Find Jobs")} /></div>}
          </section>}
          {page === "Outreach" && <OutreachHub
            researchRecords={research} contacts={contacts} jobs={jobs} drafts={drafts}
            gmailConnected={Boolean(gmail?.connected_accounts.length)}
            onResearchCreated={async (data) => { await api.createResearch(data); await refresh(); setNotice("Company notes saved."); }}
            onContactCreated={async (data) => { await api.createContact(data); await refresh(); setNotice("Contact saved. Verify the public source before use."); }}
            onVerify={async (id, verified) => { await api.verifyContact(id, verified); await refresh(); }}
            onGenerate={async (jobId, contactId) => { await api.generateDraft(jobId, contactId); await refresh(); setNotice("Email draft created. Review it before approval."); }}
            onSave={async (id, subject, body) => { await api.updateDraft(id, subject, body); await refresh(); setNotice("Draft updated."); }}
            onApprove={async (id) => { await api.approveDraft(id); await refresh(); setNotice("Draft approved. It has not been sent."); }}
            onUpload={uploadResume} onSend={sendDraft}
          />}
          {page === "Applications" && <div className="panel table-panel"><div className="panel-head"><div><h2>Your applications</h2><p>{activeApplications.length} active opportunities · update a status as things move forward.</p></div></div><ApplicationTable applications={applications} onStatus={updateStatus} /></div>}
          {page === "Settings" && profile && <section className="stack">
            <ProfileSettings profile={profile} onSave={async (values) => {
              setBusy(true); setError(""); setNotice("");
              try {
                const p = await api.updateProfile(values);
                setProfile(p);
                const result = await api.evaluateAll();
                await refresh();
                setNotice("Profile saved. Refreshed your matches across " + result.evaluated + " listings.");
              } catch (e) { setError(e instanceof Error ? e.message : "Profile update failed."); }
              finally { setBusy(false); }
            }} busy={busy} />
            <details className="account-details"><summary>Account, email connection and free usage</summary>
              {usage && <UsageSettings usage={usage} />}
              <GmailSettings gmail={gmail} busy={busy} onConnect={connectGmail} onSync={syncReplies} onDisconnect={disconnectGmail} />
              <AccountSettings email={user.email ?? ""} onDeleted={() => { setApiAccessToken(null); if (auth) void signOut(auth); }} />
            </details>
          </section>}
        </>}
        <footer>NustMail · Public job listings · You approve every email before it is sent</footer>
      </div>
    </main>
  </div>;
}

function AutoApplyPage({ rows, applications, onPrepare }: {
  rows: MatchRow[]; applications: Application[]; onPrepare: (id: number) => void;
}) {
  const alreadyApplied = new Set(applications.filter((item) => ["Applied", "Rejected", "Closed"].includes(item.status)).map((item) => item.job_id));
  const ready = rows.filter(({ job }) => job.active && Boolean(job.last_verified_at) && !alreadyApplied.has(job.id));
  return <section className="stack">
    <div className="panel">
      <div className="panel-head"><div><h2>Auto Apply assistant</h2><p>{ready.length} active, verified jobs currently meet your saved eligibility filters.</p></div><span className="count-pill">{ready.length} ready</span></div>
      <p className="helper-note">Prepare & open copies your saved profile answers, tracks the role, and opens its source application page. You must review the information, attach your resume, answer employer questions and submit yourself. External job sites do not provide one common free application API, so NustMail will not pretend a form was submitted.</p>
    </div>
    {ready.length ? <div className="match-grid">{ready.map(({ job, match }) => <article className="match-card" key={job.id}>
      <div className="match-top"><div className="company-avatar large">{job.company_name.slice(0, 1).toUpperCase()}</div><div className="match-score">{match.score}<small>/100</small></div></div>
      <h3>{job.title}</h3><p className="company-line">{job.company_name} · {job.remote ? "Remote" : job.location}</p>
      <div className="tag-row">{job.required_skills.slice(0, 4).map((skill) => <span className="tag" key={skill}>{skill}</span>)}</div>
      <div className="reason-list">{match.reasons.slice(0, 2).map((reason) => <span key={reason}>• {reason}</span>)}</div>
      <div className="match-actions"><span><small className="cell-sub">Verified {new Date(job.last_verified_at!).toLocaleDateString()}</small><a href={job.source_url} target="_blank" rel="noreferrer">View listing ↗</a></span><button className="small-btn" onClick={() => onPrepare(job.id)}>Prepare & open</button></div>
    </article>)}</div> : <div className="panel"><Empty title="No verified jobs ready to apply" detail="Discover fresh jobs or refresh matches. Only active jobs that pass every confirmed profile filter appear here." /></div>}
  </section>;
}

function Overview({ profile, jobs, eligible, unclear, applications, drafts, go }: { profile: Profile | null; jobs: Job[]; eligible: MatchRow[]; unclear: MatchRow[]; applications: Application[]; drafts: EmailDraft[]; go: (p: Page) => void }) {
  const interviews = applications.filter((a) => a.status === "Interview").length;
  const followups = applications.filter((a) => a.status === "Follow-up Due").length;
  const awaitingApproval = drafts.filter((d) => d.status === "Draft").length;
  const profileReady = Boolean(profile?.full_name && profile.location && profile.skills.length && profile.education.length);
  const discoveryDone = jobs.length > 0;
  const matchesReady = eligible.length + unclear.length > 0;
  const steps = [
    { title: "Complete your profile", detail: "Add your skills, education and projects.", done: profileReady, page: "Settings" as Page, action: "Edit profile" },
    { title: "Discover jobs", detail: "Search public job sources using your preferences.", done: discoveryDone, page: "Find Jobs" as Page, action: "Discover jobs" },
    { title: "Review your matches", detail: "Check which openings fit your preferences.", done: matchesReady, page: "Shortlist" as Page, action: "View matches" },
  ];
  const nextStep = steps.find((step) => !step.done);
  const stats = [
    { label: "Jobs found", value: jobs.length, tone: "blue" },
    { label: "Good matches", value: eligible.length, tone: "green" },
    { label: "Applications", value: applications.length, tone: "violet" },
    { label: "Emails to review", value: awaitingApproval, tone: "amber" },
  ];
  return <div className="stack">
    <section className="welcome-strip welcome-simple">
      <div><div className="eyebrow light">YOUR JOB SEARCH, MADE SIMPLE</div><h2>One clear next step at a time.</h2><p>Find relevant openings, decide which ones matter, and prepare thoughtful applications.</p></div>
      <button className="btn btn-light" onClick={() => go(nextStep?.page || "Shortlist")}>{nextStep?.action || "View matches"} →</button>
    </section>
    <div className="stat-grid">{stats.map((stat) => <div className="stat-card" key={stat.label}><div className={"stat-icon " + stat.tone}>◈</div><div className="stat-label">{stat.label}</div><div className="stat-value">{stat.value}</div></div>)}</div>
    <div className="panel setup-panel">
      <div className="panel-head"><div><h2>Get started</h2><p>Three small steps to set up your job search.</p></div><span className="count-pill">{steps.filter((step) => step.done).length}/3 done</span></div>
      <div className="setup-steps">{steps.map((step, index) => <button type="button" key={step.title} className={"setup-step " + (step.done ? "done" : "")} onClick={() => go(step.page)}>
        <span className="setup-check">{step.done ? "✓" : index + 1}</span><span className="setup-copy"><b>{step.title}</b><small>{step.detail}</small></span><span className="setup-arrow">{step.done ? "Done" : "Open"} →</span>
      </button>)}</div>
    </div>
    <div className="two-col">
      <div className="panel"><div className="panel-head"><div><h2>Best matches so far</h2><p>Based on your profile and job preferences.</p></div><button className="text-btn" onClick={() => go("Shortlist")}>View all →</button></div>
        {eligible.length ? <div className="compact-list">{eligible.slice(0, 4).map(({ job, match }) => <div className="compact-row" key={job.id}><div className="company-avatar">{job.company_name.slice(0, 1).toUpperCase()}</div><div className="compact-main"><b>{job.title}</b><span>{job.company_name} · {job.location}</span></div><strong className="score">{match.score}%</strong></div>)}</div> : <Empty title="No matches yet" detail="Add a job board and refresh your shortlist to see suitable roles." action={() => go("Find Jobs")} />}
      </div>
      <div className="panel"><div className="panel-head"><div><h2>Your activity</h2><p>A quick look at your progress.</p></div></div><div className="pipeline-stat"><div><span>Interviews</span><b>{interviews}</b></div><div><span>Follow-ups due</span><b>{followups}</b></div><div><span>Need more details</span><b>{unclear.length}</b></div></div><button className="btn btn-secondary full-btn" onClick={() => go("Applications")}>Open applications</button></div>
    </div>
    <p className="simple-note">NustMail suggests opportunities; you decide what to pursue. Every email must be reviewed and approved before sending.</p>
  </div>;
}

function JobTable({ jobs, matches, applications, onApply }: { jobs: Job[]; matches: MatchRow[]; applications: Application[]; onApply: (id: number) => void }) {
  const matchMap = new Map(matches.map((m) => [m.job.id, m.match]));
  const applied = new Set(applications.map((a) => a.job_id));
  return jobs.length ? <div className="table-scroll"><table><thead><tr><th>ROLE / COMPANY</th><th>LOCATION</th><th>COMPENSATION</th><th>FIT</th><th>SOURCE</th><th /></tr></thead><tbody>{jobs.map((job) => {
    const match = matchMap.get(job.id);
    const attribution = job.source_kind === "yubhub" ? "Data by YubHub" : job.source_kind === "jobicy" ? "Jobicy" : "";
    const sourceLabel = job.source_kind === "jobicy" ? "View Jobicy listing ↗" : "Open listing ↗";
    return <tr key={job.id}><td><b>{job.title}</b><span className="cell-sub">{job.company_name}</span></td><td>{job.remote ? "Remote" : job.location}</td><td>{money(job.stipend_monthly_inr ?? job.salary_min_monthly_inr)}</td><td>{match ? <><b>{match.score}%</b><span className="cell-sub"><Status value={match.status} /></span></> : <span className="cell-sub">Not evaluated</span>}</td><td><a href={job.source_url} target="_blank" rel="noreferrer">{sourceLabel}</a>{attribution && <span className="cell-sub">{attribution} · <a href={job.source_kind === "yubhub" ? "https://yubhub.co" : "https://jobicy.com"} target="_blank" rel="noreferrer">source</a></span>}</td><td>{applied.has(job.id) ? <span className="cell-sub">Tracked</span> : <button className="small-btn" onClick={() => onApply(job.id)}>Track</button>}</td></tr>;
  })}</tbody></table></div> : <Empty title="No jobs found" detail="Use Discover Jobs to search free public job sources." />;
}

function MatchList({ rows, applications, onShortlist }: { rows: MatchRow[]; applications: Application[]; onShortlist: (id: number, status: "Shortlisted" | "Under Review") => void }) {
  const tracked = new Set(applications.map((a) => a.job_id));
  return rows.length ? <div className="match-grid">{rows.map(({ job, match }) => <article className="match-card" key={job.id}>
    <div className="match-top"><div className="company-avatar large">{job.company_name.slice(0, 1).toUpperCase()}</div><div className="match-score">{match.score}<small>/100</small></div></div>
    <h3>{job.title}</h3><p className="company-line">{job.company_name} · {job.location}</p>
    <div className="tag-row">{job.required_skills.slice(0, 4).map((s) => <span className="tag" key={s}>{s}</span>)}</div>
    <div className="reason-list">{match.reasons.slice(0, 3).map((r) => <span key={r}>• {r}</span>)}</div>
    <div className="match-actions"><span><a href={job.source_url} target="_blank" rel="noreferrer">{job.source_kind === "jobicy" ? "View Jobicy listing ↗" : "View source ↗"}</a>{job.source_kind === "yubhub" && <small className="cell-sub">Data by <a href="https://yubhub.co" target="_blank" rel="noreferrer">YubHub</a></small>}{job.source_kind === "jobicy" && <small className="cell-sub">Source: <a href="https://jobicy.com" target="_blank" rel="noreferrer">Jobicy</a></small>}</span>{tracked.has(job.id) ? <Status value="Tracked" /> : <button className="small-btn" onClick={() => onShortlist(job.id, match.status === "eligible" ? "Shortlisted" : "Under Review")}>{match.status === "eligible" ? "Shortlist" : "Review later"}</button>}</div>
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
      const initiativesParsed = initiatives.split(/\r?\n/).map((line) => line.trim()).filter(Boolean).map((summary) => ({ summary }));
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
        <label className="span-two">Recent company updates (optional)<textarea rows={2} value={initiatives} onChange={(e) => setInitiatives(e.target.value)} placeholder={"One public product or engineering update per line"} /><small>Only include facts you can point to in the source links below.</small></label>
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

function OutreachHub({ researchRecords, contacts, jobs, drafts, gmailConnected, onResearchCreated, onContactCreated, onVerify, onGenerate, onSave, onApprove, onUpload, onSend }: {
  researchRecords: Research[]; contacts: Contact[]; jobs: Job[]; drafts: EmailDraft[]; gmailConnected: boolean;
  onResearchCreated: (data: Omit<Research, "id" | "created_at">) => Promise<void>;
  onContactCreated: (data: Omit<Contact, "id" | "verified" | "created_at">) => Promise<void>;
  onVerify: (id: number, verified: boolean) => Promise<void>;
  onGenerate: (jobId: number, contactId: number | null) => Promise<void>;
  onSave: (id: number, subject: string, body: string) => Promise<void>;
  onApprove: (id: number) => Promise<void>;
  onUpload: (id: number, file: File) => Promise<void>;
  onSend: (id: number) => Promise<void>;
}) {
  const [tab, setTab] = useState<"Research" | "Contacts" | "Emails">("Research");
  return <div className="stack">
    <div className="outreach-intro"><b>Prepare a thoughtful application</b><span>Save company information, verify a hiring contact, then create and review your email. Sending always needs your approval.</span></div>
    <div className="hub-tabs" role="tablist" aria-label="Outreach steps">
      {(["Research", "Contacts", "Emails"] as const).map((item, index) => <button type="button" role="tab" aria-selected={tab === item} className={tab === item ? "active" : ""} key={item} onClick={() => setTab(item)}><span>{index + 1}</span>{item}</button>)}
    </div>
    {tab === "Research" && <ResearchPage records={researchRecords} onCreated={onResearchCreated} />}
    {tab === "Contacts" && <ContactsPage contacts={contacts} onCreated={onContactCreated} onVerify={onVerify} />}
    {tab === "Emails" && <DraftsPage jobs={jobs} contacts={contacts} drafts={drafts} gmailConnected={gmailConnected} onGenerate={onGenerate} onSave={onSave} onApprove={onApprove} onUpload={onUpload} onSend={onSend} />}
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

type ProfileEntry = Record<string, unknown>;

function entryText(entry: ProfileEntry, key: string, aliases: string[] = []) {
  const found = [key, ...aliases].map((name) => entry[name]).find((value) => value != null && value !== "");
  return Array.isArray(found) ? found.join(", ") : String(found ?? "");
}

function normalizeEducationEntry(entry: ProfileEntry): ProfileEntry {
  return {
    ...entry,
    degree: entryText(entry, "degree", ["qualification"]),
    field: entryText(entry, "field", ["specialization", "course"]),
    institution: entryText(entry, "institution", ["college", "university"]),
    location: entryText(entry, "location"),
    start_year: entryText(entry, "start_year", ["from_year"]),
    graduation_year: entryText(entry, "graduation_year", ["year", "passing_year"]),
    grade_type: entryText(entry, "grade_type"),
    grade_value: entryText(entry, "grade_value", ["marks", "cgpa", "percentage"]),
    grade_scale: entryText(entry, "grade_scale"),
    coursework: entryText(entry, "coursework", ["relevant_coursework"]),
    honors: entryText(entry, "honors", ["achievements"]),
  };
}

function normalizeProjectEntry(entry: ProfileEntry): ProfileEntry {
  return {
    ...entry,
    name: entryText(entry, "name", ["title", "project_name"]),
    role: entryText(entry, "role", ["your_role"]),
    description: entryText(entry, "description", ["summary"]),
    technologies: entryText(entry, "technologies", ["tech_stack", "technology_stack"]),
    responsibilities: entryText(entry, "responsibilities", ["contributions", "key_contributions"]),
    impact: entryText(entry, "impact", ["result", "outcome"]),
    start_date: entryText(entry, "start_date"),
    end_date: entryText(entry, "end_date"),
    project_url: entryText(entry, "project_url", ["url"]),
    github_url: entryText(entry, "github_url", ["repository_url"]),
  };
}

function hasEntryContent(entry: ProfileEntry) {
  return Object.values(entry).some((value) =>
    Array.isArray(value) ? value.length > 0 : String(value ?? "").trim().length > 0
  );
}

function RequiredMark() {
  return <span className="required-marker" aria-label="required">*</span>;
}

function ProfileSettings({ profile, onSave, busy }: { profile: Profile; onSave: (v: Partial<Profile>) => Promise<void>; busy: boolean }) {
  const prefs = profile.preferences || {};
  const field = (record: Record<string, unknown>, keys: string[]) => {
    const key = keys.find((item) => record[item] != null && record[item] !== "");
    const value = key ? record[key] : "";
    return Array.isArray(value) ? value.join(", ") : String(value);
  };
  const lines = (items: Array<Record<string, unknown>>, fields: string[][]) => items.map((item) => fields.map((keys) => field(item, keys)).join(" | ").replace(/\s+\|\s*$/, "")).filter(Boolean).join("\n");
  const [name, setName] = useState(profile.full_name);
  const [email, setEmail] = useState(profile.email);
  const [phone, setPhone] = useState(profile.phone || "");
  const [location, setLocation] = useState(profile.location);
  const [availability, setAvailability] = useState(profile.availability);
  const [experience, setExperience] = useState(profile.total_experience_years == null ? "" : String(profile.total_experience_years));
  const [skills, setSkills] = useState(profile.skills.join(", "));
  const [github, setGithub] = useState(profile.github_url);
  const [linkedin, setLinkedin] = useState(profile.linkedin_url);
  const [educationEntries, setEducationEntries] = useState<ProfileEntry[]>(
    (profile.education || []).map(normalizeEducationEntry)
  );
  const [work, setWork] = useState(lines(profile.work_experience || [], [["title", "role"], ["company", "employer"], ["dates", "duration"], ["description"], ["technologies", "tech_stack"]]));
  const [projectEntries, setProjectEntries] = useState<ProfileEntry[]>(
    (profile.projects || []).map(normalizeProjectEntry)
  );
  const [mode, setMode] = useState(String(prefs.search_mode || "assisted"));
  const [roles, setRoles] = useState(Array.isArray(prefs.preferred_roles) ? (prefs.preferred_roles as string[]).join(", ") : "");
  const [locations, setLocations] = useState(Array.isArray(prefs.preferred_locations) ? (prefs.preferred_locations as string[]).join(", ") : "");
  const [workModes, setWorkModes] = useState<string[]>(Array.isArray(prefs.work_modes) ? (prefs.work_modes as string[]) : ["onsite", "hybrid", "remote"]);
  const minimum = (prefs.minimum_monthly_inr && typeof prefs.minimum_monthly_inr === "object" ? prefs.minimum_monthly_inr : {}) as Record<string, number>;
  const [puneMinimum, setPuneMinimum] = useState(String(minimum.Pune ?? minimum.default ?? 0));
  const [otherMinimum, setOtherMinimum] = useState(String(minimum.other ?? minimum.default ?? 0));
  const [maxAge, setMaxAge] = useState(String(prefs.max_posting_age_days ?? 14));
  const [excluded, setExcluded] = useState(Array.isArray(prefs.excluded_companies) ? (prefs.excluded_companies as string[]).join(", ") : "");
  const [previouslyApplied, setPreviouslyApplied] = useState(Array.isArray(prefs.previously_applied_companies) ? (prefs.previously_applied_companies as string[]).join(", ") : "");
  const [maxBondMonths, setMaxBondMonths] = useState(String(prefs.max_bond_months ?? 12));
  const [maxBondPenalty, setMaxBondPenalty] = useState(String(prefs.max_bond_penalty_inr ?? 99999));
  const [allowUndisclosedComp, setAllowUndisclosedComp] = useState(Boolean(prefs.allow_undisclosed_compensation));
  const [allowUndisclosedBond, setAllowUndisclosedBond] = useState(Boolean(prefs.allow_undisclosed_bond));
  const [relocationOpen, setRelocationOpen] = useState(Boolean(prefs.relocation_open));
  const [resumeProfiles, setResumeProfiles] = useState(
    Array.isArray(prefs.resume_profiles) ? (prefs.resume_profiles as Array<Record<string, unknown>>).map((item) =>
      String(item.label || "") + " | " + (Array.isArray(item.keywords) ? item.keywords.join(", ") : "")
    ).join("\n") : ""
  );
  const [formError, setFormError] = useState("");
  const split = (value: string) => value.split(",").map((item) => item.trim()).filter(Boolean);
  const parseRows = (value: string, fields: string[], old: Array<Record<string, unknown>>, arrayFields: string[] = []) =>
    value.split(/\r?\n/).map((line) => line.trim()).filter(Boolean).map((line, index) => {
      const parts = line.split("|").map((item) => item.trim());
      const next: Record<string, unknown> = { ...(old[index] || {}) };
      fields.forEach((key, position) => {
        if (parts[position]) next[key] = arrayFields.includes(key) ? split(parts[position]) : parts[position];
      });
      return next;
    });
  const updateEntry = (
    setter: Dispatch<SetStateAction<ProfileEntry[]>>,
    index: number,
    key: string,
    value: string,
  ) => setter((current) => current.map((entry, i) => i === index ? { ...entry, [key]: value } : entry));
  const addEntry = (
    setter: React.Dispatch<React.SetStateAction<ProfileEntry[]>>,
    entry: ProfileEntry,
  ) => setter((current) => [...current, entry]);
  const removeEntry = (
    setter: React.Dispatch<React.SetStateAction<ProfileEntry[]>>,
    index: number,
  ) => setter((current) => current.filter((_, i) => i !== index));
  const toggleWorkMode = (value: string) => setWorkModes((current) =>
    current.includes(value) ? current.filter((item) => item !== value) : [...current, value]
  );
  const submit = (event: FormEvent) => {
    event.preventDefault(); setFormError("");
    if ([puneMinimum, otherMinimum, maxAge, maxBondMonths, maxBondPenalty].some((value) => !Number.isFinite(Number(value)) || Number(value) < 0) ||
        (experience.trim() && (!Number.isFinite(Number(experience)) || Number(experience) < 0))) {
      setFormError("Please enter valid, non-negative numbers for experience, salary and other limits.");
      return;
    }
    if (!workModes.length) {
      setFormError("Choose at least one work arrangement.");
      return;
    }
    const incompleteEducation = educationEntries.find((entry) =>
      hasEntryContent(entry) && ["degree", "field", "institution", "graduation_year"].some((key) => !String(entry[key] ?? "").trim())
    );
    if (incompleteEducation) {
      setFormError("Complete the required qualification, field of study, institution and passing year for each education entry.");
      return;
    }
    const incompleteProject = projectEntries.find((entry) =>
      hasEntryContent(entry) && ["name", "description", "technologies"].some((key) => !String(entry[key] ?? "").trim())
    );
    if (incompleteProject) {
      setFormError("Complete the required project name, description and technology stack for each project.");
      return;
    }
    if (educationEntries.some((entry) => String(entry.grade_value ?? "").trim() && !String(entry.grade_type ?? "").trim())) {
      setFormError("Choose the grade type for each education mark you enter.");
      return;
    }
    const resumeRules = resumeProfiles.split(/\r?\n/).map((line) => line.trim()).filter(Boolean).map((line) => {
      const [label, keywords = ""] = line.split("|").map((item) => item.trim());
      return { label, keywords: split(keywords) };
    });
    const nextPreferences = {
      ...prefs,
      search_mode: mode,
      preferred_roles: split(roles),
      preferred_locations: split(locations),
      work_modes: workModes,
      minimum_monthly_inr: { Pune: Number(puneMinimum), other: Number(otherMinimum) },
      max_posting_age_days: Number(maxAge),
      excluded_companies: split(excluded),
      previously_applied_companies: split(previouslyApplied),
      max_bond_months: Number(maxBondMonths),
      max_bond_penalty_inr: Number(maxBondPenalty),
      allow_undisclosed_compensation: allowUndisclosedComp,
      allow_undisclosed_bond: allowUndisclosedBond,
      relocation_open: relocationOpen,
      resume_profiles: resumeRules,
    };
    void onSave({
      full_name: name, email, phone, location, availability,
      total_experience_years: experience.trim() ? Number(experience) : null,
      skills: split(skills), github_url: github, linkedin_url: linkedin,
      education: educationEntries.filter(hasEntryContent).map((entry) => ({
        ...entry,
        degree: String(entry.degree).trim(),
        field: String(entry.field).trim(),
        institution: String(entry.institution).trim(),
        graduation_year: String(entry.graduation_year).trim(),
        grade_value: String(entry.grade_value ?? "").trim(),
        grade_type: String(entry.grade_type ?? "").trim(),
      })),
      work_experience: parseRows(work, ["title", "company", "dates", "description", "technologies"], profile.work_experience || [], ["technologies"]),
      projects: projectEntries.filter(hasEntryContent).map((entry) => ({
        ...entry,
        name: String(entry.name).trim(),
        description: String(entry.description).trim(),
        technologies: String(entry.technologies).split(",").map((item) => item.trim()).filter(Boolean),
        role: String(entry.role ?? "").trim(),
        responsibilities: String(entry.responsibilities ?? "").trim(),
        impact: String(entry.impact ?? "").trim(),
        start_date: String(entry.start_date ?? "").trim(),
        end_date: String(entry.end_date ?? "").trim(),
        project_url: String(entry.project_url ?? "").trim(),
        github_url: String(entry.github_url ?? "").trim(),
      })),
      preferences: nextPreferences,
    });
  };
  return <form className="simple-settings" onSubmit={submit}>
    <section className="panel settings-card">
      <div className="panel-head"><div><h2>Your details</h2><p>These details help NustMail understand which jobs suit you and personalise your emails.</p></div></div>
      <div className="form-grid">
        <label>Full name<input value={name} onChange={(e) => setName(e.target.value)} required placeholder="Your name" /></label>
        <label>Email address<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder="you@example.com" /></label>
        <label>Phone number<input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="Optional" /></label>
        <label>Current city<input value={location} onChange={(e) => setLocation(e.target.value)} required placeholder="City, country" /></label>
        <label>When can you join?<input value={availability} onChange={(e) => setAvailability(e.target.value)} placeholder="Immediately, 30 days, etc." /></label>
        <label>Years of experience<input type="number" min="0" max="60" step="0.1" value={experience} onChange={(e) => setExperience(e.target.value)} placeholder="Leave blank if unsure" /></label>
        <label className="span-two">Skills<input value={skills} onChange={(e) => setSkills(e.target.value)} placeholder="Python, Go, PostgreSQL…" /><small>Separate skills with commas.</small></label>
        <label>GitHub profile<input type="url" value={github} onChange={(e) => setGithub(e.target.value)} placeholder="https://github.com/…" /></label>
        <label>LinkedIn profile<input type="url" value={linkedin} onChange={(e) => setLinkedin(e.target.value)} placeholder="https://linkedin.com/in/…" /></label>
      </div>
    </section>
    <section className="panel settings-card">
      <div className="panel-head"><div><h2>Education, experience and projects</h2><p>Add one entry per line. You don't need to write code or JSON.</p></div></div>
      <p className="required-legend"><span aria-hidden="true">*</span> Required when you add an entry. Academic marks are optional.</p>
      <div className="entry-section">
        <div className="entry-section-head">
          <div><h3>Education</h3><p>Add each degree, diploma or certification separately.</p></div>
          <button type="button" className="btn btn-secondary" onClick={() => addEntry(setEducationEntries, {
            degree: "", field: "", institution: "", location: "", start_year: "", graduation_year: "",
            grade_type: "", grade_value: "", grade_scale: "", coursework: "", honors: "",
          })}>+ Add education</button>
        </div>
        {educationEntries.length ? educationEntries.map((entry, index) => <article className="profile-entry-card" key={index}>
          <div className="profile-entry-head"><b>Education {index + 1}</b><button type="button" className="entry-remove" onClick={() => removeEntry(setEducationEntries, index)}>Remove</button></div>
          <div className="form-grid">
            <label>Degree / qualification <RequiredMark /><input required value={String(entry.degree ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "degree", e.target.value)} placeholder="M.Sc. Computer Science" /></label>
            <label>Field of study / specialization <RequiredMark /><input required value={String(entry.field ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "field", e.target.value)} placeholder="Computer Science" /></label>
            <label className="span-two">College / university / institution <RequiredMark /><input required value={String(entry.institution ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "institution", e.target.value)} placeholder="Savitribai Phule Pune University" /></label>
            <label>Institution location<input value={String(entry.location ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "location", e.target.value)} placeholder="Pune, Maharashtra" /></label>
            <label>Start year<input type="number" min="1950" max="2100" value={String(entry.start_year ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "start_year", e.target.value)} placeholder="2024" /></label>
            <label>Year of passing / expected <RequiredMark /><input type="number" min="1950" max="2100" required value={String(entry.graduation_year ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "graduation_year", e.target.value)} placeholder="2026" /></label>
            <label>Grade type<select value={String(entry.grade_type ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "grade_type", e.target.value)}><option value="">Select if entering marks</option><option value="CGPA">CGPA</option><option value="Percentage">Percentage</option><option value="Marks">Marks obtained</option><option value="GPA">GPA</option><option value="Grade">Letter grade</option></select></label>
            <label>Grade / marks<input value={String(entry.grade_value ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "grade_value", e.target.value)} placeholder="7.93, 82%, 785/1000, Distinction" /></label>
            <label>Scale / maximum marks<input value={String(entry.grade_scale ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "grade_scale", e.target.value)} placeholder="Out of 10, out of 1000" /></label>
            <label className="span-two">Relevant subjects / coursework<textarea rows={2} value={String(entry.coursework ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "coursework", e.target.value)} placeholder="Data Structures, Operating Systems, Database Management…" /></label>
            <label className="span-two">Honours, achievements or academic highlights<textarea rows={2} value={String(entry.honors ?? "")} onChange={(e) => updateEntry(setEducationEntries, index, "honors", e.target.value)} placeholder="Rank, scholarship, distinction or relevant achievement" /></label>
          </div>
        </article>) : <div className="entry-empty">No education entries yet. Select “Add education” to enter your qualifications.</div>}
      </div>
      <div className="form-grid experience-entry-field">
        <label className="span-two">Work experience<textarea rows={3} value={work} onChange={(e) => setWork(e.target.value)} placeholder={"Backend Developer Intern | Company | 2025 | Built APIs | Python, PostgreSQL"} /><small>One entry per line: job title | company | dates | what you did | technologies</small></label>
      </div>
      <div className="entry-section">
        <div className="entry-section-head">
          <div><h3>Projects</h3><p>Describe what you built, your contribution, the stack and measurable outcomes.</p></div>
          <button type="button" className="btn btn-secondary" onClick={() => addEntry(setProjectEntries, {
            name: "", role: "", description: "", technologies: "", responsibilities: "", impact: "",
            start_date: "", end_date: "", project_url: "", github_url: "",
          })}>+ Add project</button>
        </div>
        {projectEntries.length ? projectEntries.map((entry, index) => <article className="profile-entry-card" key={index}>
          <div className="profile-entry-head"><b>Project {index + 1}</b><button type="button" className="entry-remove" onClick={() => removeEntry(setProjectEntries, index)}>Remove</button></div>
          <div className="form-grid">
            <label>Project name <RequiredMark /><input required value={String(entry.name ?? "")} onChange={(e) => updateEntry(setProjectEntries, index, "name", e.target.value)} placeholder="Remote KV Cache Vault" /></label>
            <label>Your role<input value={String(entry.role ?? "")} onChange={(e) => updateEntry(setProjectEntries, index, "role", e.target.value)} placeholder="Backend developer / Individual project" /></label>
            <label className="span-two">Project summary <RequiredMark /><textarea required rows={3} value={String(entry.description ?? "")} onChange={(e) => updateEntry(setProjectEntries, index, "description", e.target.value)} placeholder="What problem does it solve? Who is it for? How does it work?" /></label>
            <label className="span-two">Technologies / tools used <RequiredMark /><input required value={String(entry.technologies ?? "")} onChange={(e) => updateEntry(setProjectEntries, index, "technologies", e.target.value)} placeholder="Go, PostgreSQL, Redis, Docker" /><small>Separate technologies with commas.</small></label>
            <label className="span-two">Your contributions / key features<textarea rows={3} value={String(entry.responsibilities ?? "")} onChange={(e) => updateEntry(setProjectEntries, index, "responsibilities", e.target.value)} placeholder="Implemented APIs, concurrency control, authentication, tests…" /></label>
            <label className="span-two">Outcome / impact<textarea rows={2} value={String(entry.impact ?? "")} onChange={(e) => updateEntry(setProjectEntries, index, "impact", e.target.value)} placeholder="Include measurable results where available (for example throughput, latency or users)." /></label>
            <label>Start date<input type="month" value={String(entry.start_date ?? "")} onChange={(e) => updateEntry(setProjectEntries, index, "start_date", e.target.value)} /></label>
            <label>End date<input type="month" value={String(entry.end_date ?? "")} onChange={(e) => updateEntry(setProjectEntries, index, "end_date", e.target.value)} /></label>
            <label>Project / live URL<input type="url" value={String(entry.project_url ?? "")} onChange={(e) => updateEntry(setProjectEntries, index, "project_url", e.target.value)} placeholder="https://…" /></label>
            <label>GitHub repository URL<input type="url" value={String(entry.github_url ?? "")} onChange={(e) => updateEntry(setProjectEntries, index, "github_url", e.target.value)} placeholder="https://github.com/…" /></label>
          </div>
        </article>) : <div className="entry-empty">No projects yet. Add projects to improve job matching and application details.</div>}
      </div>
    </section>
    <section className="panel settings-card">
      <div className="panel-head"><div><h2>What kind of jobs do you want?</h2><p>These preferences are used only for your account.</p></div></div>
      <div className="form-grid">
        <label>Job search style<select value={mode} onChange={(e) => setMode(e.target.value)}><option value="assisted">Show me jobs and let me choose</option><option value="automatic">Automatically shortlist suitable jobs</option></select><small>Automatic mode never sends emails or applies on your behalf.</small></label>
        <label>Roles you're interested in<input value={roles} onChange={(e) => setRoles(e.target.value)} placeholder="Backend Developer, Software Engineer…" /></label>
        <label className="span-two">Preferred cities<input value={locations} onChange={(e) => setLocations(e.target.value)} placeholder="Pune, Mumbai, Bengaluru…" /><small>Separate locations with commas. Leave blank to consider all locations.</small></label>
        <div className="span-two"><span className="setting-label">Work arrangements</span><div className="choice-row">
          {["onsite", "hybrid", "remote"].map((value) => <label className="choice-chip" key={value}><input type="checkbox" checked={workModes.includes(value)} onChange={() => toggleWorkMode(value)} />{value[0].toUpperCase() + value.slice(1)}</label>)}
        </div></div>
        <label>Minimum monthly pay in Pune (₹)<input type="number" min="0" value={puneMinimum} onChange={(e) => setPuneMinimum(e.target.value)} /></label>
        <label>Minimum monthly pay elsewhere (₹)<input type="number" min="0" value={otherMinimum} onChange={(e) => setOtherMinimum(e.target.value)} /></label>
        <label>Only show jobs posted within (days)<input type="number" min="0" value={maxAge} onChange={(e) => setMaxAge(e.target.value)} /><small>Enter 0 to turn off this limit.</small></label>
      </div>
      <details className="advanced-details">
        <summary>More filters (optional)</summary>
        <div className="form-grid advanced-grid">
          <label>Companies to hide<input value={excluded} onChange={(e) => setExcluded(e.target.value)} placeholder="Company A, Company B" /></label>
          <label>Companies you've already applied to<input value={previouslyApplied} onChange={(e) => setPreviouslyApplied(e.target.value)} placeholder="Company A, Company B" /></label>
          <label>Maximum bond length (months)<input type="number" min="0" value={maxBondMonths} onChange={(e) => setMaxBondMonths(e.target.value)} /></label>
          <label>Maximum bond penalty (₹)<input type="number" min="0" value={maxBondPenalty} onChange={(e) => setMaxBondPenalty(e.target.value)} /></label>
          <label className="check-setting"><input type="checkbox" checked={allowUndisclosedComp} onChange={(e) => setAllowUndisclosedComp(e.target.checked)} /> Include jobs that don't disclose pay (review required).</label>
          <label className="check-setting"><input type="checkbox" checked={allowUndisclosedBond} onChange={(e) => setAllowUndisclosedBond(e.target.checked)} /> Include jobs with undisclosed bond terms (review required).</label>
          <label className="check-setting span-two"><input type="checkbox" checked={relocationOpen} onChange={(e) => setRelocationOpen(e.target.checked)} /> I'm open to relocating for a role.</label>
          <label className="span-two">Resume matching rules<textarea rows={3} value={resumeProfiles} onChange={(e) => setResumeProfiles(e.target.value)} placeholder={"Backend resume | backend, Go, PostgreSQL\nAI resume | RAG, LLM, embeddings"} /><small>One per line: resume label | keywords to match it with. Optional.</small></label>
        </div>
      </details>
      {formError && <div className="alert alert-error">{formError}</div>}
      <div className="form-footer simple-save"><span>Your changes are private to your account.</span><button className="btn btn-primary" disabled={busy}>{busy ? "Saving…" : "Save my profile"}</button></div>
    </section>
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
