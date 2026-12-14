# Version 9 – Website content management, leadership forms and financial navigation

## Leadership
- Added an administrator-only Serving EXCO management page with add, edit and delete.
- Each serving officer record includes name, position, photograph, biography, contact details and tenure years.
- Photograph can be selected from a file or captured through the browser camera. Camera capture requires HTTPS (or localhost).
- Added Past Leadership management restricted to Past Chairman, Past Vice Chairman and Past Secretary, with start/end years, photograph and editing.
- Public leadership archive now displays only those three former offices.
- EXCO archiving moves only Chairman, Vice Chairman and Secretary records to the public historical archive. Other outgoing EXCO members are deactivated but not listed as past officers.

## Website content management
- Added Manage Website dashboard with links to add announcements, gallery photographs/videos, downloads, minutes, careers and awards using the corresponding Django forms.
- Added editable About title/text, mission, vision, Chairman's message, logo, branch contact details and social media handles (WhatsApp, Facebook, Instagram, X, LinkedIn, YouTube and TikTok).
- Added social links to the website footer.

## Accounts and permissions
- Approved members can create their own login using membership number and registered phone number after both required approvals are complete.
- Added Admin/Superuser account creation page. An existing Admin can create another Admin; only an existing Superuser can create a Superuser.
- Added `ensure_admin_group` management command. It creates/updates the Admin group with all portal model permissions and Django User/Group permissions.
- Local build and Railway startup run this command.
- Initial Superuser is created with `python manage.py createsuperuser`.

## Finance navigation
- Added a visible Payments & Thrift link for authenticated members.
- Added Finance Management link for staff administrators.
- Added a Create dues/levy/thrift assessment shortcut.
- Staff without a member profile are redirected from the personal finance portal to branch financial reports if they are Admin/Superuser.
- Online Paystack payments still require valid Railway/local environment keys and member-specific assessments.

## Database
- New SiteSettings fields are managed through Django migrations. Run `makemigrations portal` and `migrate` through `build.bat` or the Railway Docker release process.
- Existing data is not dropped by these migrations.
