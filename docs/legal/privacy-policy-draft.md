# DRAFT — NustMail Privacy Policy

**Not effective. Not for public use.** This is an implementation draft with owner details and operational facts still to be confirmed. It is not legal advice. Do not publish or collect production users under this text until reviewed and approved.

- Data fiduciary / operator: [LEGAL NAME OR REGISTERED BUSINESS NAME]
- Address: [BUSINESS ADDRESS]
- Privacy contact (proposed; verify mailbox before launch): nustmail.support@gmail.com
- Effective date: [DATE]
- Version: [VERSION]

## 1. Scope

This draft describes intended processing by NustMail, a job-search workspace. It must be updated to match the actual deployed service, providers, data locations, retention settings and applicable laws before launch.

## 2. Information processed

Depending on the features a person uses, NustMail may process:
- Account email, Firebase user identifier, email-verification and account status.
- Candidate profile, education, skills, preferences, resume files and other content the user submits. The current planned Free cap is 25 MiB total PDF attachment storage per account, with a 5 MiB maximum per PDF.
- Saved job boards, matching results, application status, notes, status history and follow-up reminders.
- Company research, source URLs and recruiter contact details entered by the user.
- Email drafts, recipient addresses, sent-message identifiers, reply metadata and uploaded resume attachments.
- Gmail account address, OAuth scopes, and encrypted OAuth access/refresh tokens. Reply sync uses the Gmail metadata-only scope and requests sender, subject and date headers without downloading message bodies.
- Security, diagnostic and usage records needed to protect the service and enforce free-plan limits.

NustMail should not request passwords to a user's Gmail account. Google OAuth is used for Gmail integration.

## 3. Purposes

Data is used to provide login and account management; save and display each user's profile and job-search records; import public job listings; generate template-based drafts; connect a user's own Gmail account when requested; send only explicitly approved messages; sync associated reply metadata; enforce usage and abuse limits; secure the service; and respond to support or legal requests.

## 4. Account separation

Personal records are associated with the authenticated account identifier. Public job listings are shared catalogue data. Users must not be able to access another user's profile, resume, Gmail tokens, applications, research, contacts, drafts or email history. This is a design objective that must be verified by security testing before launch.

## 5. Service providers and disclosures

The current intended architecture uses Firebase Authentication for identity, Render for frontend/backend hosting, Neon for PostgreSQL hosting, and Google APIs for user-authorized Gmail features. Exact provider entities, processing locations, data-transfer terms, subprocessors, logs, backups and retention must be verified at launch and disclosed accurately.

Draft generation currently uses local deterministic templates and does not call an external AI API. Any future cloud AI provider must be named here before being enabled, including what data is sent, purpose, retention/training settings and applicable transfer safeguards.

## 6. Gmail permissions

If the user connects Gmail, NustMail requests limited OAuth scopes for sending and reading message/thread metadata needed to sync replies. Reply sync requests only From, Subject and Date headers in metadata format; it does not request email bodies. When an account is deleted, NustMail first attempts to revoke its Google OAuth grant; if Google cannot confirm revocation, deletion is paused and the user is asked to retry or revoke access through Google. NustMail must explain the permissions before authorization, store tokens encrypted, restrict access to the account owner, provide disconnect/revocation controls, and avoid reading unrelated message content. The exact Google API behavior and scope verification must be confirmed before public launch.

## 7. Sharing and sale

NustMail must not sell personal data or use private application/resume/Gmail information for advertising. Data may be disclosed to service providers only as needed to operate the service, or where legally required. The final policy must state any additional sharing accurately.

## 8. Retention and deletion

The operator must define retention periods for active accounts, uploaded resumes, Gmail tokens, sent/reply metadata, backups, security logs and deleted-account recovery copies. Users should be able to export their records, disconnect Gmail, request correction and delete their account. The deletion workflow must cover primary storage and explain backup expiry. These controls are not considered complete until implemented and tested.

## 9. Security

Planned safeguards include verified authentication, account-level authorization, encrypted Gmail tokens, TLS, rate limiting, least-privilege access, secret management and security logging that avoids storing passwords or raw tokens. No system can guarantee absolute security; incidents must be handled under a documented response process and applicable law.

## 10. User rights and contact

Provide a usable process for access, correction, export, grievance handling and deletion. Proposed contact (create and verify this mailbox before launch): nustmail.support@gmail.com. Grievance officer / contact details: [DETAILS IF REQUIRED]. Response timelines and applicable rights must be confirmed by legal review.

## 11. Children

NustMail is intended for adult job seekers. The final policy must state the minimum age and handling process for underage accounts based on applicable law.

## 12. Changes

Material changes must be versioned, disclosed, and where required accepted again before continued use.

## 13. Contact

[LEGAL NAME / BUSINESS NAME], [BUSINESS ADDRESS], nustmail.support@gmail.com (proposed; mailbox must be created and verified before launch).
