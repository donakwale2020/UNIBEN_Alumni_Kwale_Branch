# UNIBEN Alumni Association – Kwale Branch Portal

A Django + MariaDB alumni portal for branch information, executive succession, membership, announcements, meetings and downloadable minutes, attendance, gallery, private diary, dues, levies, thrift savings, welfare support, careers, awards and elections.

## 1. Local setup (Windows)
1. Install Python 3.12, MariaDB 10.11+ and Git.
2. Create a MariaDB database named `uniben_alumni_kwale` (utf8mb4).
3. Run `build.bat` or `run_dev.bat`. The script interactively asks for database host, port, database name, username and password (password entry is hidden), tests the connection and creates the database if missing and permitted. Local MariaDB can use port `3307`.
4. The script saves settings in `.env`; do not commit this file to GitHub.
5. Create the first administrator: activate `.venv`, then run `python manage.py createsuperuser`.
6. Visit `http://127.0.0.1:8000/` and `/admin/`.

## 2. Configure branch content
Use Django Admin to add Site Settings, current Executive Council members, past executives, meetings, announcements, downloads, media, assessments and diary notices. Upload the official UNIBEN-approved crest/logo through Site Settings. The public site uses a text crest fallback until the official asset is uploaded.

### Current and past leadership / EXCO handover
- Add or update current officers under **Executive Council** in Django Admin. Enter their position, photograph, biography and tenure start/end years.
- To hand over to a new EXCO, select the outgoing officers in Executive Council and run **Archive selected outgoing EXCO members as past executives**. This copies their profiles into the separate **Past Executives** table and marks the outgoing records inactive; it does not delete them.
- Review the archived service years under **Past Executives**. If an officer's end year was not entered before archiving, the system uses the current calendar year as a provisional end year; an administrator can correct it.
- Add historical Chairmen, Vice Chairmen, Secretaries and other former officers directly under **Past Executives**. Records can be edited later.
- Add the incoming officers as new Executive Council records and mark them active. The public **Leadership** page displays active officers separately from past office holders.
- The archive action is transactional: if an error occurs while archiving the selected set, the database transaction is rolled back.

## 3. Membership
Public applications are stored with `PENDING` status. A staff administrator reviews applications in `/admin/` and uses the "Approve selected membership applications" action. This action assigns a branch membership number. Create the corresponding login account and link it to the member record before granting member portal access.

## 4. Permissions
Django Groups and model permissions are the permission foundation. Post-migration setup creates starter groups for Chairman, Secretary, Treasurer, Welfare Officer, Media Officer, Elections Committee and Member. Review and adjust each group in Django Admin; only trusted users should be given staff access to the administration site. Public member directory exposes only approved members who have opted to be visible. Staff-only upload and finance operations must be further restricted to dedicated groups before production.

## 5. Meeting minutes and dedication
An authorised Secretary or records officer can use **Downloads & Minutes → Upload meeting minutes** (grant the `portal.add_meetingminutes` permission) or use Django Admin. Enter the meeting title, meeting date, optional linked meeting, optional dedication/acknowledgement, summary and minutes document (PDF, DOC, DOCX or ODT). Save as unpublished while checking it; tick **Published** when approved. Published minutes appear under **Downloads & Minutes** and can be downloaded individually. Keep signed/approved originals and restrict access to drafts by leaving them unpublished.

