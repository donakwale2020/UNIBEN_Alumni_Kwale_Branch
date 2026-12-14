# Version 39 – Single-Authority Membership Approval for Sign-Up

- Membership sign-up now accepts any member whose `portal_member.status` is `ACTIVE`.
- It no longer requires both `chairman_approved` and `secretary_approved` flags to be true. An ACTIVE status is treated as confirmation that an authorised approval has been completed by the Chairman, Secretary, or Admin.
- Name matching continues to use `portal_member.full_name` and remains case-insensitive and order-independent.
- Registered phone verification remains compulsory. Phone comparison now ignores spaces and punctuation and recognises equivalent Nigerian local (`080...`) and international (`+23480...`) formats.
- Members who are not ACTIVE, already linked to a login account, or whose name/phone do not match remain ineligible.
- No database schema migration is required.
