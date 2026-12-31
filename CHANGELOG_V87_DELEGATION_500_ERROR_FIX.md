# Version 87 – delegation endpoint 500-error repair

- Hardened the delegation endpoint against legacy Executive rows with missing or stale member links. The view now resolves the linked Member and login safely instead of dereferencing a potentially missing related object.
- The delegation page receives an explicit `target_user` context value and no longer dereferences `target.member.user` in the template.
- Grant/revoke operations now use the dedicated `Delegated Chairman` and `Delegated Secretary` groups, matching the portal's delegated-permission checks. They no longer add the full Chairman/Secretary groups to the recipient.
- The selected scope is retained after grant/revoke and when the target officer is not linked to a member login.
- Database group changes are wrapped in an atomic transaction.
- No database schema migration is required.
