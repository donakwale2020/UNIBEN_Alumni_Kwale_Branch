# Version 55 – Executive role uniqueness and account permission management

- Enforced a single account holder for Chairman, Secretary, Treasurer and Financial Secretary roles.
- When assigning an occupied executive role, the administrator is shown a confirmation step.
- Confirmed replacement transfers the outgoing account's complete group memberships and direct user permissions to the incoming account, then clears those role/permission assignments from the outgoing account. The outgoing login is retained and is not deleted.
- Added existing-account selection to User Account & Permission. Admin, Superuser and Chairman can select any account and add or reduce its groups/roles and direct permissions.
- Existing member-linked accounts continue to be reused; new accounts must be linked to a registered member.
- Added audit logging for account permission changes and role replacement.