## 6. Added alumni services
- **Attendance:** record a member once per meeting using Meeting Attendance; the database enforces one attendance row per member per meeting.
- **Welfare:** logged-in active members can submit confidential welfare requests. Only staff with the appropriate admin access should review them; create a dedicated Welfare Officer group and grant access narrowly.
- **Careers:** publish employment opportunities with closing dates and application links.
- **Awards:** publish alumni awards and recognition records.
- **Elections:** configure an election, publish approved nominations, and open voting. A separate `ElectionParticipation` table records which member has voted for which office, while new selections are stored in `SecretBallot`, which has no voter/member foreign key, participation identifier or timestamp. A unique constraint prevents repeat voting for the same office. The old `ElectionBallot` table remains a restricted archive of identifiable V3 ballots. Election administrators can inspect turnout and aggregate results, but the system is not a certified end-to-end verifiable voting system; commission independent security review before contested elections.
- **Membership card:** active logged-in members can view and print their membership card and share its membership verification URL. Do not treat a screenshot as proof of identity; verify the live record.
- **Audit trail:** administrative create/update/delete operations on key records, EXCO archiving, welfare submissions and election votes are logged. Audit records are read-only to ordinary staff.
- **Role groups:** post-migration setup creates starter groups for Chairman, Secretary, Treasurer, Welfare Officer, Media Officer, Elections Committee and Member, with initial least-privilege permissions. Review every permission assignment in Django Admin before use.

## 7. Financial reports, receipts and bank reconciliation
- Treasurer and authorised Chairman accounts can access `/finance/reports/` and `/finance/reconciliation/`; the Treasurer group receives the initial permissions after migrations.
- General financial reports summarise confirmed/manual receipts by annual dues and special levies only. Apply a date range and export a two-sheet Excel workbook containing a category summary and detailed receipt ledger.
- Members can open their own successful/manual payment receipt from My Financial Portal. Receipts are printable or can be saved as PDF from the browser.
- Upload a bank statement as CSV. Required headers: `Date`, `Credit`; optional headers: `Description`, `Reference`, `Debit`. Common aliases such as `Transaction Date`, `Deposit`, `Narration`, `Ref` are recognised. Dates accepted: YYYY-MM-DD, DD/MM/YYYY, DD-MM-YYYY or MM/DD/YYYY. Currency amounts should be plain naira values with commas/currency symbols optional.
- Exact reference AND amount matches are reconciled automatically. Other credit lines remain unmatched for manual Treasurer matching. The system requires exact amount equality and prevents one payment from matching multiple bank lines. Authorised Treasurers can reverse an incorrect match and match it again; all reconciliation actions are audit logged.
- This is a transaction-to-bank-statement reconciliation tool, not a full double-entry accounting ledger. Bank charges, reversals, transfers and opening/closing balances should be reviewed and annotated by the Treasurer. Never upload card data, PINs, passwords or unmasked sensitive banking details.
- Configure `PAYSTACK_PUBLIC_KEY`, `PAYSTACK_SECRET_KEY` and `PAYSTACK_CALLBACK_URL`. Before accepting real payments, implement and test Paystack webhook signature validation, idempotency, reconciliation, receipt generation and access controls. Do not expose secret keys in browser code. The Treasurer creates dues and levy assessments for each member through Admin; thrift membership and contributions are managed in the separate Thrift Management workspace.

## 8. Election secrecy and migration note
The earlier Version 3 `ElectionBallot` table stored a direct voter-to-candidate relationship. It is retained unchanged as a restricted legacy archive so old records are not destroyed. New elections write choices only to a separate `SecretBallot` table, which uses a random UUID primary key and contains election, office and candidate only—no member/voter foreign key, participation ID or timestamp. A separate `ElectionParticipation` table records which member has voted for which office. Its unique constraint prevents repeat voting, and the voting view checks legacy V3 ballots too so a voter cannot vote twice in an election that was already in progress during upgrade. The admin hides voter details on the legacy ballot screen; the new secret ballot screen contains no identity field. Aggregate results are displayed only after an election is closed or archived.

This design removes a direct database relationship between member and candidate choice, but it is not a certified end-to-end verifiable election system. A database operator with access to low-level database logs, backups or transaction traces may still attempt inference. Use an independent election committee, preserve audit evidence, publish election rules before voting and commission a security review before contested elections. Historical V3 ballots remain identifiable and must never be described as secret.

