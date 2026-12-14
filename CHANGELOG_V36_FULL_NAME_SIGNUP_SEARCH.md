# Version 36 – Full-name based member search and sign-up

- Membership sign-up now matches the submitted name exclusively against `portal_member.full_name`.
- Name matching is case-insensitive and normalises leading, trailing and repeated spaces in both the submitted name and legacy stored values.
- Registered phone number and existing approval/account checks remain in force.
- Member directory name searches continue to use `full_name`; membership number and graduation-year searches remain available.
- Updated the sign-up page instructions to explain that the complete registered name is required.
- No database schema change or migration is required.
