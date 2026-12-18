# Version 71 – EXCO registered-member linking, photographs and biography display

## Changes
- Repaired literal `\\n` artefacts in the User Permissions page and added name sanitisation for member names and linked login first/last names so pasted line-break escape sequences do not appear in surname displays.
- EXCO registration now selects from active registered members rather than accepting a manually typed name.
- Selecting a member pulls the canonical full name, email, phone, membership number, graduation year, course, certificate and address from the member record. The linked member is saved on the EXCO record.
- Added three photograph sources: the member's existing profile photograph, an image selected from the device, or a new camera capture. Camera capture writes the captured image into the upload field before form submission.
- Biography is a multiline text area that accepts ordinary device clipboard paste.
- Chairman biography is enabled and published by default. For every other EXCO member, the biography editor is optional and public biography display remains off unless an authorised administrator checks the display option.
- All active EXCO members continue to display their photograph, name and position; non-Chairman biographies remain hidden unless explicitly enabled. Chairman biography displays by default.
- Added a safe runtime schema extension for the new nullable member link and biography visibility flag, compatible with the project's existing unmigrated-table deployment approach.

## Deployment note
The application adds the two new Executive columns automatically when a page first accesses the EXCO register, public leadership pages, homepage or membership card. Deploy the complete project folder/ZIP, then visit the site. Camera access requires HTTPS or localhost.
