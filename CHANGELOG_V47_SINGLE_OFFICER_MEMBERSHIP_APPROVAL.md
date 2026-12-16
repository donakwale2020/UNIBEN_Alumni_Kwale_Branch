# Version 47 – Single-officer membership approval

- A single approval by any one of Admin, Superuser, Chairman or Secretary now activates a member registration.
- The portal approval action records the approval and immediately sets the membership status to `ACTIVE`.
- The Django admin bulk actions for Admin/Superuser, Chairman and Secretary now all apply the same single-officer approval rule; no second officer approval is required.
- Group matching for Chairman and Secretary is case-insensitive and tolerates spaces, underscores and hyphens.
- Legacy registrations left as `PENDING` with either the Chairman or Secretary approval flag set are automatically promoted to `ACTIVE` when the registration or member sign-up pages are opened.
- Existing membership numbers, member records, database tables and migrations are unchanged.
