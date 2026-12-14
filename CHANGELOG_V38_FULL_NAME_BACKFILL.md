# Version 38 – Backfill Missing Full Names Before Search

- Added a safe backfill routine that checks `portal_member` for blank `full_name` values before member name searching begins.
- For each legacy/imported record with a blank `full_name`, the routine constructs the canonical name from `first_name`, `other_name`, and `surname`, in that order, omitting blank components.
- Existing nonblank `full_name` values are not overwritten.
- The backfill runs before membership sign-up matching (GET and POST) and before the member directory search.
- No schema migration is required.
- If all three structured name fields are blank, the routine cannot infer a name and leaves `full_name` blank; such records need their member details corrected.
