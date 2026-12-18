# V64 – Persistent receipt and evidence storage

- Explicitly configured Django's default file storage to write beneath `MEDIA_ROOT`.
- Railway receipt uploads now use `/data/media` when the service variable
  `MEDIA_ROOT=/data/media` is configured and the persistent volume is mounted at `/data`.
- Existing upload subfolders and database file references are retained.
- Added `RAILWAY_RECEIPT_MEDIA_STORAGE.md` with deployment configuration steps.
