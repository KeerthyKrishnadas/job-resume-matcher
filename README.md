# Softroniics student portal

[Production](https://softroniics-student-portal.vercel.app/) · [Repository](https://github.com/KeerthyKrishnadas/job-resume-matcher)

The existing HTML, CSS and JavaScript UI uses Bootstrap 5 utilities. Django and Django REST Framework serve the Vercel WSGI function. Firebase Google sign-in is verified server-side. PostgreSQL stores profiles and private reports. Gemini generates the overall similarity score and evidence, eight ratings, seven tips and twenty interview questions. spaCy tokenizes the job description to check supporting phrases for missing and partial skills. No trained spaCy model download is needed.

## Setup

1. Use Python 3.12 and a virtual environment. Run `pip install -r requirements.txt` and `python tests.py` from the repository root. Tests use isolated in-memory SQLite, simulated student identities and a recorded Gemini response.
2. Create a PostgreSQL database and apply `psql "$DATABASE_URL" -f schema.sql` once. Existing Softroniics databases with pair_key already have the schema.
3. Enable Google and Email/Password in Firebase Authentication. Authorize the deployment hostname. Set FIREBASE_PROJECT_ID, FIREBASE_API_KEY, FIREBASE_APP_ID, DATABASE_URL, GEMINI_API_KEY and a random DJANGO_SECRET_KEY in your Vercel environment. Never commit secrets. Use the original Firebase project and database to preserve student histories.
4. With Vercel CLI installed, run `vercel link` then `vercel deploy` and `vercel deploy --prod` from this directory. Use HTTPS for sign-in and requests. The UI is served from public and calls /api/portal?route=health for database checks.
5. Sign in, create a student profile and upload examples/resume.pdf or resume.docx with examples/job.txt. Check all report tabs, export to PDF, sign in again and reopen the report. Repeat with a separate account to check isolation.

## Data flow

```mermaid
flowchart TD
 A[Firebase Google login] --> B[Verify token and load profile]
 B --> C[Resume and job description]
 C --> D[Document parsing]
 D --> E[Look up fingerprint for this student]
 E -->|Saved| H[Report]
 E -->|New| F[Gemini assessment and spaCy evidence checks]
 F --> G[PostgreSQL unique insert]
 G --> H
 H --> I[Review, practice, print or delete]
```

Text PDFs and DOCX files up to 4 MB are checked with PyMuPDF or python-docx. Browser parsing preserves historical text ordering when parsers disagree, and handles larger files up to 10 MB and plain text jobs. Original uploads are not persisted by the app. Contact patterns are masked before Gemini requests, but other personal information may remain. Saved reports contain original extracted text. Use sanitized documents.

Students.id is the Firebase UID prefixed with firebase:. Reports.student references it. A unique student and pair_key index resolves concurrent saves. Deleting a report permits a fresh model estimate. Scores are coaching estimates and may vary between independent requests. See schema.sql for all columns.

Review dependency licenses including PyMuPDF before redistribution. The examples use fictional student data.

## Registration, roles and admin

Register with Google or email and password. Email users open the verification link, return to the portal and confirm their name. Reset forgotten passwords on the login screen. Existing Google users can add password login from their profile. Both methods use the same Firebase UID and report history. The included firebase.json enables email/password on a project already configured for Google. Deploy auth configuration separately with the Firebase CLI.

To enable the read-only admin panel, set ADMIN_EMAILS in Vercel to comma-separated verified Firebase account emails and redeploy. Empty by default. Only totals for profiles, saved reports and students with saved reports are returned. The API restricts admin accounts to aggregate usage only, even when using the normal student login tab. Use a separate admin identity. Existing student reports remain intact but are inaccessible while an account is an admin.

Under Resume Analysis choose Target role, enter a title, generate the draft, review and edit it, then analyse. The server checks public Greenhouse job boards for relevant postings updated within 90 days. It can request Google Search grounding when no matching board is available. Search dates are not a guarantee of posting age. Without sources a general draft is explicitly labeled. Gemini receives the role and public job text during generation, never the student's resume at that step. Role results are cached temporarily per server process. Reuse the same final job text to reopen a saved score. Example screenshots use a fictional profile and simulated sign-in.

## Offline edition for Windows

Install Python 3.11 or 3.12 and Ollama. On a new computer, extract this repository, then run Setup Offline.cmd once with internet to install dependencies and qwen3:1.7b. Run Start Offline.cmd whenever needed, including without internet. Keep its terminal open. Press Ctrl+C to stop. The launcher starts Ollama if needed and opens a private session on a free loopback port at 127.0.0.1. Do not share the launch link. Reopen the launcher after stopping it. For a different installed local model set SOFTRONIICS_MODEL before launch.

### Local student and admin accounts

Before sharing this Windows profile run Setup Offline Admin.cmd once, enter a separate admin ID and choose a unique password of at least 12 characters. Password entry is hidden. There is no default admin password. Only the first setup succeeds. Use the Admin tab in Start Offline.cmd to view the number of registered students, students with reports and saved reports. Admin sessions cannot browse, read or delete student reports.

Students select Register, enter a name, student ID and unique password (12 to 256 characters), then Log in. IDs are case-insensitive and self-registered. No roster verification is performed. Use 2–48 letters, digits, dots, hyphens, underscores or slashes beginning with a letter or digit. Legacy accounts can still sign in with their original identifier. Sign out before handing over the computer. The login ends after 30 minutes without a portal request or when the server stops. Reloading requires login again.

The SQLite database at %LOCALAPPDATA%/SoftroniicsOffline/accounts.sqlite3 is specific to the Windows profile. It stores names, emails, password hashes, salts and record metadata. Report text, titles and scores are encrypted with a key derived from the student's password. Forgotten passwords cannot recover reports. The older unencrypted shared reports.sqlite3 remains separate and is not associated with any new account. Protect the Windows profile and old database from direct access. App permissions cannot defend against someone who controls the computer or can edit the program.

No Google login, remote database, cloud model, external scripts or job searches are used by the offline app. Vercel remains a separate online edition. No automatic syncing. Offline role drafts reflect model knowledge. Local requests have an approximately 17,500 character combined context limit and may take several minutes. Small models may miss evidence or invent details. Review all results. Run python offline_test.py in the configured environment with the portal closed for an isolated local model test.

Target role accepts free text or suggestions. Select Other to hide suggestions. In Interview Questions select Show sample answer for a question. Answers use resume text and the question on demand, stay in the open report and appear in print after generation. The online edition does not write generated answers back to saved reports. The offline edition saves answers for future practice with each saved report.

### How the local model works

The offline workspace shows the active Ollama model. New reports use Qwen3 1.7B by default. On this PC, simply launch Start Offline.cmd. Keep the terminal open while working. Stop any previous offline session with Ctrl+C before switching versions. If memory is tight, close heavy apps or set SOFTRONIICS_MODEL=qwen3:0.6b before starting, provided that model is installed.

1. Upload a text-based PDF or DOCX and paste a job description or use Target role. Generated role descriptions use local model knowledge only.
2. The local Django service reads the documents and asks Ollama to identify skills and provide supporting quotes. It checks quoted text against the resume and asks the model to assess semantic fit and explain its score. The result is an estimate. Missing evidence is different from proof that you lack a skill.
3. Open Interview Questions to generate 20 questions, or use Export PDF to prepare them before printing. The first request can take longer than scoring. Generated questions are saved with the report. Click Show sample answer to draft a short answer. Review the draft against your real experience.
4. Repeating an identical resume and job reopens the original report, including scores from the previous model. The report displays which model produced it. To compare a revised resume or job, change its content. The offline SQLite database stays on this Windows user profile, separate from Vercel.

## Sharing Module 1 on Windows Wi-Fi

Use a dedicated trusted classroom network without client isolation. Students use browsers only. Keep the Windows host awake. Only the host needs Ollama. Start LAN.cmd uses the Wi-Fi adapter and the same accounts and encrypted reports as Start Offline.cmd. Close one launcher before switching modes. The example report is bundled for instant preview. Real analysis runs on the host. Model requests queue one at a time.

1. After setup, double-click Start LAN.cmd. Check the host address and subnet. Use only on trusted Wi-Fi. Ctrl+C stops the listener.
2. A Windows administrator must allow inbound TCP 8443 only on that Wi-Fi interface, local host IP, connected subnet and current profile. Review the rule whenever the network changes. Remove it when no longer needed with `Remove-NetFirewallRule -Name SoftroniicsPortal8443` in elevated PowerShell. A firewall rule alone does not identify a trusted SSID.
3. Give students only Portal-CA.cer from the path shown by the host via a trusted channel. Never distribute server.key or the database. Verify the file hash against the host display using `Get-FileHash .\Portal-CA.cer`. Have the device administrator trust the verified certificate for HTTPS (on Windows, Current User, Trusted Root Certification Authorities). Remove that trust after use. Only one server certificate is signed and the CA signing key is discarded. A new IP or expired certificate requires repeating setup.
4. Open the exact HTTPS address printed by the launcher. Stop if the browser warns about the certificate. Register, log in and sign out after use. Test on a second device before a class. Avoid simultaneous bulk analyses on low-memory hosts.

Run `python tests.py` for API permissions and workflow tests, `python offline_test.py` for Ollama and `python lan_test.py IP/PREFIX` with the host Wi-Fi IPv4 address and prefix while the normal LAN server is stopped. Tests use temporary accounts. Use requirements-offline.txt for offline tests.

## Module 2 / Student management

Use a separate placement manager identity. A manager can manage the student directory and cannot open personal resume reports. The statistics-only administrator and regular student permissions remain unchanged. There is no manager self-registration or default password.

- Offline or LAN host: stop the launcher, run **Setup Placement Manager.cmd** once per staff member under the host Windows account, choose an unused ID and password, then start the portal. Select **Log in** and enter the manager credentials. The launcher applies the registry migration automatically. Restrict access to the Windows host, scripts and SQLite file to trusted operators. Directory contact information is stored as normal database fields.
- Online: back up the existing PostgreSQL database, set DATABASE_URL for the migration process and run **python manage.py migrate registry**. Include the registry package and migrations in the deployment. Configure MANAGER_UIDS with comma-separated exact verified Firebase UIDs for dedicated staff accounts, then deploy. Use the normal sign-in page. ADMIN_EMAILS takes precedence. Neither role can be selected by a public signup request.
- Dashboard opens the directory. Use Add student to create the central record and Add domain for another course. Select a row to view, edit or delete it. Filters apply to the same enrollment. Dates use ISO format in the API. A completed course needs its actual end date. Category can be unassigned and eligibility defaults to Pending.
- Records represent enrolments, independent of self-registered login accounts. Do not infer identity from a matching email or self-reported ID. Creating or deleting a directory record does not change a login or personal reports. The directory starts empty. No existing student data is imported automatically.
- The existing /api/portal endpoint accepts route=registry for GET (q, branch, domain, batch, status, offset) and POST. Use route=registry/NUMBER for GET, PUT and DELETE. Send the current revision for updates and deletion. Keep course IDs on existing courses. Removing a domain with assessment records is blocked. Future integrations can reference Student.pk and Enrollment.pk. Attendance, resume versions, applications, interviews and hiring outcomes remain empty until integrated.
- Run python tests.py for the combined API suite. It uses in-memory SQLite and mocked cloud identities. Test coverage includes role separation, validation, case-insensitive ID conflicts, multi-domain search and filtering, assessment isolation, stale updates, history protection, deletion and Module 1 regressions.
