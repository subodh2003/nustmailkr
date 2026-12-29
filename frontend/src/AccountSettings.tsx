import { useState } from "react";
import { EmailAuthProvider, reauthenticateWithCredential } from "firebase/auth";
import { deleteAccountRequest, downloadAccountExport, setApiAccessToken } from "./api";
import { auth } from "./firebase";

type Props = { email: string; onDeleted: () => void };

export default function AccountSettings({ email, onDeleted }: Props) {
  const [showDelete, setShowDelete] = useState(false);
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function exportData() {
    setBusy(true); setError(""); setNotice("");
    try {
      const blob = await downloadAccountExport();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "nustmail-account-export.json";
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
      setNotice("Your account export was downloaded.");
    } catch (e) { setError(e instanceof Error ? e.message : "Export failed."); }
    finally { setBusy(false); }
  }

  async function deleteData() {
    const currentUser = auth?.currentUser;
    if (!currentUser || !email) { setError("Your signed-in account could not be verified."); return; }
    if (confirmation !== "DELETE") { setError('Type DELETE to confirm permanent account deletion.'); return; }
    setBusy(true); setError(""); setNotice("");
    try {
      await reauthenticateWithCredential(currentUser, EmailAuthProvider.credential(email, password));
      setApiAccessToken(await currentUser.getIdToken(true));
      await deleteAccountRequest();
      onDeleted();
    } catch (e) { setError(e instanceof Error ? e.message : "Account deletion failed."); }
    finally { setBusy(false); }
  }

  return <section className="panel account-settings">
    <div className="panel-head"><div><h2>Account and privacy</h2><p>{email}</p></div></div>
    <div className="account-actions">
      <div><b>Download your data</b><small>Export your profile, saved boards, applications, histories, drafts and uploaded resume files.</small></div>
      <button className="btn btn-secondary" disabled={busy} onClick={() => void exportData()}>{busy ? "Please wait…" : "Export my data"}</button>
    </div>
    <div className="account-actions danger-row">
      <div><b>Delete account and data</b><small>Permanently removes your profile, applications, notes, contacts, email drafts, resume files and stored Gmail tokens. Gmail access is revoked with Google first; deletion pauses if revocation cannot be confirmed.</small></div>
      <button className="btn btn-danger" disabled={busy} onClick={() => { setShowDelete((value) => !value); setError(""); }}>{showDelete ? "Cancel" : "Delete account"}</button>
    </div>
    {showDelete && <div className="delete-confirm">
      <p>This cannot be undone. Re-enter your password and type DELETE to confirm.</p>
      <label>Current password<input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
      <label>Type DELETE<input value={confirmation} onChange={(e) => setConfirmation(e.target.value)} /></label>
      <button className="btn btn-danger" disabled={busy || !password || confirmation !== "DELETE"} onClick={() => void deleteData()}>{busy ? "Deleting…" : "Permanently delete my account"}</button>
    </div>}
    {error && <div className="alert alert-error">{error}</div>}
    {notice && <div className="alert alert-success">{notice}</div>}
  </section>;
}
