# Detector rescan dry run, 2026-11-16

> _Byline: Claude Code · Opus 5.5 · 2026-11-16 (deploy-chain agent). Dry run only: `--apply` was NOT run; Matt reviews first._

## What ran

- Where: Platform API container `platform-api-rz41wqhpjfh1rj796ixvjhfs-20261116T143022` on ovh-app (100.72.169.40),
  image built from commit `5508cff18` (container env `SOURCE_COMMIT`; Coolify restart `ajew7etjjabqkqtotbavyfjm`, which
  rebuilt the image from main HEAD), Container Studio hosted workspace.
- `python -m propria_containerkit candidates rescan` (no `--apply`): 2026-11-16 14:50:48Z to 14:58:03Z, exit 3,
  stderr `container-studio: 16 container(s) blocked: sources do not resolve; their rows were left as they were`.
- A read-only detail run of the same function (`rescan_candidates(apply=False, examples=100000)`, with `engine.redetect`
  wrapped to record the new package IDs, which the CLI does not print): 15:00:51Z to 15:07:28Z. Its totals equal the CLI's.
- `python -m propria_containerkit candidates check-sources`: see its section below.
- Applied: `False`. Source files modified: `False`. Opening the workspace runs the Studio's idempotent schema DEFINEs, as every
  Platform API start does; no candidate row was written.

