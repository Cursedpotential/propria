# Filestash Drive and local storage access · December 14, 2026

The existing private Filestash Holdings tree lists **Google Drive salem85**, **Desktop share**, and **Probata exchange** as distinct working sources. The retained Salemnet and Salemnma entries still need account consent. B2 was removed from the active DAV tree. Historical provider roots, original files, and source references were preserved.

## Live file verification

Filestash's native `ls` and `cat` calls through the private ContextForge `holdings-read` endpoint returned HTTP 200 without JSON-RPC or tool errors for all three working sources. The underlying authenticated DAV listing independently confirmed the entry counts. The checks read existing files in full and hashed their bytes without printing their contents.

| Filestash source | Entries at source root | Bytes read | SHA-256 | Independent comparison |
| --- | ---: | ---: | --- | --- |
| `/Google Drive salem85/` | 63 | 4,850 | `01d216ed345c3544ce1e15449f957160851947614eb898e18346dda1c00bc97e` | Existing Markdown file from Linode's Salem85 mount |
| `/Desktop share/` | 63 | 2,512 | `4a975e118b0f93dd2588226a977867903f8335e68fc7542c49ca20c42671ac43` | `README.md` on the Windows workstation |
| `/Probata exchange/` | 6 | 1,383 | `8af5c2358689238ce8147aacc56bb11556d1c4735066eff64b884210dd5b4a5e` | The existing Exchange API README on the Linode filesystem |

The native root listing returned the three working source labels and the two retained Drive labels. It contained no `B2 Holdings` entry. The independent external MCP check is recorded in the [storage tool server receipt](2026-12-14-storage-filestash.md).

## Existing configuration restored

- **Salem85.** Google's OAuth endpoint accepted the existing shared Platform API grant. Drive v3 returned the same root ID as the Holdings registration, identified it as owned by the authenticated Google user, and showed list and add capability. The broker's saved copy returned `invalid_grant`. The canonical grant was encoded in the broker's existing private `authorized_user` profile format for that same root. The prior profile and config were backed up under the root-only `provider-drives-before-20261215T005313Z` directory in `/data/probata/migration-20261209/filestash/`.
- **Desktop.** The existing `platform-workspace` SMB share maps to `E:\AI_Workspace\Projects\Propria`. Linode's CIFS client and the original mount options were restored with the previously authorized account, and the [systemd mount definition](../../modules/Probata/probata/deploy/linode/host/desktop-share.mount) was enabled at `remote-fs.target`. Both the live mount identity and existing protected stage security descriptor matched their saved fingerprints. The other Windows shares were outside this binding.
- **Exchange.** Its expected ext4 device, mounted filesystem root, UID and sticky mode matched the stored configuration. The live file operations had returned 503 before the restart and passed after it. The specific cause of the previous worker failure remains unverified.
- **Broker.** After checking for active transfers, the existing non-Coolify-managed Linode broker was restarted at `2026-12-15T00:53:13Z` to reload its startup provider configuration and bind the already-mounted SMB share. The container and image IDs matched before and after. The private Filestash gateway and authorization settings were retained.

Salemnet and Salemnma retained reader and writer grants both returned Google OAuth `400 invalid_grant` on refresh. Their folder names remain registered, with no usable nested listing demonstrated. Account consent for the existing apps is required to restore them. The authenticated Filestash browser sign-in and UI were outside this verification.
