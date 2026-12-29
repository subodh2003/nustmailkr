# India launch compliance review — internal working note

**Status: BLOCKED pending Indian legal review.** This is an engineering/research checklist, not a legal opinion. It intentionally contains no personal name or residential address.

## Product facts to confirm with counsel

NustMail is currently planned as a free-only, remotely operated job-search workspace. It provides private user accounts, stores candidate profiles/resumes/application records and email drafts, imports public employer job listings, and optionally connects a user's own Gmail account for user-approved sending and reply-metadata sync. It does not currently charge users, process payments, operate a seller marketplace, or transact job placements. Confirm that these facts remain accurate at launch.

## 1. Information Technology Act and Intermediary Rules

Section 2(1)(w) of the Information Technology Act, 2000 defines an intermediary, in relation to particular electronic records, broadly as a person who on behalf of another person receives, stores or transmits those records or provides a service with respect to them. NustMail stores user-submitted account records for users, so intermediary classification is a real issue and must not be assumed away merely because the service is free, private-account based, or not a social network.

The consolidated Information Technology (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021 available from the Ministry of Information and Broadcasting is updated as of 10 February 2026. Rule 3(2)(a), where applicable, requires the intermediary to prominently publish the **name of its Grievance Officer and contact details**, together with a way to submit grievances. The ordinary rule 3(2)(a) timeframe is acknowledgement within 24 hours and resolution within seven days. Separate categories of reports under rule 3(1)(b) have a 36-hour timeline.

NustMail currently has one individual operator. If counsel confirms that NustMail is an intermediary and that Rule 3 applies, do not use only the brand name, a fictitious person, or a role alias as a substitute for the required officer name. The sole operator may need to be identified publicly as the Grievance Officer. The IT Intermediary Rules provision cited above requires the officer's name and contact details; it does not itself expressly require publishing the operator's residential address.

**Decision required:** obtain written advice on whether this specific private job-search SaaS, including its storage of user-submitted records and public-job-board ingestion, is an intermediary for purposes of Rule 3 and which exact disclosures apply.

## 2. Consumer Protection (E-Commerce) Rules

The Consumer Protection (E-Commerce) Rules, 2020 apply to goods and services bought or sold over a digital/electronic network, subject to their stated scope and exceptions. The Consumer Protection (E-Commerce) (Amendment) Rules, 2026 are notified to commence on 1 January 2027. For an e-commerce entity within scope, amended rule 4(2) requires prominent disclosure of its legal name, principal geographic address of headquarters and branches, website details, and customer-care/grievance contact details. Amended rule 4(5) requires acknowledgement of consumer complaints within 48 hours and redress within one month.

NustMail's current free/no-payment SaaS model and lack of marketplace or seller transactions may be relevant to scope, but this note does **not** conclude that the Rules do or do not apply. A regular, publicly offered online service should not rely on the personal-capacity exception without legal advice.

**Decision required:** counsel to decide whether a free job-search workspace with no purchases, sales, subscriptions, marketplace sellers or placement transactions is an e-commerce entity under the Rules. If it is covered, identify the lawful public operator name and principal geographic address disclosures required. Do not invent a virtual office or publish a home address without an informed decision.

## 3. Digital Personal Data Protection Act and Rules

The DPDP Act commencement notification dated 13 November 2025 phases commencement. The provisions listed for the 18-month stage are scheduled for 13 May 2027. Re-check the latest Gazette notifications before launch. The DPDP transition does not remove any existing IT Act, SPDI, contract, consumer or intermediary obligations that may apply before that date.

Before the DPDP provisions become operative for NustMail, prepare accurate notices, purpose limitation, consent and withdrawal flows, data-principal request handling, security safeguards, retention/deletion rules, processor arrangements, breach response and grievance handling based on the actual deployed data flows.

## 4. Practical launch gates

- Keep account registration and production launch disabled until the applicability review is complete.
- Create, secure and actively monitor the proposed support mailbox `nustmail.support@gmail.com` before publishing it. The address is a proposed contact, not proof that the mailbox exists.
- If Rule 3 applies, publish the actual Grievance Officer's name and contact details; provide a working submission path; acknowledge ordinary grievances within 24 hours and resolve within seven days; maintain a complaint log and escalation process.
- If the E-Commerce Rules apply from 1 January 2027, satisfy the legal-name, principal-geographic-address, website and grievance/customer-care disclosure obligations and their complaint timelines.
- Confirm hosting providers, processing locations, subprocessors, retention, backups, deletion, Google OAuth scopes and the exact public/private data flows.
- Keep all public policy pages labelled DRAFT until factual and legal sign-off. Never set non-draft version variables simply to unlock signup.

## 5. Questions for Indian technology counsel

1. Is NustMail, on the exact product facts above, an intermediary under section 2(1)(w) of the IT Act and subject to Rule 3 of the Intermediary Rules?
2. If yes, can the single individual operator act as Grievance Officer, and what exact name and contact information must be displayed?
3. Does the free, non-transactional service fall within the Consumer Protection (E-Commerce) Rules, including the 2026 amendment effective 1 January 2027?
4. If the E-Commerce Rules apply, what is the required principal geographic address for a remote individual operator? Is any lawful service/registered address option available, and what must it represent?
5. Which existing IT Act/SPDI and other requirements apply during the DPDP transition, and what must be ready by 13 May 2027?
6. Can the requested public privacy goal be achieved lawfully without publishing the operator's personal name or residential address? If not, explain the unavoidable disclosures before launch.

## Primary sources

- Information Technology Act, 2000, section 2(1)(w): https://www.indiacode.nic.in/bitstream/123456789/13116/1/it_act_2000_updated.pdf
- IT Intermediary Rules, 2021, consolidated text updated 10 February 2026 (see Rule 3(2)(a)): https://mib.gov.in/sites/default/files/2026-05/it-rules-2021-2.pdf
- Consumer Protection (E-Commerce) Rules, 2020: https://consumeraffairs.gov.in/public/upload/files/E%20commerce%20rules_1732703966.pdf
- Consumer Protection (E-Commerce) (Amendment) Rules, 2026, G.S.R. 789(E), 9 September 2026, effective 1 January 2027: https://egazette.gov.in/WriteReadData/2026/276125.pdf
- DPDP commencement notification, G.S.R. 843(E), 13 November 2025: https://www.meity.gov.in/static/uploads/2025/11/c56ceae6c383460ca69577428d36828b.pdf
