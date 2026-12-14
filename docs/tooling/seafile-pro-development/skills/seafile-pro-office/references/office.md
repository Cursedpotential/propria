# Office, thumbnails and optional extensions

Use ONLYOFFICE as the first Office integration. Add the release-matched document server Compose file, verify its public browser URL and configure the matching Seafile settings in the persistent Seahub configuration. In the 13.0 integration the documented knobs include `ENABLE_ONLYOFFICE`, `ONLYOFFICE_APIJS_URL`, `ONLYOFFICE_JWT_SECRET`, `ONLYOFFICE_FILE_EXTENSION` and `ONLYOFFICE_EDIT_FILE_EXTENSION`. Follow the selected template for route, JWT and header wiring. Trace three connections independently: browser to document server, document server to document download/callback, and Seafile to any required Office health endpoint. Validate proxy headers and media origin, then edit and close a DOCX and verify persisted contents via a new download. Repeat for XLSX and PPTX. Test a read-only share separately.

Collabora/WOPI is a documented alternative. If chosen, use release-matched discovery, allow only the intended WOPI host, verify save callbacks and use the same persistence tests. SeaDoc is a separate editor and may be wired with its own route and JWT. The notification service serves real-time updates and needs the release-specific upgrade route where documented.

Add the thumbnail server fragment. Use the release's direct proxy route, keep the image, PDF and video workers reachable to their dependencies, and use the documented persistent cache. On 13.0 the video thumbnail switch is `ENABLE_VIDEO_THUMBNAIL`. Check the 14.0 changes before porting thumbnail settings. Test an image, PDF and video through the real HTTPS route, including an authorized and denied request. Inspect thumbnail queue and cache state before clearing jobs. Distinguish previews from Office editing and indexing.

- [ONLYOFFICE](https://manual.seafile.com/13.0/extension/only_office/)
- [Thumbnail server](https://manual.seafile.com/13.0/extension/thumbnail-server/)
- [Release changes](https://manual.seafile.com/14.0/upgrade/upgrade_notes_for_14.0.x/)
