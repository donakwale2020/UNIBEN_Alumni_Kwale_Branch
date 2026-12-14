# Version 12 – Member login and website upload forms

- Added the missing `portal/create_member_account.html` template with membership number, registered phone, username, create-password and confirm-password fields.
- Added a separate, explicit Admin/Superuser account creation form. A Superuser option is shown only to an already authenticated Superuser; Admins cannot promote themselves to Superuser.
- Added frontend upload forms for Announcements, Downloads, Careers and Awards.
- Replaced the Website Management dashboard's direct Django Admin add links with the new frontend forms.
- Added dedicated routes for each content upload form.
- Upload forms use multipart encoding and CSRF protection, and uploads are attributed to the signed-in administrator in the audit trail.
- Admin and Superuser access is enforced server-side; unauthorised users cannot submit these forms by manually entering URLs.
- No new database tables are required for these forms; they use existing Announcement, DownloadItem, EmploymentOpportunity and AlumniAward models.
