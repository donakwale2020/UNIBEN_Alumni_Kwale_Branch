# Version 37 – Canonical and Order-Independent Member Name Handling

- `portal_member.full_name` is now written in the canonical order: `first_name`, `other_name`, `surname`, with blank components omitted.
- The Member model keeps `full_name` synchronised when structured name fields are saved through `update_fields`.
- Membership sign-up compares name tokens from `full_name` without regard to token order. For example, “Mike Chime Adoh” and “Adoh Chime Mike” match the same full name when the registered phone number and approval requirements also match.
- Member directory name search uses the same order-independent full-name matching. Membership-number and graduation-year searches remain available.
- No database schema migration is required. Existing rows are normalised to canonical name order the next time the member record is saved; a one-time data backfill can be run if immediate normalisation of every existing row is required.