For an existing V3 database, back it up first. Preserve migration files already generated in your local project. Run `build.bat` locally to generate the next migration and inspect it: it should add `ElectionParticipation` and `SecretBallot` plus the bank reconciliation models, without deleting the legacy `ElectionBallot` table. Commit all migration files to GitHub before deployment. If no migration file exists yet, the build will create an initial migration for a fresh database; do not apply a new initial migration blindly to a database whose tables were created under an earlier migration history.
## 9. Media storage
Django media uploads are stored locally by default. Railway's application filesystem is ephemeral. For production, configure S3-compatible object storage (or another persistent media provider) for photographs, videos and downloadable files. Do not rely on the Railway container filesystem for permanent media. Large videos should preferably be hosted on a video platform or object storage and linked.

## 10. Database tables and migrations
The database tables are created by Django migrations from the models. `run_dev.bat` and `build.bat` run `makemigrations portal` followed by `migrate`; the Docker image also generates any missing app migration during build and applies migrations at service startup. The migration process creates missing tables and leaves tables already recorded as migrated intact. The dedicated `ensure_thrift_schema` command also safely creates the new thrift tables and adds the `DownloadItem.thrift_report` visibility field on an existing database where an older initial migration is already recorded. After the first local `makemigrations`, retain and commit the generated `portal/migrations/0001_initial.py` file (and later numbered migrations) to GitHub; this ZIP includes the models and auto-generation commands, but the generated migration file is created on first build because the build environment here could not install Django to generate it. Django tracks applied migrations, so normal subsequent deployments apply only pending schema changes. Always back up a live database before deploying schema changes. Do not manually delete migration history or production tables.

