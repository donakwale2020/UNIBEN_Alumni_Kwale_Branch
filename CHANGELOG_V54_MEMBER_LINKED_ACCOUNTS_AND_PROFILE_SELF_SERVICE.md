# Version 54 — Member-linked accounts and profile self-service

- Staff Account creation and User & Permissions now require selecting a registered member by full name.
- If the selected member already has a linked login, the existing account is reused and its access is updated; a second login is not created.
- New staff or permission-managed accounts are linked directly to the selected Member record.
- Member dashboard now links to a complete read-only view of the member's registration details and to password change.
- Added authenticated password-change workflow using Django's built-in password validation and session handling.
- Corrected MEDIA_URL to an absolute `/media/` path and added a media-serving route so uploaded member photographs resolve when opening member records on the Railway deployment.
- No database schema migration is required; the existing Member.user one-to-one relationship is used.