Configuration in force (from the run's own `configuration` block):

- prefixes: `{"vault-v1": "archive/vault/v1/"}`
- retired_prefixes: `{"consignatio/vault/v1/": "archive/vault/v1/"}`
- mount_aliases: `{"/mnt/b2-casevault": "/srv/openlist/b2/salem-data/archive/casevault", "/mnt/b2-vault-v1": "/srv/openlist/b2/salem-data/archive/vault/v1"}`
- roots: 253 (scan-root globs expanded under `/srv/openlist`)

## Totals

| Measure | Count |
|---|---|
| containers | 92 |
| rescanned | 0 |
| blocked_unresolved | 16 |
| skipped_adopted | 0 |
| skipped_detector_unchanged | 18 |
| packages_before | 1618 |
| packages_after | 226 |
| sources | 8815 |
| stale_sources | 7864 |
| unresolved_sources | 847 |
| selections_lost | 0 |
| pending_proposals_affected | 0 |

`packages_before` (1618) counts all 92 containers; `packages_after` (226) counts only the 58 `would_rescan` ones.
Like for like: those 58 containers go from **732** packages to **226**; the other 34 containers keep their **886**
packages, so the store would hold about **1112** candidate packages after `--apply`.

## Per provider

| Provider | Containers | would_rescan | blocked_unresolved | skipped | Packages before | Packages after (rescanned only) | Sources | Stale | Unresolved |
|---|---|---|---|---|---|---|---|---|---|
| ai_chat | 3 | 0 | 0 | 3 | 89 | 0 | 0 | 0 | 0 |
| facebook | 5 | 4 | 1 | 0 | 83 | 92 | 3512 | 2999 | 513 |
| generic | 15 | 0 | 0 | 15 | 111 | 0 | 0 | 0 | 0 |
| google_takeout | 47 | 37 | 10 | 0 | 381 | 109 | 163 | 35 | 24 |
| phone | 15 | 14 | 1 | 0 | 12 | 14 | 289 | 288 | 1 |
| sms_backup | 2 | 1 | 1 | 0 | 790 | 2 | 1022 | 843 | 179 |
| snapchat | 5 | 2 | 3 | 0 | 152 | 9 | 3829 | 3699 | 130 |

`generic` and `ai_chat` are not re-run by design (`RESCANNED_PROVIDERS`); their rows stay as they are.
A blocked container keeps its old rows even with `--apply`.

## Triage selections that would drop

- `selections_lost`: **0**. Every one of the 1618 stored candidate packages (`cs_package.selection`) is `pending`: {'pending': 1618}.
- So, by the Studio store, `--apply` drops no keep/exclude/priority/review pick. It does replace 721 old package IDs
  in the rescanned containers, so any pick held OUTSIDE the Studio store under an old ID (Workbench review decisions,
  notes, links) would point at an ID that no longer exists. Not checked here.
- Pending proposals that mention an old package ID: 0.
- The triage audit table `cs_audit` holds 7 rows. Only one is a pick: `keep` on `pkg_50aab69ac1bfe85276221472` in
  `ctr_bfe5fb2d4db5aea2746f4e35`, by `workbench-sources`, 2026-11-05 03:17Z. That container and package are no longer in
  the store (not among the 92 candidate containers), so that pick was already gone before this dry run. The other six
  rows carry no package or action (actors `tailscale:matt.salemnet@gmail.com` and a Keycloak user, 2026-11-13).

## The SMS XML `sms-20250218025955.xml`

- Container `ctr_beb06b3c0421b5bc9d82a265` (`si:vault-v1 SMS Backup & Restore Katrina Kinzel`), status `would_rescan`.
- Before: 320 candidate packages cut from the two XML files ({'call_log': 20, 'human_conversation': 300}). The stored occurrence rows name the SMS XML in at least
  50 different packages (query capped at 50), i.e. one file split into many packages, which the 2026-11-16 HARD RULE forbids.
- After (dry run): 2 packages:
  - `pkg_ec51206df1809215234a6deb` kind `human_conversation`, group_key `sms-20250218025955.xml`, 1 member(s)
    - member: `Evidence/Call data/SMS Backup & Restore Data/sms-20250218025955.xml`
    - fingerprint: format `smsbackuprestore_xml`, signature `sms_backup_restore_root_element`, 1775320597 bytes; owner_numbers `['+18102689630']`; backup_set `6ab6da0e-8f68-49d0-96b4-b57d24ba1b82`
  - `pkg_c8d784c3c6e0734cd4612154` kind `call_log`, group_key `calls-20250218025955.xml`, 1 member(s)
- Dependent files: the new SMS package has **no dependent members**; the container holds only 2 sources (the SMS XML and
  the calls XML). A listing of `archive/vault/v1/Evidence/Call data/SMS Backup & Restore Data/` through OpenList shows no
  `attachments/` or `.derived/` folder beside the XML. It does show `sms-20250218025955.xml-drive-comments.html`,
  `calls-20250218025955.xml-drive-comments.html`, `sms.js`, `sms_bc.css`, `sms_bubble.css` and `sms_themes.xsl`, which are
  not members of any candidate package; `calls-20250218025955.xml` itself is not in that folder (its path was not
  captured by this run).

## Old vs new candidate IDs (Facebook, Snapchat, Google Takeout, phone, SMS)

### facebook

| Container | Label | Status | Old | New | Old IDs kept | Unresolved sources |
|---|---|---|---|---|---|---|
| `ctr_086930a5fde172601e526f08` | si:vault-v1/meta-2025-Feb-21-07-10-49 | blocked_unresolved | 16 | n/a | n/a | 513 |
| `ctr_56b0d1551f10553ae5282106` | vault-v1/Facebook Data | would_rescan | 0 | 20 | 0 | 0 |
| `ctr_68eeac95355d4b7436564a3e` | vault-v1/meta-2024-Apr-30-22-04-48 | would_rescan | 18 | 22 | 0 | 0 |
| `ctr_8a6e38f54289812026f56151` | vault-v1/social backup | would_rescan | 30 | 31 | 0 | 0 |
| `ctr_ba96bab5fcac3138b04d639d` | vault-v1/Court & Legal Project | would_rescan | 19 | 19 | 0 | 0 |

<details><summary>facebook: full ID lists</summary>

- `ctr_086930a5fde172601e526f08` old (16): `pkg_01badbb7c052aea2e08904b8`, `pkg_05da33c10423175e53dd53cf`, `pkg_1fda1854d5fff26e00d14e14`, `pkg_25572b62bfbbd65f4f90a4a1`, `pkg_324f7ab917c964b03ed2cc84`, `pkg_536e8cab292b11b1f0d93fc8`, `pkg_5ffc6193177f40f2f79ab536`, `pkg_89bb4e2575050e71a35dc512`, `pkg_93c0e4e4cbd6294ff1dc6e0f`, `pkg_b1009e3d153230a793e5c756`, `pkg_b72292b1b2d9e54345e62401`, `pkg_c32e6c67b7023da943e456c4`, `pkg_c507dc05a431359e96f55876`, `pkg_c8b1c8dc64a76f573551f892`, `pkg_e4d11ccca310ec35331b2aab`, `pkg_efc24058509306b9764766b7`
- `ctr_086930a5fde172601e526f08` new (0): not computed (blocked)
- `ctr_56b0d1551f10553ae5282106` old (0): none
- `ctr_56b0d1551f10553ae5282106` new (20): `pkg_0bcd905dd9f59529fa5f61bb`, `pkg_18117d8674d63ec694ad7885`, `pkg_20886c5521902d656408e199`, `pkg_3a13886d5d4ca0cde43ee465`, `pkg_55c23ee360ab3ddd298170ab`, `pkg_5cea6b68ce879d049f2eba68`, `pkg_69d7318a9fd0975baceebef5`, `pkg_7406d6a90e5fb27d7584d68a`, `pkg_7503922716e71c1078061d94`, `pkg_9326cb06b5c93edbc1b01a12`, `pkg_97596b786f49b61e3668b48f`, `pkg_9fd8901d3271c9022962669d`, `pkg_afd8377e869327f2c7a75576`, `pkg_b20cc2c70ab7ddee246ed524`, `pkg_c0358619040ba7f00e05a3eb`, `pkg_c5ed09e85e09962a1cef7685`, `pkg_d43f4114b9259a193b3b3dd3`, `pkg_db4448cd406c67a4f077b891`, `pkg_ddd381c8d7d7cc1ac2a9d62a`, `pkg_e41f49cf6cb9c65eafa3a457`
- `ctr_68eeac95355d4b7436564a3e` old (18): `pkg_0199b33659c5a942702de1c1`, `pkg_118cabcb9d10ef7c058db278`, `pkg_23014f83f43a84722e551950`, `pkg_26aeaf13528a8ad9dab1848d`, `pkg_39b331fbc0e45ea57e477184`, `pkg_42823b05cf9ffb118780fb25`, `pkg_4411be280a5de8c415f02ee9`, `pkg_4c5fe78037c07c39f358ea2b`, `pkg_766080ce996ad5c746ed32be`, `pkg_856d2fd7ffbc53b5b9d9a5ac`, `pkg_857358c0f87c4cab257b1fe4`, `pkg_9bfaddce7414f541ae905e81`, `pkg_9e7f4609bb279eeb991bdd24`, `pkg_a0dbfd0708e73ce7fb4d2bba`, `pkg_c8f44920cb97dc6acf8b0e75`, `pkg_dba81bd53beecad7a73f2de2`, `pkg_dd8be940bf09ff94be97d2b9`, `pkg_e6930140aa8c30f57b59e84d`
- `ctr_68eeac95355d4b7436564a3e` new (22): `pkg_0e13f0a01397eeaf87f5dcad`, `pkg_0f3e4ab26bc753a22062ea91`, `pkg_19b2c8290bb2da907bd54809`, `pkg_23e8a172b14a77cab6fa37af`, `pkg_2f05a8f112e8aa12e3b4bb57`, `pkg_316bcf9d29359de0e0e742cd`, `pkg_3367a0c22a4c7e81e3bc6bd8`, `pkg_3f11ca3c40efc166ab0386b0`, `pkg_4230fb97210b9e443407f960`, `pkg_4fa3f88e05db3a41dd89f4dc`, `pkg_b2439ed66a57de11cc33d7b2`, `pkg_b5450e0a1b41d91555511ec3`, `pkg_c581395e937919daa5f610c9`, `pkg_c6b5e35467885248f081d1b7`, `pkg_c7ad687357bc2e5a515985f8`, `pkg_ca0765e82d3dbae3ba9b674c`, `pkg_cd403c58ba037209960ebf2f`, `pkg_d5201d96f206c40779fe1b02`, `pkg_d812bf26fb6b262324164e07`, `pkg_dc520f9a677dece4e131e309`, `pkg_dd6d7ec7e5e6468ff6570358`, `pkg_e38a861d44a5945e8e81b567`
- `ctr_8a6e38f54289812026f56151` old (30): `pkg_2290f0cba6489a9f46c2a2ef`, `pkg_2b535acdc39cb3e6a5fb5655`, `pkg_398fbac1e668b2aaef6f4061`, `pkg_3fce427c86a479115f59044c`, `pkg_4c09c81d66434e6facc1e2dc`, `pkg_52de51c1d6ab514f829ec4f4`, `pkg_5ecfb5c50c853b8424018842`, `pkg_60655c3f5cbb6e5f42057a47`, `pkg_69476eb5d9115f21fd439190`, `pkg_8086d2b2f055a5fbcae9ad10`, `pkg_920b1d8b29fc2658e6bc956e`, `pkg_9533bca930bd2f12364f9c3e`, `pkg_a3bbfd14c600d3cc346426f0`, `pkg_a5ca7d846e544dd4e875677e`, `pkg_a6e56bd5f9c8468803582e08`, `pkg_a7c987474706aaf02c3c7493`, `pkg_b0d1cdc306bbf6ec168e13c3`, `pkg_b3b1b81d6e93a72c567b4b56`, `pkg_bb683a2e4b54b0cd87413000`, `pkg_bb999a05ed8ec64488ffea55`, `pkg_c46d557aaa293b3ced00a124`, `pkg_ca622a909a8d995e8316ee1a`, `pkg_cde03223db8d477ecb26eea0`, `pkg_d9ddd0c52a141406908259ad`, `pkg_e448d0e8722d48ae73cc65f3`, `pkg_e72888fc44e49043855fe5ec`, `pkg_e907565788f1ce02674da257`, `pkg_e96d5a97bce881bf03806c1e`, `pkg_ed2dd2f7d4944aa881fcc9d7`, `pkg_f18f007e6c0d72901bff56f5`
- `ctr_8a6e38f54289812026f56151` new (31): `pkg_2ebfadecff2b06905e17bf02`, `pkg_353f775dc21dd766a2e9887a`, `pkg_39d5377a658294ea33c1f68c`, `pkg_3cba4ddcf0232a8f97d951c4`, `pkg_4dd786c5c9b5820489eb6d83`, `pkg_4f112092b482f2af6dd8dd14`, `pkg_51cdc791ddba131630d2feb2`, `pkg_539b551b8fbd5e173d52467c`, `pkg_600aa6c13e9c248a457e360b`, `pkg_608a9d45ac6782c7560e32f2`, `pkg_761f86454c3a1a88e323e226`, `pkg_7c68c29dbb14dfcb96646508`, `pkg_826240032d37b5af112c3400`, `pkg_838ffd93429eada184d2bce7`, `pkg_880a8e4a7a1b7aaf5aa7a311`, `pkg_a773bf8ec12f8bcfe542c8ef`, `pkg_a7dab9084a19df66b8184309`, `pkg_afa426cb6d5c45f0a12c96c5`, `pkg_ba38436703623f9b36d23562`, `pkg_bc8039531ff91b52dfbddd51`, `pkg_c5aec11b561ac8b9d5b4c9e0`, `pkg_cd5605662f9f493e25999d26`, `pkg_d613475b5f303505acb927df`, `pkg_d960ea237a9a03c459276dcb`, `pkg_de2ff2d3753b679c90f479c6`, `pkg_e3321f120af4228036c6cc8f`, `pkg_e80d4aefe16037964e920608`, `pkg_e944db929bf6578a544abaad`, `pkg_edf7c5712d246df680e73ec0`, `pkg_ef094812fe38df3f88f59631`, `pkg_f665b6b506c493d94a6d7d56`
- `ctr_ba96bab5fcac3138b04d639d` old (19): `pkg_00c0883979d6ad8657ccab1c`, `pkg_0a48cbd6cc442dba9a35f283`, `pkg_0b62ae0be76fe6021f87eef4`, `pkg_0b9e3ca82de450a8bbd7fb75`, `pkg_0fdf5e02876fcbb01be15fb8`, `pkg_3082ccb005343209da987111`, `pkg_3dcae2c6e184e05e94f21d01`, `pkg_4b9e03a37dacbf7b94f09298`, `pkg_928c840da8dbf95d335b3727`, `pkg_958c1f93bdbbcdb071ec829e`, `pkg_ace5783072d289dc4c619405`, `pkg_b013178ce89fed28d12ba68a`, `pkg_b47f80de52919c435dedad81`, `pkg_b6c5865d5fe10832d8c1b756`, `pkg_ba2bc641841b1b2c80ae0550`, `pkg_c937ac90ba50180c3fcabde1`, `pkg_d1a68c50d95fa2ef17962f54`, `pkg_e6d716a32bbf95f83436d985`, `pkg_f349e773c7cc8a6efa6b9d73`
- `ctr_ba96bab5fcac3138b04d639d` new (19): `pkg_05bf0c4a56baa047aed869f7`, `pkg_0c01698b5166b05bd77830e5`, `pkg_0de5c2ebaed5468537dac97f`, `pkg_193dada28687704072b309e2`, `pkg_375b961a285539addc41e27b`, `pkg_3a26668293aa582cb8aac640`, `pkg_59d4c7c2afe344a19263be5d`, `pkg_69ffc83ac862b90d3945711f`, `pkg_7106bdfa36cb5980d1a02587`, `pkg_74eee97d046be6a1b163e6dc`, `pkg_750e9f0c93a7c6dd571b04db`, `pkg_7750ac11c2ab1006320ae56f`, `pkg_8651a196d27a93a7dd888f3f`, `pkg_9d6c6c76b5c768ae89a9af72`, `pkg_bf8812380e0473ea58c793a9`, `pkg_dd12fa4d551ad86203d51d55`, `pkg_ec5dda93b015d1fff04fae1b`, `pkg_fb6b51950db3e481a0459dcc`, `pkg_fdc3cc4acf9e896d879fbf48`

</details>

### snapchat

| Container | Label | Status | Old | New | Old IDs kept | Unresolved sources |
|---|---|---|---|---|---|---|
| `ctr_165bb329317dfa07cbbc45d4` | vault-v1/Snap_Export_2024-11-24 | would_rescan | 1 | 6 | 0 | 0 |
| `ctr_5c6db1b81b40db0e860ce03c` | vault-v1/Court & Legal Project | would_rescan | 0 | 3 | 0 | 0 |
| `ctr_ebc2a18360363404910c9076` | vault-v1/social backup | blocked_unresolved | 20 | n/a | n/a | 30 |
| `ctr_ed1161881ed5d6308f45131e` | vault-v1/Snap_Export_2025-04-25 | blocked_unresolved | 61 | n/a | n/a | 59 |
| `ctr_f5e60159c4103ef0794ba4c1` | si:vault-v1/Snap_Export_2025-04-11 | blocked_unresolved | 70 | n/a | n/a | 41 |

<details><summary>snapchat: full ID lists</summary>

- `ctr_165bb329317dfa07cbbc45d4` old (1): `pkg_1833f90c91df8ef07f923b7a`
- `ctr_165bb329317dfa07cbbc45d4` new (6): `pkg_3fd55a412e5e4eea48a23531`, `pkg_81021bd600d6d42386b59434`, `pkg_ab1a175107fb5d083714c93d`, `pkg_b7c8c268a8cbe3b8f69a740f`, `pkg_e7dfd6c2ccde9981843e0c12`, `pkg_fe577025d4fc86363933e39f`
- `ctr_5c6db1b81b40db0e860ce03c` old (0): none
- `ctr_5c6db1b81b40db0e860ce03c` new (3): `pkg_40300f00e81f8bda672106f9`, `pkg_98f227c26696b1c8d4d44d75`, `pkg_c4def179d770f96b9c9a805b`
- `ctr_ebc2a18360363404910c9076` old (20): `pkg_2c9fe61f0d339109e48859c9`, `pkg_37a0a19b66e776f107cfdec3`, `pkg_3a5063458f4eebff34ee0730`, `pkg_4a627d579ca40996a8af3b58`, `pkg_6fa8a8edd26daa0cba895bd9`, `pkg_714f8cc23e75dc212f7e7dbf`, `pkg_7651f961d28d7b1b3c6ee771`, `pkg_7f58ec14c8b2cf5c8e73e86a`, `pkg_7fa5f22b22bf712484defd6c`, `pkg_809905a4469a2e7d32168d78`, `pkg_968b7288fc694365e0b06573`, `pkg_b75566a16adb93d5dc2c5749`, `pkg_be16eb8d0970ac985a77a7b1`, `pkg_c268fc3dd0b9342791caf2cc`, `pkg_c304a95ec6e2b3d83d13a394`, `pkg_ca5840e4e4be7053bdd5e796`, `pkg_d422742ebec2537c3aba789f`, `pkg_d70479618051b34f798dda9c`, `pkg_e41d1e4265965f120adc1473`, `pkg_f3638966a7e5f630aa5f5a9b`
- `ctr_ebc2a18360363404910c9076` new (0): not computed (blocked)
- `ctr_ed1161881ed5d6308f45131e` old (61): `pkg_008b14bf255512062dd5d39d`, `pkg_027ac6ef9ba43dc7db62265e`, `pkg_0302ebb7d876fdea57abd852`, `pkg_05b6f3668e78e221f144d935`, `pkg_0832333d2457a8c82175f977`, `pkg_0a0bec1ddcd5c9ecace0f154`, `pkg_101e5c8d39b8a147d7221f5e`, `pkg_14e91963b685bb0cc8806d5a`, `pkg_1aa10904708f8d6fad7ac5c1`, `pkg_1d429d5e9bf4db6816ade996`, `pkg_2111baa5e05d73ed1b24573d`, `pkg_2571aeafd0c68a0ad2b224f6`, `pkg_280ef86d42e30e96611105fc`, `pkg_293f704837e700d06dde0f46`, `pkg_3140442ba32d2a150c7d929b`, `pkg_369b8eaffcb365509229c0ba`, `pkg_390ebd5b779d1febb617dee6`, `pkg_3b03f135569b3396d8cd6174`, `pkg_3d9d3a76925ad99059daa12f`, `pkg_3dd7a15140347e5ac43d994e`, `pkg_42c0d5d2053df216d0d3eb02`, `pkg_48baa829a8ddcce83e498ad5`, `pkg_4932c123276473b3bd63e313`, `pkg_4bf2b6015a42a88ddfa2c2bb`, `pkg_57cb7e35636feb0e9abbfa99`, `pkg_5a7ec585c002c3b603e8b39c`, `pkg_5db71310b354a18809c55ef2`, `pkg_5dd97747f3463e328ade815e`, `pkg_6321eaa9acdd00a221c6e44a`, `pkg_63cb62aa209d6cef704c5ed6`, `pkg_679ff81303c6c77735f900d8`, `pkg_691f833be06128834ba288af`, `pkg_6da1b169661c8a237bd59c07`, `pkg_6e149b76a4555afaf6282ae5`, `pkg_7295a40fcee3959fe0abe255`, `pkg_76c4b3f55a027ae180dcc2f0`, `pkg_7abfa0e9362a39642a6bc2ba`, `pkg_8b07ffdd4e46bffa9c552296`, `pkg_90c90d02e193abf4f4f81344`, `pkg_9588598af549972b45a70693`, `pkg_9a35b6246238782edbc8ee5f`, `pkg_9b9f59c29e3dac43dc7842ca`, `pkg_a0e4dcbc25f7367f629c5553`, `pkg_a1fddefb2a4b811c58c6c404`, `pkg_a72ff958b1200b16732ed54d`, `pkg_a7cd38b70065f15f5cd1becb`, `pkg_aa6324a0f248e9d253a0e222`, `pkg_ad6276c923e9f65fd3817925`, `pkg_b468c9923aa6db7982405dcc`, `pkg_bcbf3af83e204af0a47774e9`, `pkg_c0638f14e651074b6a36a70e`, `pkg_c4122ac47f20d3c84d4e1371`, `pkg_caa40cff9a7a8322dbfd53d9`, `pkg_d6db78e1dcfaf5961962df2f`, `pkg_d7014b1c999aa87527c85e0c`, `pkg_d76f112b781dd99340911cc7`, `pkg_d7adc81a661706ca6be7f271`, `pkg_d8781e13bdd22916d64a397b`, `pkg_ee5451ac5fe9c4b0da33625d`, `pkg_f18104c1308fc903d0c255d8`, `pkg_f6ea8b19a7c241c461a7449d`
- `ctr_ed1161881ed5d6308f45131e` new (0): not computed (blocked)
- `ctr_f5e60159c4103ef0794ba4c1` old (70): `pkg_00083c19f96b0f54753461c8`, `pkg_01e72fea80a962bb618b6eb9`, `pkg_036de87360f69913c1dd688f`, `pkg_0674a0509430ec5a1936f6a4`, `pkg_0e0a528630f4b7f04048af2d`, `pkg_12de2d51cbe1a6a86fe15daa`, `pkg_17b040fb5b4375dc66a0acef`, `pkg_1905495bb3a7b7c824b9f247`, `pkg_19758f2e428f507bd668381b`, `pkg_1ae781910c529df5da742f6f`, `pkg_1b7214dd15f46b9e002b4d8a`, `pkg_1e6e4a9f546fb98766ff3b65`, `pkg_202080dad42fc267902c74bc`, `pkg_22af35ca9d38bbd4c4a65d84`, `pkg_29a61cee8919855f35c813af`, `pkg_2a8d1cebae6b40c1e68694e9`, `pkg_322d34fdc8c474da23ab7d99`, `pkg_33da742b6ad96205f4999a4d`, `pkg_33ebab3220dde74c8aa9d207`, `pkg_34f628df824ebadf56eec2f2`, `pkg_36ba2e788218e6e7cdfdf625`, `pkg_38515e8f54a3d9f21fc208fb`, `pkg_4b16b51e46f860653bbdd6eb`, `pkg_4c2ac3bccedafbc05469380d`, `pkg_4c32dbd2556e31d753b0b800`, `pkg_4d8d3d589316fbd77e53ce2a`, `pkg_55dfb18d53c68b800165ab96`, `pkg_56375bf23031282c337598bf`, `pkg_58172ebc74b1d3e31866e7bd`, `pkg_5b56eb3cc700d64e181921fc`, `pkg_5bf48ede7fceb9c7b546e252`, `pkg_5c8ff1c5da3878fb0913e4f1`, `pkg_5eb1aedf801454e3922a2611`, `pkg_660f90833d5609ffeea6930a`, `pkg_6a2c482e7a5bb7531583988c`, `pkg_72faaa8e56c94de8111e68a2`, `pkg_7e503a354a53933e056169d7`, `pkg_808c9a6eab78dd5c6707ef93`, `pkg_888bf6833aa92b95376df8ac`, `pkg_8ed537707d492430697b0a30`, `pkg_9212c97e470e973a1fc71f5f`, `pkg_960d29546e13a2bce251b202`, `pkg_9709b3f518ac4e815e65e5f3`, `pkg_9c40d37ba80f12b479cf9446`, `pkg_9dafdbcfc489cf024a0d7571`, `pkg_9f2b2718365500b8826caa8a`, `pkg_a8acf0bb2c67e442a1a5c066`, `pkg_a943a1b076b95a5381c3375e`, `pkg_b54a8dc2b4cc0d97df4d0df9`, `pkg_b800d665de33ca78f9302703`, `pkg_b84d5bd99e3cb6200f26690f`, `pkg_baf5820676312c3a77b6861d`, `pkg_bce63dac71d6abe3944d33c5`, `pkg_bd597596a09b64cd05c0edea`, `pkg_c29ccb07681ba46f1c43b878`, `pkg_c37015e6da187dbacef054ed`, `pkg_c777ca049536dfb80e3aceea`, `pkg_cf7a848de1e008810dc0ea0e`, `pkg_d151f7fd1980f8d08f663d3a`, `pkg_d7a276bd6fd45d9ca433b168`, `pkg_d96e3bc2838b2f8a7a192d2b`, `pkg_dce025f071d14f2474124b0b`, `pkg_dd2d1e36454a8cb7f40f7e3a`, `pkg_ddeac9bf5a4fe36cbd8a9061`, `pkg_e32deed13f43e5bfb69fb23c`, `pkg_e48c53447d9c9bc1b0b329be`, `pkg_e7df2103947c0b3c1a14d174`, `pkg_ec4d7e7e1a15ef9540ef8d54`, `pkg_eec53661910e0147ed90ea8f`, `pkg_f0c73e06c0ee081ceb4ba72d`
- `ctr_f5e60159c4103ef0794ba4c1` new (0): not computed (blocked)

</details>

### google_takeout

| Container | Label | Status | Old | New | Old IDs kept | Unresolved sources |
|---|---|---|---|---|---|---|
| `ctr_00e29775e1927c6713ea5f6e` | openlist/b2/salem-data/vault/google-takeout/takeout-20250722T235800Z-5 | would_rescan | 45 | 1 | 0 | 0 |
| `ctr_013862bbc3eb66012fd77f61` | openlist/b2/salem-data/vault/google-takeout/takeout-20250720T014608Z-1 | would_rescan | 4 | 1 | 0 | 0 |
| `ctr_02681bf2e2f5ca757647f45f` | openlist/b2/salem-data/vault/google-takeout/takeout-20250902T161529Z-1 | would_rescan | 4 | 1 | 0 | 0 |
| `ctr_07defe7f5746724c7253242d` | openlist/b2/salem-data/vault/google-takeout/takeout-20250302T161649Z | would_rescan | 27 | 1 | 0 | 0 |
| `ctr_13f6c20db18fc1f88cdef648` | openlist/b2/salem-data/vault/google-takeout/takeout-20250720T014513Z-1 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_21ce6572cc26e53f439db022` | openlist/b2/salem-data/vault/google-takeout/takeout-20250702T161313Z-1 | would_rescan | 3 | 1 | 0 | 0 |
| `ctr_2237a8d36812128875408212` | vault-v1/Google Takeout | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_22686a27f37b6eb228a32e6c` | openlist/b2/salem-data/vault/google-takeout/takeout-20250608T203955Z-2 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_2691770c3ff8ca0317ac0214` | openlist/b2/salem-data/vault/google-takeout/takeout-20250218T023228Z | would_rescan | 6 | 1 | 0 | 0 |
| `ctr_2f1b78b4c15596e8e8c894bc` | openlist/b2/salem-data/vault/google-takeout/takeout-20250608T203955Z-4 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_316aabdc54a2f945faab6eba` | openlist/b2/salem-data/vault/google-takeout/takeout-20250523T000052Z-2 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_36f9200bc912bd10b5e299d5` | openlist/b2/salem-data/vault/google-takeout/takeout-20250315T111004Z | would_rescan | 47 | 1 | 0 | 0 |
| `ctr_45c256d7076987c114cd33dd` | openlist/b2/salem-data/vault/google-takeout/takeout-20250702T161313Z | would_rescan | 0 | 1 | 0 | 0 |
| `ctr_45e6ed9108f061d44a6612b5` | openlist/b2/salem-data/vault/google-takeout/takeout-20170310T190539Z | would_rescan | 16 | 1 | 0 | 0 |
| `ctr_46b870dfbcf95c5c943536d6` | openlist/b2/salem-data/vault/google-takeout/takeout-20250720T023503Z-1 | would_rescan | 22 | 1 | 0 | 0 |
| `ctr_4d77950a9836031428bbf362` | openlist/b2/salem-data/vault/google-takeout/takeout-20250604T201016Z-2 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_555c0e13a712b39e04fbd480` | openlist/b2/salem-data/vault/google-takeout/takeout-20250821T181249Z-2 | would_rescan | 13 | 1 | 0 | 0 |
| `ctr_5a6702d6afccee34a56f9e7e` | si:vault-v1 Takeout 20250720T014608Z-1 | blocked_unresolved | 4 | n/a | n/a | 1 |
| `ctr_64a81e787c44f3693ef0b6ba` | si:vault-v1 Takeout 20250302T161649Z | would_rescan | 27 | 2 | 0 | 0 |
| `ctr_67bb15d7bc19c85cd40385c7` | openlist/b2/salem-data/vault/google-takeout/takeout-20250702T161313Z-2 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_7524f2a1ba6df21454a667a7` | openlist/b2/salem-data/vault/google-takeout/takeout-20250604T201016Z | would_rescan | 0 | 1 | 0 | 0 |
| `ctr_7666914ed7aa9f0f25d9ac79` | si:vault-v1 Takeout 20250209T092609Z | would_rescan | 0 | 2 | 0 | 0 |
| `ctr_882ee1528b474d536134ef42` | openlist/b2/salem-data/vault/google-takeout/takeout-20250722T235800Z-3 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_8d6419f99172ceeb830d8e42` | openlist/b2/salem-data/vault/google-takeout/takeout-20250524T212308Z-1 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_97974958a862c472b7ebeb35` | si:vault-v1 Takeout 20260107T012130Z-3 | blocked_unresolved | 1 | n/a | n/a | 1 |
| `ctr_98f420971325df5428c7276e` | si:vault-v1 Takeout 20250821T181249Z-2 | blocked_unresolved | 13 | n/a | n/a | 1 |
| `ctr_995eb3b1d7bad8e23808fa05` | openlist/b2/salem-data/vault/google-takeout/takeout-20250215T072202Z | would_rescan | 1 | 30 | 0 | 0 |
| `ctr_9b1e65f4463d840acd31f662` | openlist/b2/salem-data/vault/google-takeout/takeout-20250318T215804Z | would_rescan | 47 | 2 | 0 | 0 |
| `ctr_9ba7641c7d4825698f88a6f2` | si:vault-v1 Takeout 20250525T135649Z-1 | blocked_unresolved | 1 | n/a | n/a | 2 |
| `ctr_a87e2b76591b6c30ff4f82ba` | openlist/b2/salem-data/vault/google-takeout/takeout-20250722T235800Z-2 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_aeb03fd7e1d363c966e5b9b4` | openlist/b2/salem-data/vault/google-takeout/takeout-20250317T211449Z | would_rescan | 47 | 1 | 0 | 0 |
| `ctr_b0b1228eb9a658e8acc566b1` | openlist/b2/salem-data/vault/google-takeout/takeout-20250604T201016Z-3 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_bb8029f6352aa2b0762a9305` | openlist/b2/salem-data/vault/google-takeout/takeout-20250722T235800Z-4 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_c12991b4fb7c5850ee5ec4e8` | si:vault-v1 Takeout 20250720T014513Z-1 | blocked_unresolved | 1 | n/a | n/a | 1 |
| `ctr_ca06d79616bfff756ad38f61` | openlist/b2/salem-data/vault/google-takeout/takeout-20250523T000052Z-3 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_cf9797828f634bfcf0c92edb` | openlist/b2/salem-data/vault/google-takeout/takeout-20250525T135649Z-1 | would_rescan | 1 | 2 | 0 | 0 |
| `ctr_d11a5f7999bf29727f47a3a2` | openlist/b2/salem-data/vault/google-takeout/takeout-20250209T092609Z | would_rescan | 3 | 1 | 0 | 0 |
| `ctr_d9b9c5cd5cb9fa1f18135aa6` | si:vault-v1 Takeout 20250821T181249Z-1 | blocked_unresolved | 1 | n/a | n/a | 14 |
| `ctr_dd8be3c7326c16642077ccc1` | si:vault-v1 Takeout 20250720T023503Z-1 | blocked_unresolved | 22 | n/a | n/a | 1 |
| `ctr_e1142618f9ed137c5a8bf442` | openlist/b2/salem-data/vault/google-takeout/takeout-20250604T201016Z-4 | would_rescan | 1 | 3 | 0 | 0 |
| `ctr_ec8530ffb11f58a52621ea87` | vault-v1 (files directly here) | blocked_unresolved | 1 | n/a | n/a | 1 |
| `ctr_ee660a57dd757058ac1cb178` | si:vault-v1 Takeout 20251102T161307Z-1 | blocked_unresolved | 3 | n/a | n/a | 1 |
| `ctr_ef83b96d9f42aed30cc1f209` | openlist/b2/salem-data/vault/google-takeout/takeout-20250902T161529Z | would_rescan | 0 | 1 | 0 | 0 |
| `ctr_f0c7769aedfc4be6fcf358c4` | openlist/b2/salem-data/vault/google-takeout/takeout-20250608T203955Z-3 | would_rescan | 1 | 1 | 0 | 0 |
| `ctr_f91d03935c5882a883426f64` | openlist/b2/salem-data/vault/google-takeout/takeout-20231119T033545Z | would_rescan | 1 | 16 | 0 | 0 |
| `ctr_fb235ace77f8ec0bb8b8e810` | vault-v1 (files directly here) | blocked_unresolved | 1 | n/a | n/a | 1 |
| `ctr_fd8c4e61a19fbfb5adf1ebdf` | openlist/b2/salem-data/vault/google-takeout/takeout-20240428T034813Z | would_rescan | 4 | 23 | 0 | 0 |

<details><summary>google_takeout: full ID lists</summary>

- `ctr_00e29775e1927c6713ea5f6e` old (45): `pkg_046b85e74ffd4d57d6f43228`, `pkg_05cf3b89546e10976bb21322`, `pkg_0fd039b406e275c385d6bd89`, `pkg_19e4d4f94b0ca1307a93daa6`, `pkg_29a3ee9aed4494b90641685f`, `pkg_2b716abc492317c7d0ab088c`, `pkg_2f465a0b5f4709be9bbd6358`, `pkg_31f85b89500a2f353fd848a3`, `pkg_3296a8be89473afb4dca738b`, `pkg_35d731f15de6f434d359887d`, `pkg_3a5d223bb36806527fe3b520`, `pkg_3cfb9bc41da34b02ee7700c7`, `pkg_3eb15370bb11dccf2b1a88d4`, `pkg_497799a2c241268946f08784`, `pkg_562d684da015b0ac2042a047`, `pkg_631e5e6511e9c29cc84631f0`, `pkg_659454391804f27bec454fdf`, `pkg_68d5e0364fef143d83444eef`, `pkg_84ee25505c872583eaf95058`, `pkg_859655790cd47f3c6bd12d67`, `pkg_8a8f26a7699d2a937552d02f`, `pkg_8b5d81ed603af11a6cd6c303`, `pkg_8c40d0ec2844352ad8f8dca0`, `pkg_8f1f6292b26cf8a123113632`, `pkg_8fa8435a7a06a2961dbaa865`, `pkg_9fc6d763fb6a2222d1e3f2cd`, `pkg_a351fb7904d083308e773c5c`, `pkg_ad356874c6a7cabb447cb0d3`, `pkg_b01040c87e0dc58742f9823d`, `pkg_b32c1eef3034568731f15d7d`, `pkg_bc8620bb5553bd85fe0f0fab`, `pkg_c8a01c1b7761ac5569d21037`, `pkg_c8f7accb414db726b8351425`, `pkg_ca96ce876cab91038d81f8c6`, `pkg_cac04cffa7031735f80bdfe2`, `pkg_cdf0e887cdc7ff0323b5da2b`, `pkg_cf13c8f0f70432334065e41f`, `pkg_d29b657a90a9990942ed00cc`, `pkg_d8c0de7522f1050a00b9023e`, `pkg_e4ac474e848ff6283f82ccdf`, `pkg_e63b60ece8ef05f6de61bf81`, `pkg_ed655867281b6133efe508ad`, `pkg_eddfa41c13c7cb2fd7fd2c39`, `pkg_f69fe6ac4037f99fa6e1862e`, `pkg_f85df7bff63da1b1b7c59765`
- `ctr_00e29775e1927c6713ea5f6e` new (1): `pkg_93a7b9ee0ecbfd33180a9cb7`
- `ctr_013862bbc3eb66012fd77f61` old (4): `pkg_4a2720eb0ebca4e15325c4fe`, `pkg_4b119763d0943694327cc82d`, `pkg_514710d95ae95e8c4ddfc0de`, `pkg_c4cb4767e2cea0a44a74e773`
- `ctr_013862bbc3eb66012fd77f61` new (1): `pkg_0bbd09cf1712028237741173`
- `ctr_02681bf2e2f5ca757647f45f` old (4): `pkg_02ca99818b20990a88cff6a4`, `pkg_27abebaf697b2bd12db6f984`, `pkg_2b003f4c9f2084f86792fae7`, `pkg_68a647a943918706b44c42c7`
- `ctr_02681bf2e2f5ca757647f45f` new (1): `pkg_d173807919b914cddc6fa2c4`
- `ctr_07defe7f5746724c7253242d` old (27): `pkg_063d10a364695eefa0b0a935`, `pkg_078d7d7af507ea0edb804fa9`, `pkg_0beab72f77e5afc0d585178c`, `pkg_2ba6881c0eef456b24e938ed`, `pkg_2dd8c50845521a2c9c9dcb29`, `pkg_2f6291be41bcb89a978eb29c`, `pkg_37426a3bcc237ba10059f670`, `pkg_40d46fdab4634af67202f5e7`, `pkg_4bdf530e805cc1a306968b31`, `pkg_53b053a60a78845232e7d533`, `pkg_5fe35ff3a76f6dbee1d7a41e`, `pkg_65a674ae13100c19e4eb807c`, `pkg_8728ff19967abbb961e97018`, `pkg_8a1cb6278db19a786d182cc2`, `pkg_8abefaa8eb7c2b172aad13cf`, `pkg_98b2ab66e82c2fd6c97fc596`, `pkg_a8db1dfff73e0bf2181d41c0`, `pkg_a93fe557b9b8e44849d39688`, `pkg_aefc235afe2a3c73e1f26844`, `pkg_b95e18278da4fb44094972a2`, `pkg_ba0d97f8737a1f6f2ad2dca1`, `pkg_c4692ccee45fcc45cba69d50`, `pkg_c6f50cc2238b8d2126d7f90c`, `pkg_d0ff44cc76d94461d2f14776`, `pkg_d4dcaf5f0d339d2ad8431575`, `pkg_f2584981b5129e0807654f0b`, `pkg_f598187f9cb719c77a64bec4`
- `ctr_07defe7f5746724c7253242d` new (1): `pkg_f5cb6950fe42ee822e8d34ee`
- `ctr_13f6c20db18fc1f88cdef648` old (1): `pkg_fcb1dbb63f36a4bf7f545921`
- `ctr_13f6c20db18fc1f88cdef648` new (1): `pkg_7c18601ca0144ba705c2eb55`
- `ctr_21ce6572cc26e53f439db022` old (3): `pkg_10c79b9e6646d6cbd62fb7cf`, `pkg_47dc75a8be33a2e84f643f08`, `pkg_b8b250910e8b0a7bee9ca24f`
- `ctr_21ce6572cc26e53f439db022` new (1): `pkg_820baa445846c3d7c0ee9a3d`
- `ctr_2237a8d36812128875408212` old (1): `pkg_4d0d834146c18370dcd77fe6`
- `ctr_2237a8d36812128875408212` new (1): `pkg_0f2fd0f842de36662aacab8a`
- `ctr_22686a27f37b6eb228a32e6c` old (1): `pkg_a776a853db243881f3bfe500`
- `ctr_22686a27f37b6eb228a32e6c` new (1): `pkg_b878cbda3505728f66afcddd`
- `ctr_2691770c3ff8ca0317ac0214` old (6): `pkg_3bdb83a1d6ff843ab4dcd759`, `pkg_7a02c76c93532e6088c4cdb5`, `pkg_7f37facc4c4cf95dac4aa5ee`, `pkg_90c92e14efcd5a3054a88c77`, `pkg_e578d8a58111cec719c279ab`, `pkg_f6b5046ff48fc2ce6873c6ce`
- `ctr_2691770c3ff8ca0317ac0214` new (1): `pkg_db990c962141437cadc5aabc`
- `ctr_2f1b78b4c15596e8e8c894bc` old (1): `pkg_eb681bc50e699e4224f27994`
- `ctr_2f1b78b4c15596e8e8c894bc` new (1): `pkg_e8f7f4093ee628b4914efc00`
- `ctr_316aabdc54a2f945faab6eba` old (1): `pkg_7390e30a0fe9bed6f59457ba`
- `ctr_316aabdc54a2f945faab6eba` new (1): `pkg_172537a86ed262df2506b129`
- `ctr_36f9200bc912bd10b5e299d5` old (47): `pkg_19517cf4c7401a2b48e4d952`, `pkg_259e50344c11a5111eeba3e6`, `pkg_2687741c746ea1a6cf585ab6`, `pkg_297e15ae395e0d287288c9a3`, `pkg_2baf6cb1ab88dd2b4a9e7a80`, `pkg_32cc9eb16d5010bed2a45519`, `pkg_3430105348fa73ecba6b69ac`, `pkg_37d77a8b6d2bd8ad11fe53f0`, `pkg_382b1745447cf73058f32bb3`, `pkg_4441710108218e764f828003`, `pkg_45ae884a5180c83752ef4b0b`, `pkg_45c37e555257cb521e3236d4`, `pkg_468a4204f35b1cf6b2a20f7b`, `pkg_4b73b978ab68bccdaf8748e3`, `pkg_50836049e928fe63d250e32b`, `pkg_50e2d467b699ebc208d46940`, `pkg_5341ff1d3d96d13b2bafa71a`, `pkg_593100ec2c3fae49b21e5c2c`, `pkg_637531094638cc8a6d73d82f`, `pkg_686d45891db2c186a7913cbe`, `pkg_6b90651b099bf9cb18ffe9b2`, `pkg_728dae3966f72771ba5d773f`, `pkg_7867b5cfdba5cd34e418cbe7`, `pkg_83b7fc6fe6133e6a471650da`, `pkg_896f02e121f49003b634711a`, `pkg_8a5cc0460c1a496032773d50`, `pkg_90fcded9564d6067dc31ca00`, `pkg_91487128079468ff26187133`, `pkg_99c3c100a450a44c4080d3fb`, `pkg_9e9b4af242cc347951b9a9b6`, `pkg_a2c761a328b8e23b3d9a49e3`, `pkg_a817583f7c77e9457953df40`, `pkg_acedce15ad0b049a1e188311`, `pkg_ae74a2dbe97cd586c7931d02`, `pkg_b672c6365ed41c278e95d330`, `pkg_c07b7687d6fd5936630a5275`, `pkg_cdf0a1e18bbc9548d86a7000`, `pkg_ce8c40986f3a84372a3723bd`, `pkg_da5525daeb6bf104be686348`, `pkg_de7339b17b193b6625194104`, `pkg_dffed0394a35c0800090b9b7`, `pkg_e14a3ba508a5d387bb85e6bd`, `pkg_e5af3aaf485ffbc383fe15e8`, `pkg_ed3c7fd6c2aafda337c7a721`, `pkg_f1c5f4a9f8d9b80e7763404e`, `pkg_f38c4d63d9fbe28bc9b90517`, `pkg_f38dd8cb695ceb615a946776`
- `ctr_36f9200bc912bd10b5e299d5` new (1): `pkg_2276ef35da0dc249191798b0`
- `ctr_45c256d7076987c114cd33dd` old (0): none
- `ctr_45c256d7076987c114cd33dd` new (1): `pkg_4ca14986cf99a68ff38c0971`
- `ctr_45e6ed9108f061d44a6612b5` old (16): `pkg_1f2a0455cd5ea5053d7606d5`, `pkg_263e74178a50649c52db90cc`, `pkg_3414ae3c933c5743e86c527a`, `pkg_7d34681c1614a067add92400`, `pkg_8e64f269766d4fe1b4250cd5`, `pkg_99e22c6dcdee05010f87ef2b`, `pkg_a895708b3404f3d48ca6c400`, `pkg_ad4b7be752b9e9babbec79d8`, `pkg_b9f5a20209dcf34282fae46a`, `pkg_bc52048e775f3799f1f24975`, `pkg_be00fa4e95c2e2ea846d4342`, `pkg_cfc4ab2e6808ba8267d4d0fb`, `pkg_d45603655d7173e5b76fe3bd`, `pkg_d5a9b8f3aaf069872b5dc4ef`, `pkg_d99f514fb600e490848f5c9e`, `pkg_eddecca324f86d90d5de0f66`
- `ctr_45e6ed9108f061d44a6612b5` new (1): `pkg_e8da149d58fc98e5a6ef0791`
- `ctr_46b870dfbcf95c5c943536d6` old (22): `pkg_2f84872678ea2435522fd6a9`, `pkg_3690ade9430f537d3102ada9`, `pkg_46dae941e3e28d4ea644fc22`, `pkg_47413feb004969cb04941306`, `pkg_593038a89dbfd6d2fbbc7230`, `pkg_6277a29802f75245b73e5b73`, `pkg_655055bbbec545a484b9ab08`, `pkg_65a0bea9ac23ff5310740271`, `pkg_8b4683814125987199d59dd9`, `pkg_8d7d0651b5ad9b66b3ab0592`, `pkg_91df314edab6372d9712064d`, `pkg_98008efc3f912aa1f4f5e2e1`, `pkg_a7e24cc2631bb00d3980ff17`, `pkg_b28c40894ee2228ee3296d69`, `pkg_c6bffd1bcc14e23204610677`, `pkg_c82c8632ed05aca3363689c7`, `pkg_e0a393522e084da73bfd42fc`, `pkg_e0e14f9f2a6fd1127dbb7970`, `pkg_e3a4c890eefe66c7d22cb9f1`, `pkg_e825ecf1095eb4054ceb3c68`, `pkg_ea2982ec779725d272dd4c6d`, `pkg_fab2848f956b670f6427321d`
- `ctr_46b870dfbcf95c5c943536d6` new (1): `pkg_4a952a1dbd98ed285773c18b`
- `ctr_4d77950a9836031428bbf362` old (1): `pkg_2ef08bd6f352d1ab238c1f79`
- `ctr_4d77950a9836031428bbf362` new (1): `pkg_6bc1964ded72c4fb1143d67d`
- `ctr_555c0e13a712b39e04fbd480` old (13): `pkg_0bd8452145f2d155a96eab92`, `pkg_182bcdde321a9d67ef8ec854`, `pkg_2d89871061e779c931770c34`, `pkg_5c6192d4c7adee96f3bec69c`, `pkg_8111a0986aaf2e0553aaf189`, `pkg_9980f5eb3d22e0340cce37fe`, `pkg_9bcc29c3b2cab25a8246454d`, `pkg_a98c337c9988bb096d896a3a`, `pkg_ab638aadb50c41ccc206ff53`, `pkg_b73d97b563a22c0367126236`, `pkg_ba1d41529e0c947027d0e792`, `pkg_ce3339f92e9080fc304b6d77`, `pkg_ff52ca2408180e1ac01081eb`
- `ctr_555c0e13a712b39e04fbd480` new (1): `pkg_1fa4657137c4060a97e60009`
- `ctr_5a6702d6afccee34a56f9e7e` old (4): `pkg_08587f5ac9b88765f519facb`, `pkg_667f0920a8a226f4f1ad414c`, `pkg_e2d0ed45286d97623e962c9f`, `pkg_fa72f9233bdc7ea4339c94d7`
- `ctr_5a6702d6afccee34a56f9e7e` new (0): not computed (blocked)
- `ctr_64a81e787c44f3693ef0b6ba` old (27): `pkg_050afddcbfc595243ec12814`, `pkg_0b464094328ff45a45f58df6`, `pkg_1268f13feeea5028a3d43ebf`, `pkg_1bedbe3d096d6a216fe4acf1`, `pkg_2d4bb870c0c160fbd35850e7`, `pkg_3797d3896f3bf6ac451732db`, `pkg_382789072e9d2809787465d9`, `pkg_3c4efee574f301379a75b8e1`, `pkg_3e93e2be8874f767299faa03`, `pkg_40c6f9fc4686cdcc23f21745`, `pkg_6141ca5572f5ef9b0a442b5c`, `pkg_62cc4128e56c2780cfdf6c68`, `pkg_64e1ad19f59a45cda3df798e`, `pkg_715d0404faf52285aec0edfe`, `pkg_766e348ff39663ce06649bb5`, `pkg_7802419292b1c160f4618e1c`, `pkg_8f1417bb6e232cc14a68ba7f`, `pkg_916799ba8c27ed418c42758b`, `pkg_982014db60fb37afcaa386c9`, `pkg_9ace73a924a68aedc4bf0fef`, `pkg_9c463a8e985b8eceb58082c8`, `pkg_a415a66aa4801dc2a4a2e4f7`, `pkg_d2883a6f97abd93720b839df`, `pkg_d8bf384c94ea9be2a3fefd19`, `pkg_ddefe363122e12ba0cca2f5a`, `pkg_e3b80337f4c94dc05a423a32`, `pkg_e9d6a8b7904da7541fab6ae7`
- `ctr_64a81e787c44f3693ef0b6ba` new (2): `pkg_7098847964a5d0e927970135`, `pkg_f627b7911fb98febaa4a1498`
- `ctr_67bb15d7bc19c85cd40385c7` old (1): `pkg_ea3c25a5af8f18dce87de693`
- `ctr_67bb15d7bc19c85cd40385c7` new (1): `pkg_71797e22a4201289251f2603`
- `ctr_7524f2a1ba6df21454a667a7` old (0): none
- `ctr_7524f2a1ba6df21454a667a7` new (1): `pkg_032dd20a0d98f33204850704`
- `ctr_7666914ed7aa9f0f25d9ac79` old (0): none
- `ctr_7666914ed7aa9f0f25d9ac79` new (2): `pkg_213bfb89e271869408774468`, `pkg_ec4fe2920ccb2795420795b6`
- `ctr_882ee1528b474d536134ef42` old (1): `pkg_3fd5e8f37c4e8fbb02f1be39`
- `ctr_882ee1528b474d536134ef42` new (1): `pkg_6f8c2c9b8ccf75a5339f0d68`
- `ctr_8d6419f99172ceeb830d8e42` old (1): `pkg_4bac7675a05d80b608f52ea5`
- `ctr_8d6419f99172ceeb830d8e42` new (1): `pkg_66df1b06fe59b7b0adb62766`
- `ctr_97974958a862c472b7ebeb35` old (1): `pkg_9f15388825333760e885417b`
- `ctr_97974958a862c472b7ebeb35` new (0): not computed (blocked)
- `ctr_98f420971325df5428c7276e` old (13): `pkg_053066234e2c574a845c11d4`, `pkg_15fd69ae0b23742fe5322542`, `pkg_16f4668a4fb6bbe4ab372bc0`, `pkg_404cfe4f6c8dd611519f68d0`, `pkg_44835350d957ed901fcb7854`, `pkg_4b1d713e1ab386929b41d650`, `pkg_5a6c4a128bdda741cdca93c2`, `pkg_779723c907e887fac3a98db7`, `pkg_86922b97d61ec21a32cc2341`, `pkg_b159695be097a5f6e1f2c6c8`, `pkg_c967384a3ac54cbce9779612`, `pkg_d96e0b0853648a1a5964079d`, `pkg_fdf0b452ad6674844869865d`
- `ctr_98f420971325df5428c7276e` new (0): not computed (blocked)
- `ctr_995eb3b1d7bad8e23808fa05` old (1): `pkg_428041f9814fe6a051735d5d`
- `ctr_995eb3b1d7bad8e23808fa05` new (30): `pkg_00f5986157bf3c4ca1a0771e`, `pkg_04a389ff9ff7b138018e693f`, `pkg_0ee0b562c7c69fd69ff07d8f`, `pkg_1886253ff114ff0c83e360f6`, `pkg_27a4dbcc4e338b162861ea91`, `pkg_2b77c2389fe9a6da79e91c55`, `pkg_2ba0aab59f276d9f33ec9ab4`, `pkg_2dfacc4a0ce540470ea66408`, `pkg_384160004c97e08859e81737`, `pkg_395465953df1e5a24d3acff4`, `pkg_3d61103845301e53aaec5c65`, `pkg_45fbc7e381c0873f2cdd5039`, `pkg_51e544056a31955d08b846c2`, `pkg_6e2b339e79d5380b3349e3b1`, `pkg_7563afa9c3e65741239750a1`, `pkg_823b0be5a6b05a7f6f6ea6a5`, `pkg_877c4245d98132b560ac3a22`, `pkg_8e0ddfd8779d4a7fe20ff047`, `pkg_9f4671b73f97cdc4ce8d4556`, `pkg_a87fdd25a97d78cf253183ff`, `pkg_b63afcb206213d71ce766af7`, `pkg_beaa892e50be5510ca935bd5`, `pkg_c0237ed472be8730184e8cba`, `pkg_c16ada56d7e5a4c9544b9e50`, `pkg_e1954d232c0fbcedba6fc209`, `pkg_eb7feeaf473145c9efe568d7`, `pkg_ec71826a1719a18314131c39`, `pkg_f360beec235d6126b70af3d6`, `pkg_f4c3f3da16b81438866db53c`, `pkg_f9ff2365469ee4b535718e44`
- `ctr_9b1e65f4463d840acd31f662` old (47): `pkg_006b85eb898edb0a48dd70bc`, `pkg_00a0343bdda852d7389c7270`, `pkg_01bd61f907e67e9d5f09cf3f`, `pkg_0cc590c74575def33c7e60b6`, `pkg_0d6f8dd144226bfb36138758`, `pkg_1029652efc69e7c5c5786dc2`, `pkg_150b582d5c55055442ae62cb`, `pkg_1ae38550d7674455764afd82`, `pkg_255593665fd3c8173ee7daba`, `pkg_29facb0b778763749d142dec`, `pkg_333751e35b3fb3f920cb8eaa`, `pkg_38bdef6336619b5612fa11c4`, `pkg_3a9c8130b0ab3cf4230d406f`, `pkg_460bf2295b58f011f80221ba`, `pkg_473513e6e8e6545b0bf798be`, `pkg_4a09940600e2264eead15db0`, `pkg_4ba68845bbf55a8e09e8c331`, `pkg_4e9e4ef8f01ea810c22d14b7`, `pkg_528990c16daad92c910cc280`, `pkg_52aa74626eb1e3235469d919`, `pkg_570a5b073d0da8b2d3bb8f5d`, `pkg_59f01787571f5a0aaa367afa`, `pkg_60aefa556a278e650b50977a`, `pkg_690f6af958da9b391f4cd848`, `pkg_69be0867d42bf314166c4538`, `pkg_6ba366b28b25c939e026c5e5`, `pkg_6cc9d272a09160fbf3221c1b`, `pkg_7d3111ad76e7c46717614701`, `pkg_83e2c566f05f8a5ade31ebcd`, `pkg_89399479d27903945866c760`, `pkg_8eaa37542d8067b607a9fd3a`, `pkg_8fa5f626f19c35045bf58c90`, `pkg_90ec6985a72ec176ed8d3fa6`, `pkg_a019dfca4bf4c807fe6a65bf`, `pkg_a27dadb2838b9d0355458bc5`, `pkg_a48167066f7ffa38616ed95c`, `pkg_bb142e6f386e2c63e755d8ee`, `pkg_c5ba306046eb22ac6ba2c401`, `pkg_d396c47b66568c68578412e9`, `pkg_d8264c61402b29623ea7bc24`, `pkg_dcff2a4aa8545eee79b24548`, `pkg_e5fa9e4b620448fa5d90f0c4`, `pkg_e9b2dd8b009491d8cea26770`, `pkg_ec3a802260deb141651936ff`, `pkg_f10db7c506aa48b49c64a691`, `pkg_f64264a3d858ac8e2db13930`, `pkg_f8a62c9ed37719d5fb6227d8`
- `ctr_9b1e65f4463d840acd31f662` new (2): `pkg_2be0ef25d9a6b4b452decaec`, `pkg_628c9040fb82c2d535d43ddc`
- `ctr_9ba7641c7d4825698f88a6f2` old (1): `pkg_166f7aa0f2da3e0658caa77b`
- `ctr_9ba7641c7d4825698f88a6f2` new (0): not computed (blocked)
- `ctr_a87e2b76591b6c30ff4f82ba` old (1): `pkg_debf8252d9d2d3b72c6e0deb`
- `ctr_a87e2b76591b6c30ff4f82ba` new (1): `pkg_47ae6ce82579cf749ec93a37`
- `ctr_aeb03fd7e1d363c966e5b9b4` old (47): `pkg_0b0d6196293dd4a3667ca7a4`, `pkg_137c9c7ca77cb2536fdac312`, `pkg_15797709d394674a496693b4`, `pkg_192d74d0d2caced3c4a19a4d`, `pkg_20eb68b4164be2588675ac02`, `pkg_270a5586ca3c3e9ed7f35f3c`, `pkg_2716c4b85068354aecc2872b`, `pkg_28778fb4a169ea733ce94525`, `pkg_2942667501067beb7fc97991`, `pkg_2ebde00ef013392401ae593a`, `pkg_309c919142fed99329faf22c`, `pkg_31e649e1808c812ce5751790`, `pkg_341319b7121e6484ee8f80d2`, `pkg_4063b740c2d939e3b9e2ee4b`, `pkg_42918db7ee7571fa09c496d6`, `pkg_483480a8e20e825e4039e5a6`, `pkg_4cd789248c45d2a132029f41`, `pkg_519a54765e30a3d4b2c970f8`, `pkg_59c23aa10594275dc01ade11`, `pkg_5facafec1e72555e40ca37a8`, `pkg_60cfe02c365d7f09feb3a375`, `pkg_6241b90418a0bf0aa2cdd993`, `pkg_637091a9fc5d52763518d2fd`, `pkg_76126807b819dea60c558d22`, `pkg_7846bb9ec1a830fa62ff5d46`, `pkg_7a3e9337abe24c3a58bf4d0c`, `pkg_82a471ead113557b28d85000`, `pkg_890b5208d4b2046d5d0416a1`, `pkg_937a0638de2ef02753981949`, `pkg_93a74fcd54ddf3a3194512bf`, `pkg_9e02492ca736fb9814233d53`, `pkg_a3e47393fc81ef761d3cc8b4`, `pkg_aa0debfa18d210a994d16f31`, `pkg_add41da3177e5e56c39ecd69`, `pkg_b660f1348014bc49b27adf3f`, `pkg_be33bceb36cf97fd28a6f311`, `pkg_c4c4d5b788437e4f6293be31`, `pkg_ce25a091f56dd9deaea60e0a`, `pkg_ce5af077745054ccdb69eaa9`, `pkg_d037119d524a263ffac3ea39`, `pkg_d2082f26e7c228b825c989b3`, `pkg_df0fb88a6cf6f206b7983759`, `pkg_e35629fd92370d20ab8b215e`, `pkg_ef5b95f71be4a549ffbd9c33`, `pkg_f9e69a06a940adb4d7bb3ff9`, `pkg_fa64e7cdbd371550a781aecd`, `pkg_fae05d1451d9835418a848b6`
- `ctr_aeb03fd7e1d363c966e5b9b4` new (1): `pkg_e9b0d55cde75c35ca3e3eb66`
- `ctr_b0b1228eb9a658e8acc566b1` old (1): `pkg_e6293b6ddb531c010dce5322`
- `ctr_b0b1228eb9a658e8acc566b1` new (1): `pkg_66809b8c3fe8ea43870a2829`
- `ctr_bb8029f6352aa2b0762a9305` old (1): `pkg_2cc4db49a1fa6c7fe58133c8`
- `ctr_bb8029f6352aa2b0762a9305` new (1): `pkg_dd25522df48eae1e27a68cb4`
- `ctr_c12991b4fb7c5850ee5ec4e8` old (1): `pkg_e1c1014a7729e0be89057a92`
- `ctr_c12991b4fb7c5850ee5ec4e8` new (0): not computed (blocked)
- `ctr_ca06d79616bfff756ad38f61` old (1): `pkg_2e87cd65c36b1112e0d1c98c`
- `ctr_ca06d79616bfff756ad38f61` new (1): `pkg_c97478eae11e31e64da0f23f`
- `ctr_cf9797828f634bfcf0c92edb` old (1): `pkg_cfd64eeaf81972faf161c5ed`
- `ctr_cf9797828f634bfcf0c92edb` new (2): `pkg_70ded6a65206bf2c9d73d232`, `pkg_ff671d98e385b55f27189c0c`
- `ctr_d11a5f7999bf29727f47a3a2` old (3): `pkg_3fae7c3d952c7f5302b8861b`, `pkg_52f62aa2e2e68325aa24ee01`, `pkg_e7a3f6b87b949e835aaedcad`
- `ctr_d11a5f7999bf29727f47a3a2` new (1): `pkg_ea302b553dcc29f666e189ba`
- `ctr_d9b9c5cd5cb9fa1f18135aa6` old (1): `pkg_a9ae9f59cb35225c3e2b8eee`
- `ctr_d9b9c5cd5cb9fa1f18135aa6` new (0): not computed (blocked)
- `ctr_dd8be3c7326c16642077ccc1` old (22): `pkg_136c34a98682275460f8aee5`, `pkg_13e13f16ea9b03c8ceba8280`, `pkg_2539eea846c25d31de8b9d84`, `pkg_2dc060e0ac825aecc053d53d`, `pkg_3824ab28657951e8d88eab6f`, `pkg_3d3015d30a3f89f231acaa3a`, `pkg_4357a5d76a28db8eda83d4e3`, `pkg_447159ed517d23251dd48ba1`, `pkg_611085258d71e6ac5ee450e0`, `pkg_61514a175f366631366782f3`, `pkg_849ad547a66294b334638fce`, `pkg_85b5ed23cf2e899405269fa9`, `pkg_931ef98545230ba422322ea1`, `pkg_9692ba7ce6756cda2a2240e9`, `pkg_ab4a6ec2f255d1418b9ddfd2`, `pkg_b85fbbc488fc6b2a45ef3127`, `pkg_bf4c4bea6524c36c91bbdf84`, `pkg_cd2ba0012491e02593356e7e`, `pkg_ddb0398e4460f794ebdb63b4`, `pkg_ea612ac87db4624069055978`, `pkg_f1ea86991aee8dac7d76af6f`, `pkg_fa8b15868d230d9d214bb21b`
- `ctr_dd8be3c7326c16642077ccc1` new (0): not computed (blocked)
- `ctr_e1142618f9ed137c5a8bf442` old (1): `pkg_d9394fa2ea93772fdcc2da8c`
- `ctr_e1142618f9ed137c5a8bf442` new (3): `pkg_7ec5054138841f46ebb373c5`, `pkg_9c93c3e0ef0519f7ce81c4ce`, `pkg_eca434d09e82918de29d7883`
- `ctr_ec8530ffb11f58a52621ea87` old (1): `pkg_504ba4b438443ce4a5241ef2`
- `ctr_ec8530ffb11f58a52621ea87` new (0): not computed (blocked)
- `ctr_ee660a57dd757058ac1cb178` old (3): `pkg_499a14c9352d9de132118471`, `pkg_883d76845c738a4263025b82`, `pkg_dcfd8b7da563f899863dc16b`
- `ctr_ee660a57dd757058ac1cb178` new (0): not computed (blocked)
- `ctr_ef83b96d9f42aed30cc1f209` old (0): none
- `ctr_ef83b96d9f42aed30cc1f209` new (1): `pkg_15db4558e493fdb71a947aa9`
- `ctr_f0c7769aedfc4be6fcf358c4` old (1): `pkg_37cfb8793fb901240c051fae`
- `ctr_f0c7769aedfc4be6fcf358c4` new (1): `pkg_197b5cf80e4eb55ee4611dd2`
- `ctr_f91d03935c5882a883426f64` old (1): `pkg_061ea0bbe4ae983e3bfe1347`
- `ctr_f91d03935c5882a883426f64` new (16): `pkg_13a2aaec8a5f351356cb47e0`, `pkg_1e233ae88fd05c0563a9d4c7`, `pkg_2ffd7ef345edb3d325e84d99`, `pkg_38553bc9d1d5fd2003f75caf`, `pkg_4e00f3e8a789d038e7b44214`, `pkg_4fb44c3b4fc734940a4543d7`, `pkg_6ef09077671d9ad7b76f53b7`, `pkg_76bcff088424c7260af57801`, `pkg_891d82e8759c86f4ac09499f`, `pkg_94208ab1277c08562dc91e9f`, `pkg_a36769f79511c49baad36594`, `pkg_a396638d3cb0950a50ad1774`, `pkg_da864f84dd65044367e5186f`, `pkg_e8e8d7546de71de33e255bde`, `pkg_eff6a56ef9b8151a76bafd26`, `pkg_fc8fe81cd96eb79154f9f67c`
- `ctr_fb235ace77f8ec0bb8b8e810` old (1): `pkg_ec6d4f45dbac4288b8c8628d`
- `ctr_fb235ace77f8ec0bb8b8e810` new (0): not computed (blocked)
- `ctr_fd8c4e61a19fbfb5adf1ebdf` old (4): `pkg_06e834ed380b215816909e5a`, `pkg_726b9fcfa18994e27486b85f`, `pkg_9d039e2bc2a0fa8b67ae8ab6`, `pkg_f81f3cf16c503932ea68dbdb`
- `ctr_fd8c4e61a19fbfb5adf1ebdf` new (23): `pkg_0ed62dcd1ed495aa9a5fe5f0`, `pkg_166df650a1ec35371842edfe`, `pkg_1953d860c90a8851327ce561`, `pkg_2664550edc65df9d2cd5121a`, `pkg_2b5e1024a82a67ed2173c601`, `pkg_2c9bf98e5842d658c5c58db8`, `pkg_32d39a884f774bf48b8526d0`, `pkg_3352ade10c592e258f24a3a2`, `pkg_417df0d8d0150b873f5260ca`, `pkg_4952c516f94831903317df7d`, `pkg_4b6a727f87eef348e0799bf9`, `pkg_4e250050c955a0548f684099`, `pkg_59e5a1092a8aa2556d479bcc`, `pkg_66052828a4b181ddda12da8b`, `pkg_7f0728f51e06c636002ad35a`, `pkg_84f68003e3e4886284abd94f`, `pkg_88257ec064199e7bae6e1a0b`, `pkg_8c1eb1e69e1bf6c6cf39495a`, `pkg_a9fba6103acfdd26d039aaa8`, `pkg_bad51f2c9ce8e6cd9a222929`, `pkg_dbb2141162af13442cb22533`, `pkg_f3928d2c0a1f08f76563359d`, `pkg_f5bb4b1c0f914091cf76c739`

</details>

### phone

| Container | Label | Status | Old | New | Old IDs kept | Unresolved sources |
|---|---|---|---|---|---|---|
| `ctr_01be1790d257ced40dee01cf` | vault-v1/Evidence/Phone Records | would_rescan | 1 | 1 | 1 | 0 |
| `ctr_2ab045dcf82d395b405370c5` | vault-v1/Evidence/Phone Records | would_rescan | 0 | 1 | 0 | 0 |
| `ctr_3b2b4d266446dc05ba815f14` | vault-v1/Evidence/Phone Records | would_rescan | 1 | 1 | 1 | 0 |
| `ctr_43086913ee2d8d922f111ee3` | vault-v1/Evidence/Phone Records | would_rescan | 1 | 1 | 1 | 0 |
| `ctr_433d89195d82e2a00b918003` | vault-v1/Evidence/Phone Records | would_rescan | 1 | 1 | 1 | 0 |
| `ctr_5c82aaf65e6f760f52b6cbe1` | vault-v1/Call Data | would_rescan | 1 | 1 | 1 | 0 |
| `ctr_6970819bf7acc45d9567b2b4` | vault-v1/Evidence/Phone Records | would_rescan | 0 | 1 | 0 | 0 |
| `ctr_72548e0f7f3688a712db4045` | vault-v1/Evidence/Phone Records | would_rescan | 1 | 1 | 1 | 0 |
| `ctr_7fbeeec9521a03a05d44dc0b` | vault-v1/Evidence/Phone Records | would_rescan | 1 | 1 | 1 | 0 |
| `ctr_89f8a9372d9b7f0a5b4f0988` | vault-v1/Evidence/Phone Records | would_rescan | 1 | 1 | 1 | 0 |
| `ctr_97f94f36943711c54dd58d7d` | vault-v1/Evidence/Phone Records | would_rescan | 1 | 1 | 1 | 0 |
| `ctr_ac03963d178c646b215f6368` | vault-v1/Evidence/Phone Records | blocked_unresolved | 1 | n/a | n/a | 1 |
| `ctr_da9ff76757c1bd1772a52439` | vault-v1/Evidence/Phone Records | would_rescan | 1 | 1 | 1 | 0 |
| `ctr_e5c960c3d101f7accb69892d` | vault-v1/Evidence/Phone Records | would_rescan | 0 | 1 | 0 | 0 |
| `ctr_ef9125bc62f7d51d7dce18a6` | vault-v1/Evidence/Phone Records | would_rescan | 1 | 1 | 1 | 0 |

<details><summary>phone: full ID lists</summary>

- `ctr_01be1790d257ced40dee01cf` old (1): `pkg_0f3c736a729c876f1b267ea4`
- `ctr_01be1790d257ced40dee01cf` new (1): `pkg_0f3c736a729c876f1b267ea4`
- `ctr_2ab045dcf82d395b405370c5` old (0): none
- `ctr_2ab045dcf82d395b405370c5` new (1): `pkg_f0677d086f49563656c9aa84`
- `ctr_3b2b4d266446dc05ba815f14` old (1): `pkg_7a739561e5c2a47cc3ba3cac`
- `ctr_3b2b4d266446dc05ba815f14` new (1): `pkg_7a739561e5c2a47cc3ba3cac`
- `ctr_43086913ee2d8d922f111ee3` old (1): `pkg_655e7c5527a528d7d91e1b0e`
- `ctr_43086913ee2d8d922f111ee3` new (1): `pkg_655e7c5527a528d7d91e1b0e`
- `ctr_433d89195d82e2a00b918003` old (1): `pkg_2fafb054abc9d8cf216c747a`
- `ctr_433d89195d82e2a00b918003` new (1): `pkg_2fafb054abc9d8cf216c747a`
- `ctr_5c82aaf65e6f760f52b6cbe1` old (1): `pkg_a7e098f81240e3cf95b4225d`
- `ctr_5c82aaf65e6f760f52b6cbe1` new (1): `pkg_a7e098f81240e3cf95b4225d`
- `ctr_6970819bf7acc45d9567b2b4` old (0): none
- `ctr_6970819bf7acc45d9567b2b4` new (1): `pkg_f2a2937a209a350581d19e28`
- `ctr_72548e0f7f3688a712db4045` old (1): `pkg_7d5483a978f03b5e71c51394`
- `ctr_72548e0f7f3688a712db4045` new (1): `pkg_7d5483a978f03b5e71c51394`
- `ctr_7fbeeec9521a03a05d44dc0b` old (1): `pkg_0fa63719033b2ac1e0521f56`
- `ctr_7fbeeec9521a03a05d44dc0b` new (1): `pkg_0fa63719033b2ac1e0521f56`
- `ctr_89f8a9372d9b7f0a5b4f0988` old (1): `pkg_63a0a25bf1dd213ba39a1ffa`
- `ctr_89f8a9372d9b7f0a5b4f0988` new (1): `pkg_63a0a25bf1dd213ba39a1ffa`
- `ctr_97f94f36943711c54dd58d7d` old (1): `pkg_6700a331b13755866809ae7f`
- `ctr_97f94f36943711c54dd58d7d` new (1): `pkg_6700a331b13755866809ae7f`
- `ctr_ac03963d178c646b215f6368` old (1): `pkg_5a623d142893ed058775f00d`
- `ctr_ac03963d178c646b215f6368` new (0): not computed (blocked)
- `ctr_da9ff76757c1bd1772a52439` old (1): `pkg_6127207608a723bbd8696a10`
- `ctr_da9ff76757c1bd1772a52439` new (1): `pkg_6127207608a723bbd8696a10`
- `ctr_e5c960c3d101f7accb69892d` old (0): none
- `ctr_e5c960c3d101f7accb69892d` new (1): `pkg_5d324a43344e3e0b40d62ef2`
- `ctr_ef9125bc62f7d51d7dce18a6` old (1): `pkg_63d11a337e11cda0ff623ddc`
- `ctr_ef9125bc62f7d51d7dce18a6` new (1): `pkg_63d11a337e11cda0ff623ddc`

</details>

### sms_backup

| Container | Label | Status | Old | New | Old IDs kept | Unresolved sources |
|---|---|---|---|---|---|---|
| `ctr_af53523912acd51ccbfcb8a6` | si:vault-v1 SMS Backup & Restore Matt Salem | blocked_unresolved | 470 | n/a | n/a | 179 |
| `ctr_beb06b3c0421b5bc9d82a265` | si:vault-v1 SMS Backup & Restore Katrina Kinzel | would_rescan | 320 | 2 | 0 | 0 |

<details><summary>sms_backup: full ID lists</summary>

- `ctr_af53523912acd51ccbfcb8a6` old (470): `pkg_000c071aae995319174db548`, `pkg_0135e50b74724d494a746e63`, `pkg_019d671f76827df7e17b6d99`, `pkg_0329d8c13620c6cc8855813c`, `pkg_0563720acc26583172e69023`, `pkg_06882ee0e137fc44ddab9eca`, `pkg_06df2385e877648a27efd60c`, `pkg_074346900f6350bc338e8af4`, `pkg_093371fcb287f1935bd40d5d`, `pkg_09ec650dec82db6eef521e01`, `pkg_0b64a1778edfcc53e0765332`, `pkg_0b6cf19aca1291f1c063c629`, `pkg_0bacbc0625415503337c60c5`, `pkg_0bad30a85e5c563ad8962a90`, `pkg_0dacb3c77a519a72c8f2795d`, `pkg_0df0f9bf7b1a636d0200bb9e`, `pkg_0ec42004a62818658f798d6e`, `pkg_0ed5399b7cb6d27d63caaccc`, `pkg_0ed63d06ee16537ee11aec80`, `pkg_0f06853018da953a9f589165`, `pkg_0f0f3ef18c0b1880436380f2`, `pkg_0f802120ba1aa8a93f80a8ba`, `pkg_10b519b09f434ccee9f5b614`, `pkg_10b77c773018b7dd1aa1fe32`, `pkg_117656ef79f6b1cea40f8dda`, `pkg_11e536393a6e4550c11526c7`, `pkg_12efa0d0baa1c583e82beef1`, `pkg_171ca111220bce78ba47ffc1`, `pkg_17c6eef3f139cd1cb39d662c`, `pkg_1814639884278c4c63271d31`, `pkg_194552cd8303059c990eaeba`, `pkg_19bedc4b99ee6479bdf80f65`, `pkg_1abd9ad735deb5f7b2ce5da5`, `pkg_1aff1f39b503f840db166d0e`, `pkg_1b2df75ce05d86c93e66c154`, `pkg_1c4554027d119cb51bc73991`, `pkg_1c7fea0028232330196a6d7e`, `pkg_1d2e361f95fde78dba393a48`, `pkg_1d8a7e7976ef6b155a336af1`, `pkg_1db8701a49d2370b54170931`, `pkg_1de741226af4db80ba0c27b1`, `pkg_1f8ef933e804d560a4f38b2e`, `pkg_1fa33761aeabeb7c24dcfbf0`, `pkg_1fb89b86aeff1c1ad224ce92`, `pkg_20f68800ed0038bb9a51d24b`, `pkg_21e7221dbf845d60526543d3`, `pkg_22340bfb112004aa3ec6e65d`, `pkg_237c04740057e8586cb862df`, `pkg_2485f63ec519790ccd143370`, `pkg_26264746d09da96e92fbd32b`, `pkg_267c916597e8759e3b3870aa`, `pkg_26cfa38d13bdbb949b96da1c`, `pkg_2720c46861ab23854909ebdd`, `pkg_282457ea5581bbe6352daf24`, `pkg_285569b76c08029b0f26beab`, `pkg_28eaadf4c11fe670b0026d8b`, `pkg_297450da053ecbb07d874324`, `pkg_29fc4c727901591a405c58f7`, `pkg_2a39cb1c190bcabf09f842b6`, `pkg_2a3d6b418da5c9d75a379ffa`, `pkg_2c417cb010f9bf6edf5d7c45`, `pkg_2cfd9f9c2b77308f07cae962`, `pkg_2d0d47f4cb7c7e2ad480ec22`, `pkg_2d4adf1125d6dd6b9c1c00b9`, `pkg_2e0fc35f0582e8ae45c304f0`, `pkg_2ec5b8de0d2c51f5e2458c4e`, `pkg_2fa7a663cae03c7c5af1b3bb`, `pkg_2fd1ef20061231fedc51f7b8`, `pkg_2ffa5b9ab0aae8d461f30779`, `pkg_30be6fca53e875475ec49404`, `pkg_3295053eb504e8416f12f6e6`, `pkg_344268ca69e2994ea6fe2888`, `pkg_348d2545b6ae36d723ebf6f4`, `pkg_34be2fe3e0d9e9b11bfd169e`, `pkg_34d629f8d49e91eef842b2dc`, `pkg_34d8eb0342fb69d3e795408c`, `pkg_34df4a2d5dc8744de8386fb0`, `pkg_3562cf051ec1034d3ba8d038`, `pkg_356b28bddb32d6607e189fa5`, `pkg_3591757e1c18fec671b17941`, `pkg_3738f657171257a73cf6e7ac`, `pkg_37a5099c2ac4c55b37bb8ed4`, `pkg_37d5de883f39aad785b3daaa`, `pkg_37f942e485c59eec68e6f7f8`, `pkg_38091ce759e0f86c0979cd6d`, `pkg_380b6af97440cff42515de6e`, `pkg_38cad7cafc7840db3103c798`, `pkg_38d95b805f136123e020039c`, `pkg_3912e7d9c215bef0f3e40def`, `pkg_3a4a3fef7f92f94933f4b517`, `pkg_3aac3a71a5cc074cb40f59fd`, `pkg_3bb98a5aa511399c26ae5f02`, `pkg_3d273047b06d76b538b800a5`, `pkg_3d77b91238c0300450485614`, `pkg_3d7ea9c48f839c3a514eed9b`, `pkg_3d8c6d66eccb19811f431d1f`, `pkg_3dfd282abe647704217fe902`, `pkg_3e19491f264e397944fb8998`, `pkg_404e249eb6471c4a7df72e42`, `pkg_4098bfdeed8ddb853898e7f7`, `pkg_40a2f114858d7bbe2de6277b`, `pkg_40ddf5ebc3b2893d3c3e7842`, `pkg_40e384879a97605901345d13`, `pkg_410f97378439c136c2d94edf`, `pkg_4207ad8b58a01738ebfc8f47`, `pkg_4354a919066c4c404181f0e6`, `pkg_437188e81e57ea4e75d31361`, `pkg_43df51f6f6db15e5b7312345`, `pkg_43e4bdbff3aa762c322501f8`, `pkg_442df72a05142c5dd0aa127b`, `pkg_4450c745c0378e2c1fcd2683`, `pkg_44e48ffff030b1ff456944ca`, `pkg_44f226dceff73d9a70830457`, `pkg_454846d9d9f2da13bc0badda`, `pkg_4612c4d3ace6cf0c73c620c5`, `pkg_46faab80d40421d9905f50d9`, `pkg_470a18bdc8d81e08ed87a0ac`, `pkg_47d930f05fb02f8711a698e5`, `pkg_48187967b313a12e6af0c3c9`, `pkg_48ef57f54bc02b89f0f499ae`, `pkg_4998b6748f50665d15009fc6`, `pkg_49a89716815b88d3f579790b`, `pkg_4b8db866552c83bd2baa4d7d`, `pkg_4d09567dba397c9e9825d6b1`, `pkg_4da715d04ebd9ba2a47e89b4`, `pkg_4e7feb31a977353492a56ecb`, `pkg_4efcbd6bf57cd1b8c77f8db0`, `pkg_50662c5a894e52c43d407331`, `pkg_507efaf1a33f96716422cc6f`, `pkg_50b72592559e342e393b64c0`, `pkg_50c67eccf4c68da8d0a11bdb`, `pkg_515594166667acf804eb96b3`, `pkg_52026a9198c42781c15d30af`, `pkg_5242e0209dc305ce98c15d2f`, `pkg_52cebe56b00e2aeb4b5db144`, `pkg_531babc65c1e3e17bc6d8698`, `pkg_533254a0435b0818126d09db`, `pkg_5400cae7f9048af273850331`, `pkg_543d38d214f72eaac8c1ec6e`, `pkg_5451ff331e15be6d33ae6c7e`, `pkg_54ac113007d8076e50a1c2b8`, `pkg_555e3b299367dc3f7d1fc25e`, `pkg_55a061db2f083f927d38c414`, `pkg_56e2e68186433a424f8e8195`, `pkg_57c2a36140a72f2b39206338`, `pkg_5876094f84b29ca9e4aefa82`, `pkg_59b70a95e9b13ab1881c3f33`, `pkg_59f0f65b01017641eeb28e81`, `pkg_5a3b03c570649741079f5b39`, `pkg_5a93cdacd068276e21c07bde`, `pkg_5b38a6f1f47eca242e6fac81`, `pkg_5b89e163a2a223f8522e441e`, `pkg_5bb4f4e5a5a857da7f31a7e2`, `pkg_5c6d74159f7455f2d0676663`, `pkg_5d04519510668e44083acdb8`, `pkg_5e282cb33a16dfdef3ce9acb`, `pkg_5ff6fe53f206ec2a3e2c4636`, `pkg_6029c386dacdfcbc1330e5d8`, `pkg_60737df6e7ee0db0cdb2db60`, `pkg_623be3876e306e8f40e44afe`, `pkg_627d5ca7a54991a116e7b082`, `pkg_62b970c78f871ffb72cb29eb`, `pkg_62fa211564b699bd9ed98144`, `pkg_646a46a503e820584a326c50`, `pkg_6488f02815a23f07e1f22021`, `pkg_64a7fea7223bea2e2146b48a`, `pkg_651671463cb030d93fb1d9fc`, `pkg_658d4cd383e193cdf6fa308b`, `pkg_658e0ec4f70f11b4cdb21b51`, `pkg_65ca28af6f0649c8685f9f8a`, `pkg_6610591339002c1443476e72`, `pkg_67323a5f7318a82e197c607d`, `pkg_678fadd88361a1985f8c065e`, `pkg_67916b927d3152ede7e8573b`, `pkg_67ca1b0cbb8de32324315a94`, `pkg_684859b4911009c24fa0ba9f`, `pkg_68bc48947f910962ca9a9867`, `pkg_696cf91ad8e630e3d9fc10b1`, `pkg_699eb3de2a6a8db85f61bb89`, `pkg_69c3dcd44496d2994eddc34a`, `pkg_6a0cb182b6171d01e54b8d34`, `pkg_6a6827c0b218f65fd9659de9`, `pkg_6b4f4003263e0fd2c9cd6b15`, `pkg_6b80355ef33e5b715c6f4e63`, `pkg_6c629e96639ec9c9ef9151e3`, `pkg_6c7a860bf36aee445f4a6070`, `pkg_6caa17214278bb30aeab2b61`, `pkg_6cdbc9642e9d462f8f0ffef7`, `pkg_6de6eac7c617cb88d3f05dc1`, `pkg_6e5280bd3b0fb96b1fbeb9d9`, `pkg_6ecafab1300d20d2f76bb804`, `pkg_6efb910a729023073fee69e1`, `pkg_70145d019d6498a077c35e4b`, `pkg_70a27b7f989170055b0d8fb9`, `pkg_717aabd06cffeb300b382adb`, `pkg_71831c7f13a86a2bc1c31501`, `pkg_7215c894e24708eed9b4149a`, `pkg_727363403c13f644787f8a05`, `pkg_72e66524d484613bc6123e2e`, `pkg_73117ce74ea3822df50945b9`, `pkg_7588540b4dd827182fd7e4fb`, `pkg_75c34990b350465317e2e328`, `pkg_75edbb5ac4a162708edf5566`, `pkg_765c4747b878966baf7ada06`, `pkg_7841e7c84fcdce39946b118e`, `pkg_784574178763b29a0904dc86`, `pkg_7962ae0d561e5004ecd6f0d3`, `pkg_79ad0a16cc102c2641ee7cb8`, `pkg_79db51613b88a88e14f532d7`, `pkg_7a04f659b6038ebf2add51be`, `pkg_7a9592c2f3be129339e62011`, `pkg_7a9bf574818b2bc7d877685c`, `pkg_7baf7a68039eefd25ad300e6`, `pkg_7bffb9eca37028e5d2fcb02e`, `pkg_7e966758f0ae3d078a8048a0`, `pkg_7eb0edc678dede43de21e1f4`, `pkg_7eba50332b84cc763f5228f8`, `pkg_7f36c44db8d2d7af3e8cfaec`, `pkg_80345b40f33d1a33700df3d1`, `pkg_803df24c5992381ac1dd2ca3`, `pkg_8087ebfc4df54fa693916ef6`, `pkg_81836e14d3bbee8efab0d860`, `pkg_81a91f63fcdc19d89f3de8cb`, `pkg_81d09e69c4f81c2ba16b410a`, `pkg_82ea4c6fb0e46bc35b1a832e`, `pkg_83e58a914eea07f56ff69817`, `pkg_8482227b6f77a1d27088eaf7`, `pkg_850dbad3c87e91adda135c6c`, `pkg_85a322427ee21c53f54c1d42`, `pkg_875ea37c3efea8d88d63839f`, `pkg_879aef9470bd27c8c9e8bb61`, `pkg_87bbd61c8b26a540b9b8cf97`, `pkg_8810cdcb9a27864c0e519679`, `pkg_89115538d9ba49f69a983e3a`, `pkg_894b0351fd2670950206098a`, `pkg_8bb13b07966848c36abee1df`, `pkg_8df40aa75795fc2e0ac74f5a`, `pkg_8e3a97ee90b8a73f68cef772`, `pkg_8e401e663b7d07a6a47e8878`, `pkg_8e98796fde5c3439afd7b1c4`, `pkg_8efd2f7b98dd941fad8c23f2`, `pkg_901e1e8ca3b308f8bd4b9e89`, `pkg_9038a5815895b2f7395adb6a`, `pkg_909af48da9e426ac0c7b4c75`, `pkg_90d715c2058c8b99830b358e`, `pkg_911f8cb5848e6e17e5298683`, `pkg_9166da5a73bb41097c369bf7`, `pkg_919da25f28efdb8eb7cb24bc`, `pkg_91bd4dc7aa2a0bb53799da05`, `pkg_9207e8154e7f9cfef02bea42`, `pkg_9263e03060eefb60b47b6915`, `pkg_927d681e78e6f078eca3511b`, `pkg_93600cfccc8a4515017d0fa6`, `pkg_936f3f7a5dd4c2320be9d775`, `pkg_93a280ce71997a0ad3e23028`, `pkg_93da41ea7365b9457e87c79f`, `pkg_9426f7905c95ef2267c453c9`, `pkg_950214207e29e2ebe1e574b8`, `pkg_95582eaad0d12b948e2479bd`, `pkg_9577bcfc6816209743cc76cc`, `pkg_96e0d2eda5cb85b071df359e`, `pkg_970cb3e7e4a9e330b089e1d9`, `pkg_986a530c7c20ac4c5370991d`, `pkg_9873872732b13568b6aca6df`, `pkg_988953dad02793c7ae8589d5`, `pkg_98e65923602c33d8e716fc55`, `pkg_9988922b7ba1a0c34542d8af`, `pkg_99cbd513fe68aa4cbcf7ed62`, `pkg_99e340aa049ac40c9cb0487b`, `pkg_9a8a4d5697022b9f86472df9`, `pkg_9b10f794226032245779b93a`, `pkg_9b96a16e187cab5dfa823c1d`, `pkg_9c1bcb1fe0ffb71888050d8c`, `pkg_9c77430c2e801639a1c8b05b`, `pkg_9cebce9ad306a56be8a9c771`, `pkg_9dee13cb39f5aafd81dbaf38`, `pkg_9e11931dc1fee912e9e5c8a0`, `pkg_9e1c83819257e1100cc4c963`, `pkg_9e5269f46e15e810d97d1f01`, `pkg_9edf326f0be049c24be8165c`, `pkg_9efacf6ed83deefa248505c8`, `pkg_a0e341f146f951522d2b66ef`, `pkg_a1137ab324ee37d19a2db2cb`, `pkg_a18bec6bdb968ba8036310be`, `pkg_a299a95d393c84d8e6a53a5b`, `pkg_a29eeebb05f99aeed5372643`, `pkg_a2d5bedfd3c2feb37259c8a0`, `pkg_a2dbf9c2555e0e4e68ab7307`, `pkg_a313ea37c8901f2f170c2438`, `pkg_a701a3da813487b1b252efee`, `pkg_a7723861068a06bf6da09d35`, `pkg_a7bc20a98d54b1ce8575f169`, `pkg_a7cb99088c43774b069da3b5`, `pkg_a8a5bcaac4fdccf4108cff3b`, `pkg_abe209a30d571f565d9237de`, `pkg_abe63d15236ca30011db723e`, `pkg_ac06df5a0646ea197bba9e07`, `pkg_ac287d0c88d14bf823118a7a`, `pkg_ac8392886d0817b386e3098f`, `pkg_add5e9bf256c433ec39f21e7`, `pkg_adfac66c99140e81d95b6369`, `pkg_ae39f39df16e7b75051dd5ad`, `pkg_ae4e41e5004f3844ac6c5d62`, `pkg_aef1166406ce1537b271dfde`, `pkg_af162def93194df81737f55e`, `pkg_afc6ea625362098f7e7b9a37`, `pkg_b0d4ef7f50118ed10318fa7d`, `pkg_b0e861affe3a22d76245e0c2`, `pkg_b25c132a5bd97d524e0352a8`, `pkg_b2644ecd1a5ed139f5f551fc`, `pkg_b2abf92e597550cb06691613`, `pkg_b58e7a1ced944a5378dc843a`, `pkg_b5c806bdd428083349e2016f`, `pkg_b6a19c920fae193ac895e67f`, `pkg_b6bde8696aa8105e0184c3b7`, `pkg_b70391369ca368fce70652f8`, `pkg_b71313d16e1d5e00f0a9d015`, `pkg_b82bf9d5e6390453afe3e959`, `pkg_b87256625587f48dc728681f`, `pkg_b93ba753a4758400074bf15c`, `pkg_b93d87bf2691f9a51c1c3f6b`, `pkg_ba3f1af15f30e1ac0e648a6f`, `pkg_ba67fbef365b6bab98694469`, `pkg_bae94a899c4003406ec6b20f`, `pkg_bc2471d7a7ad528570daae91`, `pkg_bc583a0b2cdc50a7c8b34a09`, `pkg_bc8c4183b56d76794cba8667`, `pkg_bd707f164706e784a8919cd4`, `pkg_bdb810f73b4326e94ff9db89`, `pkg_be1e8112a525ee252dca72c5`, `pkg_be3c826af5b76289cdea643d`, `pkg_be551c187831cfe58e9a0d97`, `pkg_bef29645fc90cf372e6481e4`, `pkg_bf0522f159d21dc7b121d856`, `pkg_c0718d3606aadd5f2687aa25`, `pkg_c0afe0a6c342337b9fcfe0c9`, `pkg_c0f506b9258cd875716bd2d9`, `pkg_c28018489572847f882ec40f`, `pkg_c3165d8904c6aec978aed419`, `pkg_c350603396d8235a2384e193`, `pkg_c355051cc6a4a34cb169e171`, `pkg_c35cf7f3d4cf7fa3699525b8`, `pkg_c36cca4dc79aba404eaffb14`, `pkg_c3bd94e614b8515dcd767f04`, `pkg_c4e20c6c0f713009cf4fe04e`, `pkg_c58e56505266ef83d78ba446`, `pkg_c6da0a46ecc39d03ab5f6b8a`, `pkg_c73c234c3afe073d2469edf7`, `pkg_c769e178453fde6ff8239110`, `pkg_c815358d45039cdea1c41fed`, `pkg_c8c1f184dc97fe9aee28f681`, `pkg_ca5c438f4158fb01ddc754da`, `pkg_cada7d8a0736d0f98823d553`, `pkg_cb18b30406a2ac0dce006701`, `pkg_cb4ef7de67957084009db474`, `pkg_cba8cb96f4541b43013b93a3`, `pkg_cbb425069d743373d17a8f86`, `pkg_cbf35a309d9c34f78a76bb47`, `pkg_ccc472191ff677f302a0c142`, `pkg_cd4864486d86a07738308f51`, `pkg_ce293f27b59709a0600f13e5`, `pkg_cf5c2291d5d8cc17370a08c4`, `pkg_cfe3847a2f6f275d61f96640`, `pkg_d0042c185a023ba537c0e371`, `pkg_d050d1df8bb441785f54d7b6`, `pkg_d094378b94fb283fd805cd39`, `pkg_d140a72b45833de9b893d310`, `pkg_d1632d7a331d11649e1827e1`, `pkg_d2a22f32e6292671bfc7b190`, `pkg_d36f0cbdec162c5e0b524606`, `pkg_d3b27087f9895bb8810071f4`, `pkg_d404d2ede3e326ba6c092c14`, `pkg_d45ea4106fbc4f6827f6c15f`, `pkg_d4ff6ad680a9a78b16c59637`, `pkg_d5163d7c0f14b8c71f851d81`, `pkg_d56150d04a78533b47d43a0a`, `pkg_d588769cd015e4f509a124d3`, `pkg_d5f73b41bef45a0c3511a96a`, `pkg_d60c80ad1977583bea42016a`, `pkg_d621dac369dca420128b27d7`, `pkg_d6410e49e23828759b942bef`, `pkg_d6dd738fbf0d5b40558a767b`, `pkg_d71c9db3cbed28dff581c1de`, `pkg_d78a22c8145d09758b8c37bd`, `pkg_d8f0c113867090367c2e1cb1`, `pkg_d94553aadaf292704439dea3`, `pkg_da7c1806f4651f4809842339`, `pkg_da8bb15a2ea04a632ba86505`, `pkg_db21de4f0f309db324a04fad`, `pkg_dbd7ded4a83ee99194ffa963`, `pkg_dd06792ae0c0aa8708ab4f6c`, `pkg_dd20e4e1e608a01a733bde8a`, `pkg_dd34af46e5260e0ac7ba9560`, `pkg_de9faab3c0237fd5115f089f`, `pkg_df702954596f805df14102c4`, `pkg_df7d2d15ef9ccb15a28f2f4b`, `pkg_df99808c012ada2f9951c243`, `pkg_e041997ca9489c0e1a2a4d35`, `pkg_e0562c09b44ace698b43ac7f`, `pkg_e079a6aeadfe5f232657a41c`, `pkg_e0af70cb0588d47fb1d15ade`, `pkg_e15fcf3ed97891e1836c589a`, `pkg_e1c661a51ed9abf6c0d8532f`, `pkg_e1fc3d2faf714bb768efc950`, `pkg_e258475cafe0a5f0e18118ae`, `pkg_e26c7d2e4e50e78bdd78c4d1`, `pkg_e29084d10293d1f111c5e6ea`, `pkg_e3912548acc8003c0b53f871`, `pkg_e3a8073b2ceaa91eeab8b97c`, `pkg_e4307f3053ee2c06a2ee6da3`, `pkg_e472e5ecce75ef075829a0cd`, `pkg_e4959167ecb2659cc353b315`, `pkg_e56034775c72b49683dd6eff`, `pkg_e6ecbed8e5fd18eb9cd66321`, `pkg_e71d6ea171cc2115e10adef5`, `pkg_e72cc45cdb90ebf7bbc9e572`, `pkg_e77ec017a01807fe2ffe4d88`, `pkg_e796515e6419ed8333a00f2b`, `pkg_e7de0f25afbb1eadba36c6c6`, `pkg_e8b314c4f6ac9b8116ae8812`, `pkg_e951ae4aef7e2658777b0184`, `pkg_e9a71ceebe75325ca3639d14`, `pkg_ea4255723bdb022d3f8ba314`, `pkg_ea7965201c95b99c2565a092`, `pkg_ecae4a8fd08d1b11de90644c`, `pkg_ed04a21d92a1256bb59b097b`, `pkg_ed96f286444e40f6ffb8bfab`, `pkg_ee1eb0b8924c5c9e0ad5a8f6`, `pkg_ef2e0d1f9dd81102d8994f60`, `pkg_f03bba7d1da2d9dd217b9d78`, `pkg_f05ea376a362437c116d6079`, `pkg_f089bc228e0f3a8c8efda42c`, `pkg_f141c72188e961fe6f62b92b`, `pkg_f17723494f9c745d51209b3c`, `pkg_f17bd98264a98cea5c38a5d6`, `pkg_f18bdf8d5f051535afa3fd27`, `pkg_f1da7a0ee77ec54c2d8c76da`, `pkg_f26824337bc7cb2ea988a2b4`, `pkg_f2cf589f197d31f149019b1e`, `pkg_f304600cb2c66e30549fb93a`, `pkg_f3afb11a27195564b623548b`, `pkg_f3ebb134a50b56efb5ebb866`, `pkg_f65d29394003f0937881c5f4`, `pkg_f6cd10954baf6a60d8f63bfa`, `pkg_f77982124c7a8f191ce47a16`, `pkg_f84e70f913e0123172efeea3`, `pkg_f8db63b19aa1179b25f1ecd4`, `pkg_f8e79db5fdc3160c5dc0fb84`, `pkg_f93447d03da9d5372fd26a50`, `pkg_fa50c1d11eba0d6df7a0dbae`, `pkg_fa6ab2c5c50ef006949608fc`, `pkg_fa6f261db256741e26fbbf41`, `pkg_fa761c9e45df91dd9a6e268d`, `pkg_facfdb10f8da96799e365cb1`, `pkg_fb5941a1dacd9b3fc508b431`, `pkg_fb6bb49cf227683847464db8`, `pkg_fc25c69a73c963231103d4cb`, `pkg_fc5e3d8ed71639434045823b`, `pkg_fcb4cc2a20dd5e0d589b069f`, `pkg_fcc9ffdbe296bf18a55b93ee`, `pkg_fccfe1d0c9d15602e02f35fb`, `pkg_fd0ffef5d75492278affda51`, `pkg_fdb0f57c9c322a26aef6268a`, `pkg_fdf9d16e6ca4c9fd094bc26a`, `pkg_fe2878917679b20bba9f5b28`, `pkg_fe373ec507c607b518f0bb6c`, `pkg_fe67ff4aa61a7e301d8f7a0a`, `pkg_feac21254eb2f9caf6ae8e48`, `pkg_ff09049f467a327b71c6f947`, `pkg_ffde25b05b6b4c1ad4aee752`
- `ctr_af53523912acd51ccbfcb8a6` new (0): not computed (blocked)
- `ctr_beb06b3c0421b5bc9d82a265` old (320): `pkg_00a4e02212e6c2811a85137f`, `pkg_010fe74f9bd7d194c65b928d`, `pkg_0166ac09824601ac39e46401`, `pkg_01c71f470c7eaa41178738ec`, `pkg_024e3a5f7cc0d5e4552002a3`, `pkg_02cb44c8a75b0bc09c1919c3`, `pkg_043d07969b342002d0abd539`, `pkg_054f148bfa583efa6e735d3a`, `pkg_05edf1eaf80322c71e72c21d`, `pkg_0726db776f9e1a6ca87aa53d`, `pkg_075060dd27a1f62e3d9dccc3`, `pkg_08a25c3e0202ecd34defa44f`, `pkg_091866525dc94353a243c506`, `pkg_09333ba93369af7c8de61e59`, `pkg_09880b916b30e49c7c2a2786`, `pkg_09b41eafde15c01d5e16a30b`, `pkg_09e5a052b7b9adb5bd976bca`, `pkg_0a0bcde66c9b2e1550d65367`, `pkg_0bb5854c9b68ccd34c1b81dc`, `pkg_0bd1b5eca68d9cbfd3a35c19`, `pkg_0c22ed135fad4c6b2c35a63b`, `pkg_0c9f7c08630af078d8c53f16`, `pkg_0d63ca5500fb9b5e90937e6b`, `pkg_0d7d11e0577c765b2acf8aa2`, `pkg_0de573bf8bcb611f6522cf6a`, `pkg_0e01266c6fc4de2cd3a6ad8c`, `pkg_0e9f08a31b32d9c5cf25c220`, `pkg_0f1738aeed19512b074a2d32`, `pkg_0f40e817820586949bfda5bc`, `pkg_0fb344f0cba91205f4ce2092`, `pkg_10e3f44723c029cba4876350`, `pkg_10e658ac4df972590f8c446c`, `pkg_10f343f6683b56feb9fbebf6`, `pkg_117f42e2832509570eb609c8`, `pkg_125b2abfb89bb0adb85f4bb3`, `pkg_12a44cef58f54000473aa53d`, `pkg_14509a2177b2ba65595c8dc1`, `pkg_147de3946dabc72a89e4f2b5`, `pkg_14ca92948a5fb42180192179`, `pkg_16b6c6c334803735bd24d42f`, `pkg_170f4d01ce81ddd2c1c004ef`, `pkg_17b8bcb11a935d885ed0a874`, `pkg_18a1fd1f9f56e96495e44ddc`, `pkg_19459d0a592de3f76cbae34f`, `pkg_1a05cfa5eaed18937827842b`, `pkg_1a504744b6e12fa4e1c86c17`, `pkg_1add0a660165a9b627367984`, `pkg_1b592fa94f84f7c7c19a8af8`, `pkg_1d0a1aa82b2aa47a573cfec4`, `pkg_1d3a0e55fca9ef8d23cc8ff5`, `pkg_206c36a0224c6e5b0a35baa2`, `pkg_217dddb2c793b36187ad21c2`, `pkg_226afe311ef41d2244f68a9c`, `pkg_233fc7ed6bc75be1e7972a72`, `pkg_23eb13f650d5f675c9c52734`, `pkg_25d4fcbc001d0fcfd0b448b7`, `pkg_276bb1a5328e285a6b87a9f7`, `pkg_286d3809e6054498f5e0c8ea`, `pkg_2895b755137379114a6e34cb`, `pkg_28a094e9d885d7d75a285496`, `pkg_2999f0e8baa7cc62edbed4cf`, `pkg_29b804500eeee9c6c45393b5`, `pkg_29be0ca74b18f9d9c6210fa0`, `pkg_29ddd19764fca58f3a16036e`, `pkg_29ef629587892b0e17396024`, `pkg_2abc8e41891fe56c399c54b5`, `pkg_2b18f58e59c5fe5d7d0171c6`, `pkg_2cd2f4eee57d81aa82ac3e3f`, `pkg_2d601182cf2c5b7a7f2b8031`, `pkg_2eb2f8c83929b70dd8ae5136`, `pkg_2f5b73b80dfe8d746d648f10`, `pkg_307f38254e7195d640cfab2d`, `pkg_3134c2e52b92d27f2f2abf7e`, `pkg_3158650e79c16047fbbadf0f`, `pkg_31e96e36c2db70cc3100db4e`, `pkg_32027e3232d6c2fae3cc24ea`, `pkg_3255ebc48b1520907e9cb697`, `pkg_3377506c9ca83421b1a78f93`, `pkg_33a4f8ebe5f490d513bc68dd`, `pkg_341c83eb64bb776084a820d4`, `pkg_359b3c6720f8d19ddf7d0ef4`, `pkg_35aa7133fbb0430f434b9f57`, `pkg_36cc86e4a9fb14401c2d820a`, `pkg_38c0b3c98b20eb6bb41f6c6b`, `pkg_399537d3f9eb7959ac426bbb`, `pkg_3a794b0f6e343479828d3fc1`, `pkg_3b3cbc4a12a8870085032bd6`, `pkg_3b82bce68ca11b7f455da731`, `pkg_3d475b99dae393c14d9b5be0`, `pkg_3f4eb050ae7bdb9010f5213c`, `pkg_40168a6026502bcf4343ccdf`, `pkg_4154245c263702bb9bed1162`, `pkg_41e7f567ae0615ce7a63189d`, `pkg_42208a63fd185decb15559a9`, `pkg_42b3080e0f0105477f3a5888`, `pkg_42e3f1819557d8ab2ea1727b`, `pkg_431d128ce1d68ca3e63f67db`, `pkg_4325a2028a39d3d39a15ddaa`, `pkg_4341acb65211fa58bc220a90`, `pkg_4380b50c665b51141b9029c7`, `pkg_439b0ffc31526d554fd6b714`, `pkg_43b7b38af84e1e955d4ba8b1`, `pkg_43d1611ebcb2fa053f736bb0`, `pkg_448b71abafb3919d374b5fd2`, `pkg_455e44c66c38fad91ca6ca38`, `pkg_45780720a33cf7171833fb51`, `pkg_46104932af4614f558e68929`, `pkg_48b630c20901297cdcae7255`, `pkg_48c8abbe05e8418efda8f35f`, `pkg_49350468ae6973f3188412c0`, `pkg_4a71f9a61b3d038e0a9b6485`, `pkg_4b2a7e79a0ec7c6e671c7085`, `pkg_4e95b5902cbfdc37238b4c8e`, `pkg_50c34255fdb72d67dd736114`, `pkg_5122eb748e5ec38574ae7dd0`, `pkg_56af2798034b9de8369fbc53`, `pkg_56d3bb2e9311ec0175a10a8f`, `pkg_57144e4436a5d1b3bebd1bf2`, `pkg_5760b656ab7a758c15ae5799`, `pkg_579d364c66415f9269aa80ce`, `pkg_57c19d0fa7aff66365e266c7`, `pkg_58594e9a4574f3776047323c`, `pkg_587c9e0b9ead893d0a2d1a5b`, `pkg_59f6e0da516b1fa577480e5b`, `pkg_59f8171fa3c7cfa22b11469b`, `pkg_5b37aaba6a7ff12e8de0757d`, `pkg_5d42e2ecf4230b041faa029c`, `pkg_5f642b0c1484509d565c3a75`, `pkg_61bea0261f2c9643eedd88aa`, `pkg_62e3323e1e5859240d3f3594`, `pkg_63332cb181bc3a69dc2cd590`, `pkg_6391a01a523f1d945f250845`, `pkg_64611af6f03189f5e7535de1`, `pkg_65337e46d7c1b27a7595e0e0`, `pkg_65bc1662bc4575eca691cd81`, `pkg_66946393171cb1d4456842db`, `pkg_66f14563ee216fdb1bc02ccf`, `pkg_69711aede8ce365e02778506`, `pkg_697d4152321ad5ad8db1e39a`, `pkg_6a1d3ae74467ee09efaa0a51`, `pkg_6b33f2f0efde54a2b8a97587`, `pkg_6b5bd590851dba354263060b`, `pkg_6bd83a355e6793ac7316b673`, `pkg_6c70fcb2685db7cb9716be7b`, `pkg_6e87f25e69b6be0f6e67e764`, `pkg_6e92505af6e4e4745a51899f`, `pkg_6f21a8fce7c1a7046d3e014e`, `pkg_6fc86dd0b2abf280415ef36c`, `pkg_722b3dc76351072b005d0d60`, `pkg_726b2847a941f21f4ef77539`, `pkg_746ff3e22efd0ca074f60f5d`, `pkg_76c42663b463a4ada82acf3e`, `pkg_777f36f490c6c4755fa5f022`, `pkg_77b23977bfcb10f57c2bd839`, `pkg_7902747eb4c601e2c32c3f69`, `pkg_7b89e652f4bd5b3125e5f280`, `pkg_80d312165f68146c3bebe17a`, `pkg_80e3bad59a66fe7857e41f26`, `pkg_8113d8520e0fcd538dd87410`, `pkg_841748622b6c4cf47624a8b4`, `pkg_8429818c784a1e409a2e49de`, `pkg_85350a5535d6f47079285a17`, `pkg_8559a06dc4f926f7c5e00489`, `pkg_85a86aaf036dec2fe8101a55`, `pkg_85d03f7c3ce9c227ef5c82a7`, `pkg_85d466e9020ba89e15811ea8`, `pkg_8681574e43c644d1fe273c37`, `pkg_87366eceb33a23edc42adb42`, `pkg_88173be6c6e402d7db2e4ff9`, `pkg_88886420e32cb26a8c6f3981`, `pkg_89382e4f5b878a47f665f7ee`, `pkg_8a1e53b123c87213079c6108`, `pkg_8a7e45e472d0686773221964`, `pkg_8adc76a6e0f17c73b3c1f572`, `pkg_8bad72b4da0b6a6cb5a9090d`, `pkg_8c665a95731bfc684e336e79`, `pkg_8cb67bd70529763c40b37374`, `pkg_8d79af8014c041aac75a2954`, `pkg_8f5d175aa4c0490c9fff67fd`, `pkg_8f5e4deb9924edd603c8b906`, `pkg_902a6edf1b529b2efe829b47`, `pkg_9099a9d304252661bc483938`, `pkg_91bcff572196459ad9ff19ac`, `pkg_920c7d226cf95876ad1d30ed`, `pkg_925b22646feb5e83f34c4349`, `pkg_92e7926f433dcd949fcbf630`, `pkg_93b7c5489411ac5f2b4a8482`, `pkg_946d8f2cc2a4d87c78f12dcf`, `pkg_96730612ca0dc3cc7bb389a4`, `pkg_988579a0f1180f57bd6624bd`, `pkg_98946c13859c6b90370a0b46`, `pkg_9a6d6d398a49b63d023e5d37`, `pkg_9af686d41b893c52bdedfd5d`, `pkg_9b464c8c069455822dba1423`, `pkg_9bc4aca6d0d5334e4b392f5a`, `pkg_9beedb09d2b12df89bb2720b`, `pkg_9d60aa1931823742cb2485df`, `pkg_9e805e602819cc150e0cd2b5`, `pkg_a0d8598df2edf71eb6df4d74`, `pkg_a1b6800287e5681e9de081b4`, `pkg_a32cd94d721b797b71b7594a`, `pkg_a59753156a100e4cd00990b1`, `pkg_a68ccccd671ddc3f2af8ef18`, `pkg_a87aa886afbd1d01de444786`, `pkg_a94e33df9605632df9f8665f`, `pkg_a94f598598e5cb3108bb8eb0`, `pkg_a95cbacf29554ef97c459275`, `pkg_ac331c39df8908e67661a45d`, `pkg_ac979c0705f8e08623734457`, `pkg_acfd0a18332bdac95562d219`, `pkg_b0835a063685e8073e13a15d`, `pkg_b08795fd7e9d0e90c90015e3`, `pkg_b0b0bf3337306e8ab1f980f8`, `pkg_b189dd2edfc0c2a4463e91c2`, `pkg_b4521d8ce90cd47af4e7559c`, `pkg_b495368efc787192a2d1cf49`, `pkg_b4ab8526beb3fb294c1e0edf`, `pkg_b4c9a041717131950b3a856f`, `pkg_b5a70cca87351d6166258ae2`, `pkg_b67874ee55ce9bfa9bf0d050`, `pkg_b6918404c1011e02eed83db3`, `pkg_b86cb581b8017a03769d1e18`, `pkg_b889721d100edae94387c9c1`, `pkg_b9301a9079b1045d254eceec`, `pkg_ba534abf349ea56bcf71fa27`, `pkg_ba54aaa1277cec6b289e0e0d`, `pkg_bb407837cb40d2cddd18e38a`, `pkg_bbe42b5dad80b454351b4339`, `pkg_bc0f9e4e110bef1496aebcb3`, `pkg_bd9678a3eb5e72b3f7adfb76`, `pkg_be5ccbf13b4af9dd2a3aa8fb`, `pkg_be99a95bb3fdf5421345515f`, `pkg_bec125fe7e3d47060bde6a68`, `pkg_bf3f96258637309de01d8186`, `pkg_bfeb7190feef7cb42f8946bd`, `pkg_c0ec147f8f5338f84f03cbb1`, `pkg_c16caa36f3c76fda82590171`, `pkg_c1a56842c982c7d8b400f101`, `pkg_c2affb29f8e55028866f9275`, `pkg_c34b38d3c00c2e94a82ef74c`, `pkg_c44a6101c27f71c5a231fb12`, `pkg_c4c605dbbafd6f9291e70b3d`, `pkg_c5d4650b5fbe7f27b54f8d60`, `pkg_c64b35e5f9bbd6f74e512d83`, `pkg_c70d10afcb17e3ed0942a63e`, `pkg_c7608d79b9c0ac4398faca25`, `pkg_c7a197466842bc76178d61da`, `pkg_c8a2ab970f2da05a4c411c38`, `pkg_c8c60ca9767fcc890accef5c`, `pkg_c94fee3ee9754c46683f41e0`, `pkg_c9c6a634b7f3f5f315341d2a`, `pkg_caaafa95f2a7f11f1f969c32`, `pkg_cb8215fd0cbaca040651d6b9`, `pkg_cc552cd35c1c6c5d2fa52f25`, `pkg_cee1f2013cebfc1592cc7708`, `pkg_cf95e6ed81facd779b2a15fb`, `pkg_d13d6380bdc655b547f24dfd`, `pkg_d1bc859cdd47ae53042df5f1`, `pkg_d42a5d6ad2a514b035e02818`, `pkg_d4901ce577b6c81307e8d7ff`, `pkg_d510c8fd71c6151c242deb7e`, `pkg_d51a3e31ad3a4e7aa6274a33`, `pkg_d539538a7f50b15c4e06fb03`, `pkg_d74cb7db14b1ddf58f9000e6`, `pkg_d8b2bcc42bf1dad225b071a0`, `pkg_d8d7c0feb7dceab286a5cae9`, `pkg_db45b3be254462d53d459528`, `pkg_db622ad15b31e8bc104ea08e`, `pkg_dc06f5d7d0da9b48bb61ab6f`, `pkg_dcea7b2bf5f25a8083b1c161`, `pkg_ddc4347c97b7dec6dc3503b0`, `pkg_e0bce246dde243207c4e9460`, `pkg_e0f993172ab05a9b9b1b51a6`, `pkg_e11cf2fc21e6a3d1847c16ae`, `pkg_e134482ee9d4c1fd3812fa19`, `pkg_e17bac8d338afe86f280d7ff`, `pkg_e23f25141d697916d0fc08cd`, `pkg_e310fd1bb4251ec2c90251cb`, `pkg_e3b4685fcfe942e5953a6d2e`, `pkg_e5ece1e6c1d67cdb8604c3d6`, `pkg_e6323049c8ff3a0d85daf661`, `pkg_e6e0fcc3d5a9aae1398f0d3b`, `pkg_e6f01094cfac13dc616607a8`, `pkg_e744690313ebff6cb75ad38c`, `pkg_e76446ae5fae42fc79bc4ecb`, `pkg_e83f503b72ecbcc42e0a6ada`, `pkg_e8481a1de537dd7f3fe52159`, `pkg_e92ca1625b36d16bc33cfef1`, `pkg_eac0e1742b2534338b2bc78d`, `pkg_eae348b4f1de4e0a40188d4b`, `pkg_ebdbe12c0cb815acde04ae57`, `pkg_ec5612b61e792497b45ddc64`, `pkg_ee4ef5da2afe0e8307be0289`, `pkg_ef6a189cd1743d7d3f886b6e`, `pkg_efb737e4b61e65177697786d`, `pkg_f03dc990ac14081e4b9e2445`, `pkg_f11194ed2b7c632dfae2de21`, `pkg_f1471ab9be7f7af8b2317a50`, `pkg_f46e133ac1a6c7b7c1aaef4d`, `pkg_f54cbe56e54eaa9ddd253f56`, `pkg_f63ca364124576b036e73534`, `pkg_f6957c03a20fd7c7ce266905`, `pkg_f6c87c6442eed607ab07e67c`, `pkg_f7285363b6e57741bb3087aa`, `pkg_f74143e1978f0a779e24d0ef`, `pkg_f789c9c98da8b376133d4dce`, `pkg_f8039fb5bb3d8c4e6e88027d`, `pkg_f84e61510ef176894b7669ed`, `pkg_f8b675ab12b386dde0dacf6e`, `pkg_f9bd388a3225376d127d3826`, `pkg_fa3c4f0d322c12f9e1464b83`, `pkg_faae2d56a02a174da317d5f3`, `pkg_fb4d3d13031a5c51078e5d61`, `pkg_fbf5369b3ab2b69825291d2c`, `pkg_fc6074516e243523bea48445`, `pkg_fd253e584961cfd23a6ebd4f`, `pkg_fdcaa44cdf27c498761203fe`, `pkg_ff3bfac3cd1e9fa7c54acfce`, `pkg_ff76bcaa86ea6d5fd4b53013`, `pkg_ff94e6ea1196408c83aadc1c`
- `ctr_beb06b3c0421b5bc9d82a265` new (2): `pkg_c8d784c3c6e0734cd4612154`, `pkg_ec51206df1809215234a6deb`

</details>

## Blocked containers (sources that do not resolve now)

These keep their old rows even with `--apply`. The files are not at the path the configuration allows (spot check through
OpenList: e.g. `Evidence/Phone Records/Messages with Katrina/SMS backup` does not exist under `archive/vault/v1/`, and
`Snap_Export_2025-04-25/html/chat_history/` holds one page). Whether they moved elsewhere in B2 was not checked.

| Container | Provider | Label | Sources | Unresolved | First unresolved path |
|---|---|---|---|---|---|
| `ctr_086930a5fde172601e526f08` | facebook | si:vault-v1/meta-2025-Feb-21-07-10-49 | 2007 | 513 | `facebook-potentiallycursed85-2025-02-21-nT7fhzNn/your_facebook_activity/messages/inbox/katrinakinzel_1614217831996100/message_1.json` |
| `ctr_5a6702d6afccee34a56f9e7e` | google_takeout | si:vault-v1 Takeout 20250720T014608Z-1 | 1 | 1 | `takeout-20250720T014608Z-1-001.zip` |
| `ctr_97974958a862c472b7ebeb35` | google_takeout | si:vault-v1 Takeout 20260107T012130Z-3 | 1 | 1 | `Phone backup /takeout-20260107T012130Z-3-001.zip` |
| `ctr_98f420971325df5428c7276e` | google_takeout | si:vault-v1 Takeout 20250821T181249Z-2 | 1 | 1 | `takeout-20250821T181249Z-2-001.zip` |
| `ctr_9ba7641c7d4825698f88a6f2` | google_takeout | si:vault-v1 Takeout 20250525T135649Z-1 | 4 | 2 | `Takeout Data/Takeout Data1/Takeout (copy 2)/takeout-20250525T135649Z-1-002.zip` |
| `ctr_ac03963d178c646b215f6368` | phone | vault-v1/Evidence/Phone Records | 5 | 1 | `+19062044529 - Jake/index.html` |
| `ctr_af53523912acd51ccbfcb8a6` | sms_backup | si:vault-v1 SMS Backup & Restore Matt Salem | 1020 | 179 | `Evidence/Phone Records/Messages with Katrina/SMS backup/sms-20250703043427.xml` |
| `ctr_c12991b4fb7c5850ee5ec4e8` | google_takeout | si:vault-v1 Takeout 20250720T014513Z-1 | 1 | 1 | `takeout-20250720T014513Z-1-001.zip` |
| `ctr_d9b9c5cd5cb9fa1f18135aa6` | google_takeout | si:vault-v1 Takeout 20250821T181249Z-1 | 17 | 14 | `New Folder/takeout-20250821T181249Z-1-014.zip` |
| `ctr_dd8be3c7326c16642077ccc1` | google_takeout | si:vault-v1 Takeout 20250720T023503Z-1 | 1 | 1 | `takeout-20250720T023503Z-1-001.zip` |
| `ctr_ebc2a18360363404910c9076` | snapchat | vault-v1/social backup | 2600 | 30 | `fb/recup_dir.862/f419501344.jpg` |
| `ctr_ec8530ffb11f58a52621ea87` | google_takeout | vault-v1 (files directly here) | 6 | 1 | `takeout-20251102T161307Z-001.zip` |
| `ctr_ed1161881ed5d6308f45131e` | snapchat | vault-v1/Snap_Export_2025-04-25 | 73 | 59 | `html/chat_history/subpage_ashwilso31.html` |
| `ctr_ee660a57dd757058ac1cb178` | google_takeout | si:vault-v1 Takeout 20251102T161307Z-1 | 1 | 1 | `takeout-20251102T161307Z-1-001.zip` |
| `ctr_f5e60159c4103ef0794ba4c1` | snapchat | si:vault-v1/Snap_Export_2025-04-11 | 1139 | 41 | `chat_media/2024-03-10_b~EiQSFUxTNkN3M29qNkNKMFRGOUozdXFKWhoAGgAyAQNIAlAEYAE.mp4` |
| `ctr_fb235ace77f8ec0bb8b8e810` | google_takeout | vault-v1 (files directly here) | 6 | 1 | `takeout-20251102T161307Z-001.zip` |

## check-sources

The full run (`candidates check-sources`, all 92 containers, started 14:32:26Z) printed nothing for 44 minutes: after
its first ~11.9 MB of reads it stayed CPU-bound with no further I/O, so it was stopped (SIGTERM, exit 143) at
15:16:28Z. It was then run once per container (`--container <id>`, each capped at 180 s), 15:25:12Z to 2026-11-16T16:05:31Z.

| Measure | Count |
|---|---|
| containers_checked | 92 |
| containers_ok | 68 |
| containers_exit3_unresolved | 18 |
| containers_timed_out | 6 |
| sources | 32841 |
| current | 11967 |
| stale | 15742 |
| unresolved | 5132 |

The totals above leave out these 6 containers, which timed out at 180 s with no result. They hold most of the
273,698 stored occurrence rows (the largest: 78,882, 72,805, 53,564, 18,677, 11,183; the first one, 5,746 rows for a
one-zip container, is also where the full run stalled). Whether they are only slow or never finish was not established:

- `ctr_00e29775e1927c6713ea5f6e` (google_takeout, openlist/b2/salem-data/vault/google-takeout/takeout-20250722T235800Z-5)
- `ctr_995eb3b1d7bad8e23808fa05` (google_takeout, openlist/b2/salem-data/vault/google-takeout/takeout-20250215T072202Z)
- `ctr_af53523912acd51ccbfcb8a6` (sms_backup, si:vault-v1 SMS Backup & Restore Matt Salem)
- `ctr_d9b9c5cd5cb9fa1f18135aa6` (google_takeout, si:vault-v1 Takeout 20250821T181249Z-1)
- `ctr_f91d03935c5882a883426f64` (google_takeout, openlist/b2/salem-data/vault/google-takeout/takeout-20231119T033545Z)
- `ctr_fd8c4e61a19fbfb5adf1ebdf` (google_takeout, openlist/b2/salem-data/vault/google-takeout/takeout-20240428T034813Z)

<details><summary>Per container</summary>

| Container | Provider | Exit | Seconds | Sources | Current | Stale | Unresolved |
|---|---|---|---|---|---|---|---|
| `ctr_00e29775e1927c6713ea5f6e` | google_takeout | 124 | 180 |  |  |  |  |
| `ctr_013862bbc3eb66012fd77f61` | google_takeout | 0 | 5 | 28 | 28 | 0 | 0 |
| `ctr_01be1790d257ced40dee01cf` | phone | 0 | 3 | 2 | 0 | 2 | 0 |
| `ctr_02681bf2e2f5ca757647f45f` | google_takeout | 0 | 15 | 362 | 362 | 0 | 0 |
| `ctr_07defe7f5746724c7253242d` | google_takeout | 0 | 13 | 291 | 291 | 0 | 0 |
| `ctr_086930a5fde172601e526f08` | facebook | 3 | 22 | 3605 | 0 | 2579 | 1026 |
| `ctr_13f6c20db18fc1f88cdef648` | google_takeout | 0 | 24 | 579 | 579 | 0 | 0 |
| `ctr_165bb329317dfa07cbbc45d4` | snapchat | 0 | 3 | 23 | 0 | 23 | 0 |
| `ctr_21ce6572cc26e53f439db022` | google_takeout | 0 | 17 | 361 | 361 | 0 | 0 |
| `ctr_2237a8d36812128875408212` | google_takeout | 0 | 3 | 32 | 0 | 32 | 0 |
| `ctr_22686a27f37b6eb228a32e6c` | google_takeout | 0 | 4 | 4 | 4 | 0 | 0 |
| `ctr_2691770c3ff8ca0317ac0214` | google_takeout | 0 | 19 | 398 | 398 | 0 | 0 |
| `ctr_2808071326ad7e735a48a7b5` | generic | 0 | 3 | 4 | 0 | 4 | 0 |
| `ctr_2ab045dcf82d395b405370c5` | phone | 0 | 10 | 177 | 0 | 177 | 0 |
| `ctr_2f1b78b4c15596e8e8c894bc` | google_takeout | 0 | 6 | 80 | 80 | 0 | 0 |
| `ctr_316aabdc54a2f945faab6eba` | google_takeout | 0 | 4 | 4 | 4 | 0 | 0 |
| `ctr_36f9200bc912bd10b5e299d5` | google_takeout | 0 | 59 | 1484 | 1484 | 0 | 0 |
| `ctr_3b2b4d266446dc05ba815f14` | phone | 0 | 14 | 372 | 0 | 372 | 0 |
| `ctr_3c5727c78d1aa52875d9fa29` | generic | 0 | 3 | 1 | 0 | 1 | 0 |
| `ctr_43086913ee2d8d922f111ee3` | phone | 0 | 3 | 2 | 0 | 2 | 0 |
| `ctr_433d89195d82e2a00b918003` | phone | 0 | 3 | 2 | 0 | 2 | 0 |
| `ctr_45c256d7076987c114cd33dd` | google_takeout | 0 | 3 | 1 | 1 | 0 | 0 |
| `ctr_45e6ed9108f061d44a6612b5` | google_takeout | 0 | 6 | 76 | 76 | 0 | 0 |
| `ctr_46b870dfbcf95c5c943536d6` | google_takeout | 0 | 9 | 170 | 170 | 0 | 0 |
| `ctr_4c97c20f47b8e640715ea722` | ai_chat | 0 | 3 | 4 | 0 | 4 | 0 |
| `ctr_4d77950a9836031428bbf362` | google_takeout | 0 | 3 | 4 | 4 | 0 | 0 |
| `ctr_54513f0823e30fb91bc63cea` | generic | 3 | 9 | 144 | 0 | 140 | 4 |
| `ctr_555c0e13a712b39e04fbd480` | google_takeout | 0 | 49 | 1192 | 1192 | 0 | 0 |
| `ctr_56b0d1551f10553ae5282106` | facebook | 0 | 3 | 20 | 0 | 20 | 0 |
| `ctr_5a6702d6afccee34a56f9e7e` | google_takeout | 3 | 4 | 28 | 0 | 0 | 28 |
| `ctr_5c6db1b81b40db0e860ce03c` | snapchat | 0 | 5 | 3 | 0 | 3 | 0 |
| `ctr_5c82aaf65e6f760f52b6cbe1` | phone | 0 | 3 | 2 | 0 | 2 | 0 |
| `ctr_62bb02978920cfe7e6a83ae3` | ai_chat | 0 | 4 | 28 | 0 | 28 | 0 |
| `ctr_64a81e787c44f3693ef0b6ba` | google_takeout | 0 | 11 | 292 | 0 | 292 | 0 |
| `ctr_66f1aee0a82fe3510c8f6367` | generic | 3 | 163 | 4266 | 0 | 3186 | 1080 |
| `ctr_67bb15d7bc19c85cd40385c7` | google_takeout | 0 | 3 | 2 | 2 | 0 | 0 |
| `ctr_68eeac95355d4b7436564a3e` | facebook | 0 | 9 | 124 | 0 | 124 | 0 |
| `ctr_6970819bf7acc45d9567b2b4` | phone | 0 | 4 | 8 | 0 | 8 | 0 |
| `ctr_6b6de23a957eb8ba69c4ab58` | generic | 3 | 5 | 83 | 0 | 73 | 10 |
| `ctr_6db9b87c885a09b394e73079` | generic | 0 | 4 | 8 | 0 | 8 | 0 |
| `ctr_72548e0f7f3688a712db4045` | phone | 0 | 3 | 8 | 0 | 8 | 0 |
| `ctr_7524f2a1ba6df21454a667a7` | google_takeout | 0 | 3 | 1 | 1 | 0 | 0 |
| `ctr_7666914ed7aa9f0f25d9ac79` | google_takeout | 0 | 3 | 2 | 0 | 2 | 0 |
| `ctr_7f72c23458cd7142e73d758e` | generic | 0 | 3 | 8 | 0 | 8 | 0 |
| `ctr_7fbeeec9521a03a05d44dc0b` | phone | 0 | 3 | 6 | 0 | 6 | 0 |
| `ctr_882ee1528b474d536134ef42` | google_takeout | 0 | 6 | 65 | 65 | 0 | 0 |
| `ctr_89f8a9372d9b7f0a5b4f0988` | phone | 0 | 37 | 989 | 0 | 989 | 0 |
| `ctr_8a6e38f54289812026f56151` | facebook | 0 | 108 | 2787 | 0 | 2787 | 0 |
| `ctr_8d6419f99172ceeb830d8e42` | google_takeout | 0 | 136 | 2833 | 2833 | 0 | 0 |
| `ctr_97974958a862c472b7ebeb35` | google_takeout | 3 | 10 | 24 | 0 | 0 | 24 |
| `ctr_97f94f36943711c54dd58d7d` | phone | 0 | 3 | 4 | 0 | 4 | 0 |
| `ctr_98f420971325df5428c7276e` | google_takeout | 3 | 51 | 1192 | 0 | 0 | 1192 |
| `ctr_995eb3b1d7bad8e23808fa05` | google_takeout | 124 | 181 |  |  |  |  |
| `ctr_9b1e65f4463d840acd31f662` | google_takeout | 0 | 61 | 1504 | 1504 | 0 | 0 |
| `ctr_9ba7641c7d4825698f88a6f2` | google_takeout | 3 | 13 | 471 | 0 | 2 | 469 |
| `ctr_a13753f2b0766264f9d9c7f2` | generic | 0 | 4 | 20 | 0 | 20 | 0 |
| `ctr_a87e2b76591b6c30ff4f82ba` | google_takeout | 0 | 3 | 4 | 4 | 0 | 0 |
| `ctr_ac03963d178c646b215f6368` | phone | 3 | 4 | 29 | 0 | 27 | 2 |
| `ctr_aeb03fd7e1d363c966e5b9b4` | google_takeout | 0 | 55 | 1480 | 1480 | 0 | 0 |
| `ctr_af53523912acd51ccbfcb8a6` | sms_backup | 124 | 181 |  |  |  |  |
| `ctr_b0b1228eb9a658e8acc566b1` | google_takeout | 0 | 5 | 63 | 63 | 0 | 0 |
| `ctr_b87840501c5a3685d6b48770` | generic | 0 | 13 | 287 | 0 | 287 | 0 |
| `ctr_ba96bab5fcac3138b04d639d` | facebook | 0 | 6 | 38 | 0 | 38 | 0 |
| `ctr_bb8029f6352aa2b0762a9305` | google_takeout | 0 | 3 | 3 | 3 | 0 | 0 |
| `ctr_beb06b3c0421b5bc9d82a265` | sms_backup | 0 | 9 | 352 | 0 | 352 | 0 |
| `ctr_c12991b4fb7c5850ee5ec4e8` | google_takeout | 3 | 24 | 579 | 0 | 0 | 579 |
| `ctr_c4ad4bb03245f382d7003464` | generic | 0 | 3 | 13 | 0 | 13 | 0 |
| `ctr_ca06d79616bfff756ad38f61` | google_takeout | 0 | 6 | 63 | 63 | 0 | 0 |
| `ctr_ce19e21e38c0d842bc14df4f` | generic | 0 | 4 | 7 | 0 | 7 | 0 |
| `ctr_ce405002f085564dda10ea90` | ai_chat | 0 | 4 | 88 | 0 | 88 | 0 |
| `ctr_cf9797828f634bfcf0c92edb` | google_takeout | 0 | 18 | 469 | 469 | 0 | 0 |
| `ctr_d11a5f7999bf29727f47a3a2` | google_takeout | 0 | 13 | 300 | 300 | 0 | 0 |
| `ctr_d516101deefec831db2edfb8` | generic | 0 | 3 | 15 | 0 | 15 | 0 |
| `ctr_d9b9c5cd5cb9fa1f18135aa6` | google_takeout | 124 | 180 |  |  |  |  |
| `ctr_da9ff76757c1bd1772a52439` | phone | 0 | 4 | 8 | 0 | 8 | 0 |
| `ctr_dd8be3c7326c16642077ccc1` | google_takeout | 3 | 9 | 170 | 0 | 0 | 170 |
| `ctr_e1142618f9ed137c5a8bf442` | google_takeout | 0 | 7 | 82 | 82 | 0 | 0 |
| `ctr_e5c960c3d101f7accb69892d` | phone | 0 | 6 | 79 | 0 | 79 | 0 |
| `ctr_e6a30b59dbbe388bf321bfe5` | generic | 0 | 4 | 29 | 0 | 29 | 0 |
| `ctr_ebc2a18360363404910c9076` | snapchat | 3 | 91 | 2620 | 0 | 2590 | 30 |
| `ctr_ec8530ffb11f58a52621ea87` | google_takeout | 3 | 11 | 7 | 0 | 5 | 2 |
| `ctr_ed1161881ed5d6308f45131e` | snapchat | 3 | 4 | 134 | 0 | 25 | 109 |
| `ctr_ee660a57dd757058ac1cb178` | google_takeout | 3 | 17 | 359 | 0 | 0 | 359 |
| `ctr_ef83b96d9f42aed30cc1f209` | google_takeout | 0 | 3 | 1 | 1 | 0 | 0 |
| `ctr_ef9125bc62f7d51d7dce18a6` | phone | 0 | 2 | 4 | 0 | 4 | 0 |
| `ctr_f0c7769aedfc4be6fcf358c4` | google_takeout | 0 | 5 | 63 | 63 | 0 | 0 |
| `ctr_f5e60159c4103ef0794ba4c1` | snapchat | 3 | 10 | 1209 | 0 | 1168 | 41 |
| `ctr_f718c18c838e82acde1b9b03` | generic | 0 | 3 | 21 | 0 | 21 | 0 |
| `ctr_f91d03935c5882a883426f64` | google_takeout | 124 | 180 |  |  |  |  |
| `ctr_fb235ace77f8ec0bb8b8e810` | google_takeout | 3 | 4 | 7 | 0 | 5 | 2 |
| `ctr_fc4c20206c1dde258ad65a5e` | generic | 3 | 6 | 78 | 0 | 73 | 5 |
| `ctr_fd8c4e61a19fbfb5adf1ebdf` | google_takeout | 124 | 181 |  |  |  |  |

</details>

## Not done

- `candidates rescan --apply` was not run. Matt reviews this first.
- `check-sources` has no result for the 6 timed-out containers; the full run did not finish (see above).
- Where the 16 blocked containers' files are now (if anywhere in B2) was not looked up in the catalog.
