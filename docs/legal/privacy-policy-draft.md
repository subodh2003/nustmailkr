# DRAFT — NustMail Privacy Policy

**Not effective. Not for public use.** This implementation draft is not legal advice and must not be used to collect production-user data until the factual, legal and security launch checks below are completed.

## Public service identity and contact (proposed)

- Public-facing service name: **NustMail**.
- Public privacy/support route: **nustmail.support@gmail.com** (proposed; the mailbox must be created, secured and monitored before launch).
- Operating model: remotely operated online service; there is no public walk-in office.
- The individual operator's personal name and residential address are intentionally not included in this public draft.
- This brand-only presentation is not a claim that mandatory legal disclosures can be omitted. Before opening registration to the public, obtain an Indian-law review of whether NustMail is covered by the Consumer Protection (E-Commerce) Rules, the IT Act / SPDI Rules, or the IT Intermediary Rules. If an applicable law requires a legal operator name, geographic address, named grievance officer or other particulars, meet that requirement through a lawful arrangement before launch. Do not use a false name or address.

- Effective date: [SET ONLY AFTER APPROVAL]
- Version: [SET ONLY AFTER APPROVAL]

## 1. Scope

This draft describes intended processing by NustMail, a job-search workspace. It must be updated to match the actual deployed service, providers, data locations, retention settings and applicable laws before launch.

## 2. Information processed

Depending on the features a person uses, NustMail may process:
- Account email, Firebase user identifier, email-verification and account status. NustMail uses Firebase Authentication; it does not receive or store the user's Firebase password in its application database.
- Candidate profile, education, skills, preferences, resume files and other content the user submits. The current planned Free cap is 25 MiB total PDF attachment storage per account, with a 5 MiB maximum per PDF.
- Saved job boards, matching results, application status, notes, status history and follow-up reminders.
- Company research, source URLs and recruiter contact details entered by the user.
- Email drafts, recipient addresses, sent-message identifiers, reply metadata and uploaded resume attachments.
- Gmail account address, OAuth scopes, and encrypted OAuth access/refresh tokens. Reply sync uses Gmail metadata and requests sender, subject and date headers without downloading message bodies.
- Security, diagnostic and usage records needed to protect the service and enforce free-plan limits.

NustMail should not request or store a user's Gmail password. Google OAuth is used for Gmail integration.

## 3. Purposes

Data is used to provide login and account management; save and display each user's profile and job-search records; import public job listings; generate template-based drafts; connect a user's own Gmail account when requested; send only explicitly approved messages; sync associated reply metadata; enforce usage and abuse limits; secure the service; and respond to support or legal requests.

## 4. Account separation

Personal records are associated with the authenticated account identifier. Public job listings are shared catalogue data. Users must not be able to access another user's profile, resume, Gmail tokens, applications, research, contacts, drafts or email history. This is a design objective that must be verified by security testing before launch.

## 5. Service providers and disclosures

The current intended architecture uses Firebase Authentication for identity, Render for frontend/backend hosting, Neon for PostgreSQL hosting, and Google APIs for user-authorized Gmail features. Exact provider entities, processing locations, data-transfer terms, subprocessors, logs, backups and retention must be verified at launch and disclosed accurately.

Draft generation currently uses local deterministic templates and does not call an external AI API. Any future cloud AI provider must be named here before being enabled, including what data is sent, purpose, retention/training settings and applicable transfer safeguards.

## 6. Gmail permissions

If the user connects Gmail, NustMail requests limited OAuth scopes for sending and reading message/thread metadata needed to sync replies. Reply sync requests only From, Subject and Date headers in metadata format; it does not request email bodies. NustMail first attempts to revoke Google OAuth access when an account is deleted. The exact Google API behavior, scopes, retention and revocation process must be confirmed before public launch. Users must be able to disconnect Gmail and be told how to revoke access through Google.

## 7. Sharing and sale

NustMail does not intend to sell personal data or use private application/resume/Gmail information for advertising. Data may be disclosed to service providers only as needed to operate the service, or where legally required. The final policy must state any additional sharing accurately.

## 8. Retention and deletion

Before launch, the operator must define actual retention periods for active accounts, uploaded resumes, Gmail tokens, sent/reply metadata, backups, security logs and deleted-account recovery copies. Users must be given a usable process to export their records, disconnect Gmail, request correction and delete their account. The deletion workflow must cover primary storage and explain backup expiry. These controls are not considered complete until implemented and tested.

## 9. Security

Planned safeguards include verified authentication, account-level authorization, encrypted Gmail tokens, TLS, rate limiting, least-privilege access, secret management and security logging that avoids storing passwords or raw tokens. The final policy must describe safeguards actually deployed, not merely planned. No system can guarantee absolute security.

## 10. User rights and grievance contact

Proposed privacy/support channel: **nustmail.support@gmail.com** (create, secure and monitor this mailbox before launch). The final service must define a process to receive, acknowledge and resolve user requests and grievances within the time limits that apply. Whether a named Grievance Officer or other identified person must be publicly designated depends on the laws applicable to the actual service and data processed; this must be resolved before public launch. Do not present the mailbox label as a statutory officer appointment unless one has been formally made.

## 11. Children

NustMail is intended for adults aged 18 or older. The registration age gate and any process for handling underage accounts must be reviewed against applicable law before launch.

## 12. Changes

Material changes must be versioned, disclosed, and where required accepted again before continued use.

## 13. Contact

Contact NustMail Support at **nustmail.support@gmail.com** (proposed; mailbox not yet confirmed). No walk-in office is provided. Any legally mandatory operator or geographic-address disclosure must be added before launch if the applicable law requires it.
