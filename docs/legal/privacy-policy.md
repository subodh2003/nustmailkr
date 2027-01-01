# NustMail Privacy Policy

**Version:** 1.0.0  
**Effective date:** 1 January 2027  
**Service:** NustMail

This Privacy Policy explains how NustMail processes information when you create an account or use the job-search workspace. It should be read with the NustMail Terms of Service.

## 1. Operator and privacy contact

NustMail is an independently operated online job-search workspace. For privacy requests, account support and grievances, contact:

**Privacy and support email:** [nustmail.support@gmail.com](mailto:nustmail.support@gmail.com)

**Grievance Officer:** Subodh Wagh  
**Service:** NustMail

The Grievance Officer is the individual operator. For a grievance, email the address above with the subject **NustMail Grievance**. We acknowledge grievances within 24 hours and resolve them within seven days, subject to any shorter legally required period.

## 2. Information NustMail processes

Depending on the features you use, NustMail processes:

- **Account and authentication information:** email address, Firebase user identifier, email-verification state, account status and policy-consent versions/timestamps. Firebase Authentication handles your password; NustMail does not receive or store it.
- **Profile information:** name, email, phone number, location, availability, education, work history, skills, projects, job preferences, compensation filters, work arrangements and resume-selection rules that you enter.
- **Resume and application information:** uploaded PDF resumes, saved jobs, match results, shortlists, applications, notes, follow-up dates and status history.
- **Research and contact information:** company research, source links, recruiter names, roles, email addresses, LinkedIn links, evidence URLs and the verification status you assign.
- **Email information:** draft recipients, subject lines, message bodies, draft status, approved/sent timestamps, attachment filenames and files, Gmail message/thread identifiers, and limited reply metadata such as sender, subject and date.
- **Gmail connection information:** connected Gmail address, OAuth scopes, encrypted access/refresh tokens and token-expiry information.
- **Operational information:** account usage and quota counts, security events and provider-generated connection or diagnostic logs.

Do not submit passwords, bank/payment details or information unrelated to your job search.

## 3. Sources of information

Most profile and application information comes directly from you. Public job listings and listing status information may come from YubHub, Jobicy and supported public employer job-board endpoints such as Greenhouse, Lever and Ashby. NustMail may receive company and recruiter details that you enter.

For public job discovery, NustMail sends the selected role search terms and, where supported, a country/region filter to the relevant public source. It does not send your resume, profile, account email or private application history as part of those search queries. When you open an external job link, the destination website may collect information under its own privacy policy.

## 4. Purposes of processing

NustMail uses information to:
- create and secure your account, verify your email and record acceptance of policy versions;
- save and display your private profile, resumes, job preferences and application history;
- search public job sources, import listings and evaluate them against your saved preferences;
- help you organise company research and recruiter contacts;
- generate and store email drafts for your review;
- connect Gmail when you request it, send messages only after your explicit approval, and sync limited reply metadata;
- enforce account, storage and provider quotas, prevent abuse, investigate security issues and maintain the service; and
- respond to support, privacy, grievance and lawful requests.

NustMail does not sell personal information or use private resumes, profile details, applications or Gmail data for advertising. NustMail does not currently use a paid cloud AI provider to process user information. Drafts are template-based. Optional local-model polishing is available only when the operator deliberately configures a model on the same machine as the backend; it is not enabled on the hosted preview by default.

## 5. Account separation and visibility

Your profile, resumes, applications, company research, contacts, drafts, Gmail tokens and email history are associated with your authenticated account. These private records are not shown to other NustMail users. Public job listings are shared catalogue data.

NustMail uses the authenticated account identifier to scope personal records. No technical system is risk-free; report any suspected account or data exposure to the privacy contact above.

## 6. Gmail and Google data

Connecting Gmail is optional and uses Google's OAuth 2.0 authorization flow. NustMail requests the following scopes:
- OpenID identity and email address;
- permission to send mail through Gmail (gmail.send); and
- permission to read Gmail message metadata (gmail.metadata).

NustMail does not ask for your Google password. OAuth access and refresh tokens are encrypted before being stored in the application database. NustMail uses Gmail to send only messages you explicitly approve. It also requests metadata for threads associated with messages sent through NustMail to identify replies. Reply synchronization requests the From, Subject and Date headers in metadata format; it does not download reply message bodies.

