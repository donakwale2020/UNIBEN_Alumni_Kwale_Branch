# Version 5 changes

## Membership registration
- Replaced the single full-name application field with Surname, Other Name and First Name.
- Kept `full_name` for compatibility with existing reports and member references; it is composed as First Name + Other Name + Surname.
- Phone number is compulsory; email is optional.
- Added address, date of birth, graduation year, course of study and certificate obtained.
- Added certificate choices (PhD, M.Phil, M.Sc, M.A, M.Eng, M.Tech, B.Sc, B.A, B.Eng, Others) with a required specification when Others is selected.
- Added all Nigerian states and FCT with a dependent Local Government of Origin selector.
- Added passport upload, mobile capture attribute and desktop webcam capture.
- Added 5 MB passport upload limit.
- Added explicit birthday-reminder opt-in. Public reminder displays day/month only.

## Approval workflow
- Added Secretary and Chairman approval flags, approver users and timestamps.
- New public applications always enter PENDING.
- Secretary approval must precede Chairman approval.
- Member status and membership number become ACTIVE/assigned only after both approvals.
- Added role-restricted single-record and batch admin actions.
- Added audit entries for application submission and each approval.
- Added Member view/change permissions to Secretary and Chairman groups.

## Database compatibility
- Added `ensure_member_registration_schema` to idempotently add missing new Member columns to an existing V4 database after migrations.
- Build, local run and Railway startup invoke the schema reconciliation command.
