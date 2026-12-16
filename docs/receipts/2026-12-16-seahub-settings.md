# Seahub settings review

The running container is Seafile Pro 13.0.32. Django settings were evaluated with the active Gunicorn environment and checked against the installed consumers. For settings with a Constance entry, the live database had zero matching rows and the resolved value was the Constance default. `*` below denotes a Constance-managed setting. Values that would expose instance configuration are summarized.

| Setting | At inspection | Disposition |
|---|---|---|
| Email notifications | SMTP defaults with localhost:25, no relay credentials | Configure the intended relay and test delivery before relying on account notices. |
| `CACHES` | Django RedisCache | Keep Redis. File cache and Memcached are alternatives with no migration need. |
| `ALLOWED_HOSTS` | wildcard | Use the exact deployed HTTPS hostname after checking health probes and internal callers. |
| `CSRF_COOKIE_SECURE` | False | Enable for the HTTPS deployment after checking browser login and uploads. |
| `CSRF_COOKIE_SAMESITE` | Lax | Keep Lax for normal external navigation and prospective SSO. Strict needs browser workflow validation. |
| `CSRF_TRUSTED_ORIGINS` | empty | Leave empty for same-origin use. Add exact HTTPS origins only if cross-origin forms or the proxy require them. |
| `ENABLE_SIGNUP` \* | False | Keep off for private use. |
| `ACTIVATE_AFTER_REGISTRATION` \* | True | Keep while signup is off. |
| `SEND_EMAIL_ON_ADDING_SYSTEM_MEMBER` | True | Keep. Verify real mail delivery before relying on it. |
| `SEND_EMAIL_ON_RESETTING_USER_PASSWD` | True | Keep. Verify real mail delivery before relying on it. |
| `NOTIFY_ADMIN_AFTER_REGISTRATION` | False | Keep off while signup is off. |
| `LOGIN_REMEMBER_DAYS` \* | 7 | Keep the existing remembered-login window. |
| `LOGIN_ATTEMPT_LIMIT` \* | 5 | Keep at five unless there is a reason to show CAPTCHA sooner. |
| `FREEZE_USER_ON_LOGIN_FAILED` \* | False | Keep off to avoid unauthenticated lockout. |
| `USER_PASSWORD_MIN_LENGTH` | Unset | Comment-only in installed Python. The live validator scores password strength. |
| `USER_PASSWORD_STRENGTH_LEVEL` | Unset | No installed Python consumer located. Use USER_STRONG_PASSWORD_REQUIRED. |
| `USER_STRONG_PASSWORD_REQUIRED` \* | False | Consider enabling for new or changed local passwords. Installed validator uses strength score 6 with this on and 4 with it off. |
| `FORCE_PASSWORD_CHANGE` \* | True | Keep on for administrator-issued passwords. |
| `SESSION_COOKIE_AGE` | 86400 s / 24 h | Keep 24 hours. |
| `SESSION_EXPIRE_AT_BROWSER_CLOSE` | False | Keep unless browser-close sign-out is desired. |
| `SESSION_SAVE_EVERY_REQUEST` | False | Keep off to avoid saving a session on each request. |
| `ENABLE_WIKI` | True | Available. Keep current behavior. |
| `ENABLE_WEBDAV_SECRET` | True | Keep if the separate WebDAV credential is used. Verify actual clients before changing. |
| `WEBDAV_SECRET_MIN_LENGTH` | 1 | Raise to at least 8 if retaining WebDAV secrets. Validate the create/change flow. |
| `WEBDAV_SECRET_STRENGTH_LEVEL` | 1 | Keep pending a WebDAV credential policy. |
| `ENABLE_FORCE_2FA_TO_ALL_USERS` | False | Leave off until 2FA is enabled, enrollment and recovery verified, and enforcement approved. |
| `ENABLE_REPO_SNAPSHOT_LABEL` | False | Enable only if the owner wants named snapshots. |
| `ENABLE_ENCRYPTED_LIBRARY` \* | True | Keep available. |
| `ENCRYPTED_LIBRARY_VERSION` | 2 | Keep the existing format unless encrypted library client compatibility is tested. |
| `REPO_PASSWORD_MIN_LENGTH` \* | 8 | Keep the 8-character minimum. |
| `SHARE_LINK_FORCE_USE_PASSWORD` \* | False | Consider enabling for external links. This flag also covers upload links. |
| `SHARE_LINK_PASSWORD_MIN_LENGTH` \* | 10 | Keep 10, which exceeds the example minimum. |
| `SHARE_LINK_PASSWORD_STRENGTH_LEVEL` \* | 1 | Choose with the external-link password policy. |
| `SHARE_LINK_EXPIRE_DAYS_DEFAULT` | 0 | Choose a default only with an external link policy. Zero leaves expiry optional. |
| `SHARE_LINK_EXPIRE_DAYS_MIN` | 0 | Keep zero unless a mandatory minimum is wanted. |
| `SHARE_LINK_EXPIRE_DAYS_MAX` | 0 | Choose a maximum only with an external link policy. |
| `UPLOAD_LINK_EXPIRE_DAYS_DEFAULT` | 0 | Choose with the external upload policy. Zero leaves expiry optional. |
| `UPLOAD_LINK_EXPIRE_DAYS_MIN` | 0 | Keep zero unless a mandatory minimum is wanted. |
| `UPLOAD_LINK_EXPIRE_DAYS_MAX` | 0 | Choose with the external upload policy. |
| `SHARE_LINK_LOGIN_REQUIRED` | False | Enable only if all recipients have accounts. Test intentional external sharing. |
| `ENABLE_WATERMARK` | False | Enable if browser-preview watermarking is wanted. Verify supported viewers. |
| `DISABLE_SYNC_WITH_ANY_FOLDER` \* | False | Keep existing sync behavior. |
| `ENABLE_REPO_HISTORY_SETTING` \* | True | Keep current user control unless a retention policy changes it. |
| `ENABLE_SHARE_TO_ALL_GROUPS` \* | False | Keep off to limit group discovery and sharing scope. |
| `ENABLE_USER_CLEAN_TRASH` \* | True | Review with collection retention before changing user permissions. |
| `ENABLE_SHARE_LINK_REPORT_ABUSE` | False | Keep off for a private deployment unless recipients need the reporting UI. |
| `FILE_PREVIEW_MAX_SIZE` | 31457280 B / 30 MiB | Keep 30 MiB. Large exports stay available through download. |
| `TEXT_PREVIEW_EXT` \* | 43 extensions | Keep the existing allowlist or add only named formats. |
| `THUMBNAIL_IMAGE_SIZE_LIMIT` | 30 | Keep 30 MB. |
| `ENABLE_VIDEO_THUMBNAIL` | False | Keep off unless needed. Installed Python still references the flag. |
| `THUMBNAIL_VIDEO_FRAME_TIME` | 5 | Installed thumbnail code still passes this to FFmpeg. Leave at five seconds while thumbnails are off. |
| `THUMBNAIL_ROOT` | Seahub data / thumbnail | Keep the existing Seahub data thumbnail path. |
| `THUMBNAIL_SIZE_FOR_ORIGINAL` | 1024 | Keep 1024. |
| `CLOUD_MODE` | False | Keep off on this private instance. |
| `ENABLE_GLOBAL_ADDRESSBOOK` | True | Consider disabling if users should only discover permitted contacts. |
| `ENABLE_ADFS_LOGIN` | False | Keep off without an ADFS deployment. |
| `DISABLE_ADFS_USER_PWD_LOGIN` | False | Keep off to preserve current sign-in. |
| `ENABLE_KRB5_LOGIN` | Unset | Consumers default to false when unset. Keep unless Kerberos is deployed. |
| `ENABLE_SHIBBOLETH_LOGIN` | Unset | No installed Python consumer located. |
| `CLIENT_SSO_VIA_LOCAL_BROWSER` \* | False | Useful if client SSO is configured and browser enrollment is tested. |
| `CLIENT_SSO_UUID_EXPIRATION` | Unset | No installed Python consumer located. |
| `SERVICE_URL` | configured | Keep the environment-derived HTTPS origin. The file server URL also uses the same canonical HTTPS hostname. |
| `ENABLE_SETTINGS_VIA_WEB` | True | Keep web administration enabled unless choosing a file-managed-only policy. Zero matching database overrides at inspection. |
| `TIME_ZONE` | Etc/UTC | Keep Etc/UTC unless a display timezone is requested. |
| `LANGUAGE_CODE` | en | Keep English. |
| `LANGUAGES` | 30 built-in locales | Keep the built-in 30 locales unless a smaller picker is requested. |
| `SITE_NAME` \* | Seafile | Set only if branding is requested. |
| `SITE_TITLE` \* | Private Seafile | Set only if branding is requested. |
| `SITE_ROOT` | / | Keep root to preserve public URLs. |
| `MAX_NUMBER_OF_FILES_FOR_FILEUPLOAD` | 1000 | Keep 1,000 unless changing the bulk upload limit is requested. |
| `SHARE_LINK_EMAIL_LANGUAGE` | empty | Keep user language. Only the setting declaration was found in installed Python. |
| `UNREAD_NOTIFICATIONS_REQUEST_INTERVAL` | 180 | Keep 180 s. Only the setting declaration was found in installed Python. |
| `ENABLE_DELETE_ACCOUNT` | True | Consider disabling self-deletion if needed for retention. Confirm policy before changing. |
| `ENABLE_UPDATE_USER_INFO` | True | Keep current account profile editing. |
| `ENABLE_CHANGE_PASSWORD` | True | Keep on for local accounts. The attachment gives both False and True. |
| `ENABLE_GET_AUTH_TOKEN_BY_SESSION` | False | Keep off unless browser-session token issuance is explicitly required. |
| `LOGOUT_REDIRECT_URL` | None | Keep unset unless an SSO logout URL is deployed. |
| `ENABLE_TERMS_AND_CONDITIONS` \* | False | Enable only with actual terms and an approved prompt policy. |
| `ENABLE_TWO_FACTOR_AUTH` \* | False | Consider optional enrollment first. Verify enrollment and recovery before forcing it. |
| `LIBRARY_TEMPLATES` | Unset | Leave unset until real templates are requested. |
| `ENABLE_SHOW_CONTACT_EMAIL_WHEN_SEARCH_USER` | False | Keep off. |
| `SHOW_TRAFFIC` | True | Keep current profile display. |
| `ENABLE_SYS_ADMIN_VIEW_REPO` | False | Keep off for least-privilege access. |
| `ENABLE_SHARE_LINK_AUDIT` | False | Keep off. Only the setting declaration was found in installed Python. |
| `ENABLE_UPLOAD_LINK_VIRUS_CHECK` | False | Enable only with a running scanner and verified upload behavior. |
| `VIRUS_SCAN_NOTIFY_LIST` | Unset | Set only alongside a tested scanner and configured mail delivery. |
| `REST_FRAMEWORK` | ping 3000/min, anonymous 60/min, user 3000/min, ZIP 10/min, Unicode JSON false | Keep the built-in configuration, including the ZIP throttle. Tune specific rate scopes only after actual 429 evidence. |
| `REST_FRAMEWORK_THROTTING_WHITELIST` | [] | Keep empty unless a trusted proxy and source-IP handling are verified. |
| `seahub_custom_functions/__init__.py` and `custom_search_user` | Module absent | Installed search endpoint imports this optional hook. Add only for a specified directory visibility rule. |
| `seahub_custom_functions/__init__.py` and `custom_get_groups` | Module absent | Installed share endpoint imports this optional hook. Leave absent without an approved group expansion rule. |

