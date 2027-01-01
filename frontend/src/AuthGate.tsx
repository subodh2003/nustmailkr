import { FormEvent, useState } from "react";
import {
  createUserWithEmailAndPassword,
  reload,
  sendEmailVerification,
  sendPasswordResetEmail,
  signInWithEmailAndPassword,
  signOut,
  User,
} from "firebase/auth";
import { auth, firebaseConfigured } from "./firebase";

type Props = { user: User | null; ready: boolean; error?: string; onRefresh: () => Promise<void> };

type Mode = "signin" | "signup" | "reset";

export default function AuthGate({ user, ready, error, onRefresh }: Props) {
  const [mode, setMode] = useState<Mode>("signin");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [accepted, setAccepted] = useState(false);
  const [adultConfirmed, setAdultConfirmed] = useState(false);
  const [previewAcknowledged, setPreviewAcknowledged] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [formError, setFormError] = useState("");
  const legalReady = Boolean(import.meta.env.VITE_TERMS_VERSION) &&
    Boolean(import.meta.env.VITE_PRIVACY_VERSION) &&
    import.meta.env.VITE_TERMS_VERSION !== "draft" &&
    import.meta.env.VITE_PRIVACY_VERSION !== "draft";
  const previewSignupEnabled = import.meta.env.VITE_PREVIEW_SIGNUP_ENABLED === "true";
  const signupAvailable = legalReady || previewSignupEnabled;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true); setFormError(""); setMessage("");
    try {
      if (!auth) throw new Error("Firebase Authentication is not configured.");
      if (mode === "signup") {
        if (!signupAvailable) throw new Error("Registration is disabled until the final Terms and Privacy Policy are published.");
        if (!adultConfirmed) throw new Error("Confirm that you are at least 18.");
        if (legalReady && !accepted) throw new Error("Accept the Terms and Privacy Policy to continue.");
        if (!legalReady && previewSignupEnabled && !previewAcknowledged) {
          throw new Error("Acknowledge the restrictions of this private preview to continue.");
        }
        const credential = await createUserWithEmailAndPassword(auth, email.trim(), password);
        await sendEmailVerification(credential.user);
        setMessage("Verification email sent. Verify your address, then return here and refresh verification status.");
      } else if (mode === "reset") {
        await sendPasswordResetEmail(auth, email.trim());
        setMessage("Password reset email sent. Check your inbox.");
      } else {
        const credential = await signInWithEmailAndPassword(auth, email.trim(), password);
        if (credential.user.emailVerified) await onRefresh();
      }
    } catch (e) {
      setFormError(e instanceof Error ? e.message : "Authentication failed.");
    } finally { setBusy(false); }
  }

  async function refreshVerification() {
    if (!user) return;
    setBusy(true); setFormError(""); setMessage("");
    try { await reload(user); await user.getIdToken(true); await onRefresh(); }
    catch (e) { setFormError(e instanceof Error ? e.message : "Could not refresh verification status."); }
    finally { setBusy(false); }
  }

  if (!firebaseConfigured || !auth) return <div className="login-shell"><section className="panel login-panel">
    <div className="brand"><div className="brand-mark">N</div><div><b>NustMail</b><small>FREE JOB SEARCH WORKSPACE</small></div></div>
    <h1>Authentication setup required</h1>
    <p>Firebase client settings have not been configured. Account registration stays unavailable until the owner connects a Firebase project on the free Spark plan.</p>
  </section></div>;

  if (!ready) return <div className="login-shell"><div className="panel login-panel">Checking your secure session…</div></div>;

  if (user && !user.emailVerified) return <div className="login-shell"><section className="panel login-panel">
    <div className="brand"><div className="brand-mark">N</div><div><b>NustMail</b><small>EMAIL VERIFICATION</small></div></div>
    <h1>Verify your email</h1><p>We sent a verification link to <b>{user.email}</b>. Your workspace stays locked until your email is verified.</p>
    {message && <div className="alert alert-success">{message}</div>}{formError && <div className="alert alert-error">{formError}</div>}
    <button className="btn btn-primary" disabled={busy} onClick={() => void refreshVerification()}>{busy ? "Checking…" : "I've verified my email"}</button>
    <button className="btn btn-secondary" disabled={busy} onClick={async () => { setBusy(true); try { await sendEmailVerification(user); setMessage("A new verification email was sent."); } catch (e) { setFormError(e instanceof Error ? e.message : "Could not resend verification."); } finally { setBusy(false); } }}>Resend verification email</button>
    <button className="text-btn" onClick={() => void signOut(auth!)}>Sign out</button>
  </section></div>;

  if (user && user.emailVerified && error) return <div className="login-shell"><section className="panel login-panel">
    <div className="brand"><div className="brand-mark">N</div><div><b>NustMail</b><small>ACCOUNT ACCESS</small></div></div>
    <h1>Could not open your account</h1><div className="alert alert-error">{error}</div>
    <button className="btn btn-primary" onClick={() => void onRefresh()} disabled={busy}>Retry</button>
    <button className="text-btn" onClick={() => void signOut(auth!)}>Sign out</button>
  </section></div>;

  if (user && user.emailVerified) return null;

  return <div className="login-shell"><form className="panel login-panel" onSubmit={submit}>
    <div className="brand"><div className="brand-mark">N</div><div><b>NustMail</b><small>YOUR JOB SEARCH WORKSPACE</small></div></div>
    <h1>{mode === "signup" ? (legalReady ? "Create your free account" : "Create a preview account") : mode === "reset" ? "Reset your password" : "Welcome back"}</h1>
    <p>Keep your job search, applications and email history private to your account.</p>
    {error && <div className="alert alert-error">{error}</div>}{formError && <div className="alert alert-error">{formError}</div>}{message && <div className="alert alert-success">{message}</div>}
    <label>Email address<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required /></label>
    {mode !== "reset" && <label>Password
      <span className="password-field">
        <input
          type={showPassword ? "text" : "password"}
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          minLength={8}
          autoComplete={mode === "signup" ? "new-password" : "current-password"}
          required
        />
        <button
          className="password-visibility-toggle"
          type="button"
          onClick={() => setShowPassword((visible) => !visible)}
          aria-label={showPassword ? "Hide password" : "Show password"}
          aria-pressed={showPassword}
          title={showPassword ? "Hide password" : "Show password"}
        >
          {showPassword ? (
            <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="m3 3 18 18" />
              <path d="M10.6 10.6a2 2 0 0 0 2.8 2.8" />
              <path d="M9.9 5.2A10.8 10.8 0 0 1 12 5c6.1 0 9.5 7 9.5 7a16.8 16.8 0 0 1-3.1 3.9" />
              <path d="M6.6 6.6A17.2 17.2 0 0 0 2.5 12s3.4 7 9.5 7c1.3 0 2.5-.3 3.6-.8" />
            </svg>
          ) : (
            <svg viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M2.5 12s3.4-6 9.5-6 9.5 6 9.5 6-3.4 6-9.5 6-9.5-6-9.5-6Z" />
              <circle cx="12" cy="12" r="2.5" />
            </svg>
          )}
        </button>
      </span>
    </label>}
    {mode === "signup" && <>
      <label className="consent-check"><input type="checkbox" checked={adultConfirmed} onChange={(e) => setAdultConfirmed(e.target.checked)} />
        <span>I confirm that I am at least 18 years old.</span>
      </label>
      {legalReady ? <>
        <label className="consent-check"><input type="checkbox" checked={accepted} onChange={(e) => setAccepted(e.target.checked)} />
          <span>I have read and agree to the <a href="/legal/terms-of-service.html" target="_blank" rel="noreferrer">Terms of Service</a> and <a href="/legal/privacy-policy.html" target="_blank" rel="noreferrer">Privacy Policy</a>.</span>
        </label>
      </> : previewSignupEnabled ? <>
        <label className="consent-check"><input type="checkbox" checked={previewAcknowledged} onChange={(e) => setPreviewAcknowledged(e.target.checked)} />
          <span>I understand this is a restricted owner-only test environment, the policies are drafts, and the workspace will reject accounts that are not explicitly allowlisted.</span>
        </label>
        <div className="draft-warning">Private preview only. This is not public registration and does not mean draft policies have been accepted.</div>
      </> : <div className="draft-warning">Account creation is disabled until the final Terms and Privacy Policy are published. No draft policy will be treated as user consent.</div>}
    </>}
    <button className="btn btn-primary" type="submit" disabled={busy || (mode === "signup" && (
      !signupAvailable || !adultConfirmed ||
      (legalReady && !accepted) ||
      (!legalReady && previewSignupEnabled && !previewAcknowledged)
    ))}>{busy ? "Please wait…" : mode === "signup" ? "Create account" : mode === "reset" ? "Send reset link" : "Sign in"}</button>
    <div className="auth-links">
      {mode !== "signin" && <button type="button" className="text-btn" onClick={() => { setMode("signin"); setFormError(""); setMessage(""); }}>Back to sign in</button>}
      {mode === "signin" && <><button type="button" className="text-btn" onClick={() => setMode("signup")}>Create account</button><button type="button" className="text-btn" onClick={() => setMode("reset")}>Forgot password?</button></>}
    </div>
    <small>Free access only. No payment method, paid fallback or automatic upgrade.</small>
    <small><a href="/legal/terms-of-service.html" target="_blank" rel="noreferrer">Terms</a> · <a href="/legal/privacy-policy.html" target="_blank" rel="noreferrer">Privacy</a> · <a href="/legal/grievance-redressal.html" target="_blank" rel="noreferrer">Grievance Redressal</a></small>
    <small>Grievance Officer: Subodh Wagh · <a href="mailto:nustmail.support@gmail.com">nustmail.support@gmail.com</a></small>
  </form></div>;
}
