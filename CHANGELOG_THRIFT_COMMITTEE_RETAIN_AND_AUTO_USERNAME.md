# Thrift Committee Retention and Automatic Login Usernames

- Existing approved Thrift registrations and committee appointment records are retained; changing the Chairman or Secretary no longer deactivates the previous office-holder's appointment. The previous office-holder remains an active Committee Member.
- Committee login creation now derives the username from the selected appointment: `chairman`, `secretary`, or the next sequential `memberN` username.
- The selected appointee name is displayed first, followed by a read-only generated-username preview. The server independently derives and validates the username; it does not trust a browser-supplied username.
- Existing Association/Thrift member accounts are not overwritten when separate committee access is created.