File-managed changes need a controlled restart of the deployed Seahub service. Python bytecode deletion was unnecessary for this inspection. The following deployment changes supersede the initial readings.


## Live changes on December 16

- The deployed Gunicorn settings now report Propria Files as the title, secure CSRF cookies, named library snapshots and WebDAV secrets enabled. A dedicated WebDAV credential is in the broker secret store. The same existing user authorizes file operations through one Filestash MCP connection. Resetting that user’s WebDAV secret requires rotating the broker binding.
- The preview list inherits the installed extensions and adds JSONL, NDJSON, TSV, YAML, SRT and VTT. The running settings include JSONL. Individual previews and the snapshot label control still need browser acceptance.
- The existing Dragonfly service remains the cache. Seafile runs Elasticsearch 8.19.26 with a 2 GiB container budget, no host port and a private Compose network shared with Seafile. The four Seafile indexes use automatic replica expansion from zero to one on this single node. Keep independent backups. The search service returned the same receipt by filename and by a body-only term. The operations library and existing provider metadata stayed in place.
- The existing native WebDAV listener required the actual MariaDB port in the shared environment. After deployment the Filestash MCP saved and read back a receipt via WebDAV and SeaDrive reopened it via FUSE. No direct database edits were used to create the library entry.
- SeaSearch was superseded by the owner’s Elasticsearch selection. The earlier SeaSearch data directory was left intact. No search migration of the Holdings corpus, SurrealDB vectors or application documents was made.

[Seahub configuration](https://manual.seafile.com/13.0/config/seahub_settings_py/) · [WebDAV](https://manual.seafile.com/13.0/extension/webdav/) · [Elasticsearch integration](https://manual.seafile.com/13.0/setup/use_elasticsearch/)
