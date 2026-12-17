RAILWAY MEMBER PHOTOGRAPH / MEDIA DISPLAY

The application serves uploaded media from MEDIA_ROOT at /media/ and supports a
configurable persistent directory through the MEDIA_ROOT environment variable.
For Railway, attach a Volume to the web service and mount it at /app/media, then
set MEDIA_ROOT=/app/media in the service Variables. Redeploy after mounting.
This is important because files stored on a container's temporary filesystem
may disappear when Railway replaces or redeploys the container.

The application keeps the existing image field paths in the database. Existing
photographs will display when their corresponding files are present in the
configured media volume. If previous uploads were stored only on an old
ephemeral container and were not copied to persistent storage, those image
files must be uploaded/copied again; a database path alone cannot reconstruct
the image bytes.

Member sign-up now uses the registered member's database ID from a dropdown.
Only ACTIVE members without a linked user account are listed. The registered
phone number is still checked against the selected record.