When you disconnect Gmail, NustMail removes the locally stored credentials even if Google cannot confirm revocation. If Google revocation cannot be confirmed, you can revoke NustMail from your Google Account connections. When deleting an account, NustMail attempts to revoke Gmail access before deleting the account records; if that step cannot be confirmed, deletion may pause until you revoke access and retry.

Messages already sent are held in your Gmail account and are not deleted when you delete NustMail.

## 7. Service providers and data location

NustMail uses third-party providers to operate the service:

- **Google Firebase Authentication / Firebase Admin** for account authentication, email verification and account administration.
- **Render** for the hosted frontend and backend application.
- **Neon** for the PostgreSQL application database.
- **Google APIs / Gmail** when you connect Gmail and approve a message for sending.
- **YubHub and Jobicy**, and public employer job-board endpoints, to retrieve job listing information.

The hosted API and Neon database are configured in the Singapore region. Firebase Authentication and Google services are operated by Google under their own service terms and infrastructure arrangements. NustMail does not promise that all processing occurs in India or in a single region. Providers may process technical data in other locations under their applicable terms and subprocessors.

NustMail does not provide your profile, resume or private application data to job discovery sources as part of a search request. When you send a Gmail message, the recipient, subject, body and selected attachment are sent to Google for delivery.

## 8. Sharing and disclosure

NustMail shares information only as needed to:
- provide the feature you requested through the providers listed above;
- send an email that you explicitly approved through your connected Gmail account;
- protect the service, investigate abuse or security incidents; or
- comply with a valid legal obligation or protect rights and safety where permitted by law.

NustMail does not sell personal information, rent recruiter contact lists, or disclose private account records to employers merely because a listing appears in the workspace.

## 9. Retention and deletion

NustMail retains your account and workspace records while your account remains active, unless a shorter period is required or a record must be retained for a lawful purpose. NustMail does not currently apply an automatic inactivity-deletion period.

You can export your account data and request deletion through account settings. When an account deletion request completes, NustMail deletes the Firebase Authentication account and the account-owned records from the primary application database, including profile data, uploaded resumes, applications, research, contacts, drafts, Gmail connection records and email metadata.

The production Neon database is configured with a six-hour restore-history window on the current Free setup. A deletion from the live database may therefore remain recoverable within that window. Provider logs and any separately created recovery snapshots may persist for their own retention periods. Provider retention periods and available controls can change.

If Gmail is connected, NustMail attempts to revoke its Google authorization before completing account deletion. If revocation fails or cannot be confirmed, the deletion request may be paused; revoke NustMail from Google Account connections and retry. Emails already delivered remain in Gmail unless you delete them there.

## 10. Security

NustMail uses Firebase ID-token verification, verified-email checks, account-scoped data access, server-side usage limits and secret-managed provider configuration. Gmail OAuth tokens are encrypted in the application database. Connections to Google APIs and hosted application services use HTTPS/TLS.

No method of storage or transmission is completely secure. Keep your password private, use a secure device and tell us promptly if you suspect unauthorized access.

## 11. Your choices and requests

You can:
- view and update profile information in the workspace;
- export account records from account settings;
- request account deletion from account settings;
- connect or disconnect Gmail; and
- contact nustmail.support@gmail.com for access, correction, deletion, consent or privacy questions.

We will review requests and respond within the period required by applicable law. Where a legal retention obligation or provider recovery window affects a request, we will explain the limitation.

## 12. Children

NustMail is intended for people aged 18 and over and is not designed for children. The registration flow asks users to confirm that they are at least 18. If you believe a child has created an account, contact support so the account can be reviewed.

## 13. Changes to this Policy

We will publish the current version and effective date on this page. If a change materially affects how information is processed, we will provide notice and request renewed acceptance where required before continued use.

## 14. Contact and grievances

For privacy requests or support, email nustmail.support@gmail.com.

**Grievance Officer:** Subodh Wagh  
**Service:** NustMail  
**Email:** nustmail.support@gmail.com

Use the subject **NustMail Grievance**. Include your account email and the relevant details needed to understand the issue, but never send your password or OAuth tokens.
