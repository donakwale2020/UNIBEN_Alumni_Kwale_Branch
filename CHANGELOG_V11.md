# Version 11 – SiteSettings database compatibility fix

- Added `ensure_site_settings_schema` to detect and add missing SiteSettings content, social-media and anthem columns to an existing MariaDB database.
- Added the schema repair command as the final resumable step in `build.bat`.
- Added the same repair command to Railway/Docker startup after migrations.
- Existing SiteSettings records are preserved; the command only adds absent columns and is safe to run repeatedly.
- Addresses the uploaded error: `Unknown column 'portal_sitesettings.about_title' in 'SELECT'`.
