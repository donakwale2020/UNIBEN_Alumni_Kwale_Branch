UNIBEN ALUMNI KWALE BRANCH – RECEIPT UPLOAD STORAGE

All uploaded files use Django's default FileSystemStorage rooted at MEDIA_ROOT.
Receipt/evidence fields are stored in subfolders under that root, for example:
- payment_evidence/YYYY/MM/
- thrift/evidence/YYYY/MM/
- thrift/loan_repayments/YYYY/MM/
- expenditure_evidence/YYYY/MM/

RAILWAY CONFIGURATION
1. Add a Railway Volume to the web service.
2. Set the volume mount path to: /data
3. Set the Railway service variable:
   MEDIA_ROOT=/data/media
4. Redeploy the service.

The application creates the /data/media directory when it starts, provided the
mounted volume is writable. Uploaded files persist across deployments because
they are written to the mounted volume, not the temporary application filesystem.

LOCAL DEVELOPMENT
If MEDIA_ROOT is not set, uploads remain under the project's local media/
directory. Existing upload_to subfolders are preserved.

IMPORTANT
Do not create a second volume or a second media directory if the existing
Railway volume is already mounted at /data. The intended upload location is
/data/media inside that volume. Existing database records keep their relative
file paths; this change does not delete or migrate existing uploaded files.
