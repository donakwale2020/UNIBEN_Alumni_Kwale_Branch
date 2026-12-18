# Version 70 – Assigned Role and EXCO Position Priority

- Updated membership-card position resolution.
- The executive role assigned to the user's account remains the primary source.
- If no executive account role is assigned, the system now looks up the member in the active Executive register and uses the position entered during EXCO creation. Name matching is case-insensitive and ignores the order of name components.
- If neither source provides a position, the card displays **Member**.
- No database migration is required; the existing Executive and Member records are used.