## 11. Railway deployment using a new project
1. Create a new GitHub repository and push this project using `push_to_github.bat`.
2. In Railway, create a new project and add a MariaDB/MySQL-compatible database service.
3. Add a GitHub deployment service connected to the new repository.
4. Set environment variables: `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, and `DATABASE_URL` using the database service's private connection URL. Add Paystack keys only when ready.
5. Deploy. The Dockerfile runs migrations and Gunicorn at startup.
6. Create a superuser using Railway's service shell: `python manage.py createsuperuser`.
7. Configure persistent media storage and backups before opening membership registration publicly.

## 12. Important production checklist
- Set a strong secret key and `DEBUG=False`.
- Set exact allowed hosts and HTTPS trusted origins.
- Configure persistent object storage, database backups and monitoring.
- Add email provider settings and password-reset email templates.
- Add Paystack webhook signature verification and transaction reconciliation.
- Restrict finance, member records, diary, exports and media uploads by role.
- Add consent, privacy notice, retention policy and secure handling of personal information.
- Apply least-privilege permissions to meeting minutes, welfare cases, election administration, financial reports, bank reconciliation and audit trails. Treasurer and Chairman access to finance reports should be reviewed by the branch; restrict raw bank statement access to the Treasurer.
- Test election rules, vote eligibility, ballot secrecy, backups and dispute procedures before conducting branch elections.
- Add member account creation/invitation and password reset workflow.
- Test on a staging Railway environment before going live.

## 13. UNIBEN identity and anthem
Upload an authorised official UNIBEN logo/crest in Site Settings. The current package deliberately uses a replaceable fallback mark rather than embedding an unverified logo asset. Set the official anthem audio/video URLs in Site Settings after confirming the university-approved media source. Suggested official reference: https://studio.uniben.edu/ (search its multimedia area for "Uniben Anthem").
UNIBEN Alumni Association Worldwide: https://ubaaworldwide.org/

## Included BAT files
- `run_dev.bat`: install dependencies, migrate and run local server.
- `build.bat`: validate, migrate and collect static files.
- `push_to_github.bat`: commit and push to an existing/new GitHub repository.
- `deploy_railway.bat`: deploy using Railway CLI after login/link.

This is a functional starter implementation, not a fully audited production financial system. Complete the production checklist and security review before processing live dues or thrift funds.


## Version 5 – Enhanced membership registration and dual approval

### Registration fields
The public application form now captures:
- Surname, Other Name and First Name (Surname and First Name are required).
- Compulsory phone number; email is optional.
- Residential address and date of birth.
- Year of graduation and course of study.
- Certificate obtained: PhD, M.Phil, M.Sc, M.A, M.Eng, M.Tech, B.Sc, B.A, B.Eng or Others. Selecting Others requires a description.
- State of Origin and a dependent LGA list for all 36 states and the FCT.
- Passport photograph upload, mobile camera capture and a webcam capture option on supported HTTPS browsers.
- Optional opt-in to birthday reminders. Public reminders show day and month only; the full date remains private.

Passport image uploads are limited to 5 MB. Camera capture requires browser permission and HTTPS (or localhost); if camera access is unavailable, applicants can upload a saved image.

### Two-stage membership approval
New applications remain `PENDING`. The Secretary must approve first; the Chairman must then approve. Only after both approvals does the application become `ACTIVE` and receive its KWL membership number.

In Django Admin:
1. Open Members.
2. Select one application for an individual decision, or select multiple applications for batch processing.
3. Choose **Secretary: approve selected applications** and apply.
4. After Secretary approval, the Chairman selects the same approved applications and applies **Chairman: approve selected applications**.
5. Applications with both approvals automatically become active.

The action is role-restricted to users assigned to the Django group named `Secretary` or `Chairman`, respectively. Superusers can perform either approval. The system creates these groups and assigns the required Member view/change permissions through the post-migrate role setup. Assign the appropriate officer user accounts to these groups in Django Admin → Authentication and Authorisation → Groups. The officer accounts must also have Django staff access (`is_staff=True`) to use Django Admin. The Secretary and Chairman groups receive the required Member view/change permission automatically.

Approval user and timestamp are retained for audit. The ordinary member edit screen displays approval states as read-only so that a staff user cannot bypass the two-stage process by changing a checkbox.

### Schema update behaviour
The project generates Django migrations with `makemigrations` during the build and applies them with `migrate`. The `ensure_member_registration_schema` management command also checks the existing `Member` table and adds any missing registration/approval columns using Django's schema editor. This supports databases where the V4 generated initial migration was already recorded as applied even though the migration file was not committed in the source ZIP.

For an existing database, take a verified backup before deployment. The schema reconciliation command is idempotent and does not delete member data. Run:
`python manage.py migrate`
`python manage.py ensure_member_registration_schema`

### Birthday privacy
Members must opt in to birthday reminders. The public home page shows only the member's name and day/month for birthdays falling within the next 30 days. The year of birth is not displayed in public reminders.

### Upgrade and test
- Run `build.bat` locally; it generates migration files in `portal/migrations/`.
- Commit the generated migration files to GitHub together with the source code.
- Test a fresh database and, separately, a copy of the existing V4 database.
- Test Secretary approval without Chairman approval (must remain pending).
- Test Chairman approval before Secretary approval (must be refused/skipped).
- Test both approvals (must activate and assign a membership number).
- Test one-record approval and multi-record batch approval.
- Test mobile camera upload, webcam capture on HTTPS, file upload, file type validation and the 5 MB limit.
- Verify birthday reminders never show the year and appear only for opted-in members.

## Database connection troubleshooting
See `DATABASE_SETUP_FIX.md`. Error 1045 means MariaDB rejected the username/password or host privileges. The updated build scripts test credentials before running migrations and stop immediately on failure. They no longer print a false successful-build message after a failed database command.

## Build log and resume
The build process appends output to `build.log` and stores its last successful checkpoint in `.build_state`. If a step fails, rerun `build.bat` and select `R` to resume at that step, `N` to restart, or `S` to open the log. See `BUILD_LOG_AND_RESUME.md`.

## Python environment consistency
The Windows build uses `.venv\\Scripts\\python.exe` explicitly for pip and Django commands. It verifies and repairs `python-dotenv` before Django settings load. See `PYTHON_DOTENV_FIX.md`.


## Website content and administrator access (V9)
After migrations, `build.bat` and Railway startup run `ensure_admin_group`. This creates/updates the `Admin` group with all portal permissions and Django user/group management permissions. Assign trusted staff users to this group and set `is_staff=True`. Superusers automatically retain full access.

The first superuser is created locally with `python manage.py createsuperuser` (use the virtual-environment Python). Existing superusers can create Admin accounts and, if superuser themselves, additional Superuser accounts from **Manage Website → User Accounts & Permissions**. Approved members can create their own member login using membership number and registered phone number.

The Manage Website hub provides add/edit workflows for current EXCO, the three past leadership offices, About/social links, announcements, gallery, downloads, meeting minutes, careers, awards and finance assessments.

See `CHANGELOG_V9.md` for Version 9 additions and setup details.

### First administrator
After the first successful local build, create the first Superuser using `.venv\Scripts\python.exe manage.py createsuperuser`. On Railway, use `railway run python manage.py createsuperuser` from a logged-in/linked project terminal. Sign in, then use **Manage Website → Create Admin / Superuser** to create additional staff accounts. Admin users are assigned to the `Admin` group, which is refreshed by `ensure_admin_group`.

### Member self-service login
After the Secretary and Chairman approve an application and a membership number is assigned, the member can choose **Create Member Login** and verify with the membership number and the phone number already registered on the membership record.

## E-Voting navigation (V10)
The public navigation includes E-Voting, opening `/elections/`. Staff can manage elections and nominations from the E-Voting page or Django Admin. No database migration is required.


## 12. Repair for `Unknown column 'portal_sitesettings.about_title'`
If the homepage reports `OperationalError (1054): Unknown column 'portal_sitesettings.about_title'`, the existing MariaDB `portal_sitesettings` table is older than the current `SiteSettings` model. The data table exists, but the content-editor columns have not yet been added. Version 11 includes the idempotent management command `ensure_site_settings_schema`, which checks the existing table and adds only missing content/social/anthem columns through Django's schema editor. It does not drop the table or delete existing SiteSettings records.

After extracting this version, copy your existing `.env` into the project folder, run `build.bat`, and allow the new final build step to run. Railway startup also runs this command after migrations. Back up the database before applying any schema changes. If you start Django manually without using the build process, run:

```bat
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py ensure_site_settings_schema
.venv\Scripts\python.exe manage.py runserver
```

## Version 12 – member login and content forms
The missing Create Member Login template is now included. The Website Management dashboard now opens dedicated forms for announcements, downloads, careers and awards instead of linking to Django Admin add pages. Admin/Superuser account creation is separate from member login creation. See `CHANGELOG_V12.md`.


## Initial Superuser account (important)
The `ensure_admin_group` setup step creates or updates a **permission group only**. It does not create a login account and does not set a username or password.

On the first successful `build.bat` run, the build now checks whether any Django Superuser exists:
- If none exists, it runs Django's interactive `createsuperuser` command and asks for username, email and password. Password input is hidden.
- If a Superuser already exists, it does not create another one or change existing credentials.

To create another Superuser later, run `create_superuser.bat`. It interactively requests the credentials. No default username/password is generated.

The website's **Create Admin / Superuser** form is for an already authenticated Superuser (or Admin creating an Admin). It is not the bootstrap method for the very first Superuser.

## 14. Dedicated Thrift Management

Thrift is a separate financial subsystem and is no longer created or collected through the general Association dues/levy assessment screen.

- **Team appointment:** An Association Admin, Chairman or Secretary can appoint system users as Thrift Committee Chairman, Thrift Committee Secretary or Committee Member from **Appoint Thrift Team**. Appointments can be changed or deactivated. These Association officers do not gain access to thrift operations merely because they appoint the team; only active appointed team members can open Thrift Management.
- **Scheme rules:** The team sets the fixed value of one share, the annual dividend cut-off month, the maximum dividend admin commission percentage, and separate member/non-member monthly interest and loan admin-fee percentages. A monthly commitment must be an exact multiple of the fixed share value. For example, a ₦1,000 share value makes a ₦5,000 monthly contribution equal to 5 shares.
- **Thrift member registration:** A separate registration captures name, phone, bank, account number and proposed monthly payment. New registrations and proposed contribution changes remain pending until the Thrift Committee Chairman approves them. A change does not replace the current monthly amount until approval.
- **Thrift payments:** Members can submit Paystack online payments or bank/transfer evidence (receipt upload, teller/reference or pasted alert message). The committee can record cash received at meetings. Bank/transfer submissions are credited only after separate approval by both the Thrift Committee Chairman and Secretary. Successful Paystack transactions are gateway-verified. Approved payments are allocated chronologically to the earliest unpaid or part-paid contribution month, then forward. Thus arrears are filled before later months. Each allocation is separately retained in the payment audit trail.
- **Registers:** The financial member register shows name, phone, bank/account, monthly payment, number of shares and total credited contributions. The payment register shows member, payment date, amount, method and approval status. Each register can be exported to Excel.
- **Loans:** Each loan stores the member/non-member category, principal, the applicable monthly interest rate, admin-fee rate and computed admin fee. Loan repayments separately record principal and interest. Principal payments reduce principal; interest-only payments leave principal unchanged. At each monthly second-Sunday cycle, any unpaid interest is capitalised into principal before the next month's interest is calculated. Current balances and paid-off loans remain visible to the team.
- **Second-Sunday processing:** The Thrift Management dashboard processes any due second-Sunday accruals when opened. For reliable scheduled processing even when nobody visits the dashboard, configure a Railway Cron/worker or server scheduler to run `python manage.py process_thrift_monthly` daily. The command is idempotent and only creates missing second-Sunday snapshots.
- **Dividend:** The team records other thrift income as it is received. For the selected year, the system automatically totals other income, loan admin fees from loans disbursed that year, and interest received through loan repayments. The team enters any additional income and total expenditure. The system calculates the maximum commission from the configured percentage. The team may enter a lower commission, but cannot exceed that ceiling. Distributable income is gross income less expenditure and the commission actually entered. The result is divided by eligible shares; each eligible member's dividend is per-share value multiplied by their shares. A member who has not fully contributed every month through the cut-off receives no dividend for that run but retains their savings. The printable schedule includes name, bank account, shares, dividend and eligibility.
- **General Downloads:** The team can upload a payment schedule or thrift report into the general Downloads library. These marked thrift files are hidden from active Thrift Committee members and served through a permission-checking download view for other users.
- **General finance separation:** Thrift transactions are stored in dedicated thrift tables. They do not appear as general Association dues/levy assessments, receipts or financial report totals.

Before going live, set the Paystack keys in the environment, test with Paystack test keys, appoint the committee roles, set the share value and rates, and take a database backup. Run the local build/migration process or deploy the image so Django creates the new thrift tables. Test the arrears allocation, dual approval, member/non-member loan rates, second-Sunday compounding and dividend cut-off using test records before using real funds.


## 8. GitHub, Railway and database deployment (Windows)

- Run `push_to_github.bat` to push this existing project to its configured GitHub `origin`. The script preserves the existing repository URL and branch identity; it does not rename the repository.
- Run `deploy_railway.bat` to deploy to the existing Railway project using the Railway account already signed in on that computer. If this folder is not linked, select the existing project when prompted. Do not choose a new project. The script does not rename the Railway project or service.
- Run `deploy_uniben_table_to_railway.bat` to copy the `uniben_alumni_table` table from local MariaDB to the already-existing Railway MySQL database. Enter the connection details when prompted. Passwords are hidden and are not saved. The destination database must already exist.
- Choose **Replace** to replace records in that one destination table, or **Append** to add records. Review the destination database and table carefully before confirming. Keep a database backup before replacing production records.
