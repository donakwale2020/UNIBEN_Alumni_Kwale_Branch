# Version 32 – Member Registration Approval Action

- Removed the explanatory template comment/label above the public Payments navigation link; the payment link itself remains unchanged.
- Added an inline **Approve** action on each pending member row in Membership Registration.
- The action is shown to Admin, Superuser, Chairman and Secretary only.
- Approval is POST-only, CSRF-protected, permission-checked server-side and transactionally records both Chairman and Secretary approval fields before activating the member.
- Approval actions are recorded in the audit trail.
- Existing registration list limit (first 100, newest first) and all other modules are retained.
