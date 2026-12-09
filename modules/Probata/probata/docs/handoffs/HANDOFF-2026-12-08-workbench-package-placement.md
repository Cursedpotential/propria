# Workbench Package placement

## State on December 8, 2026 Eastern

- **DEAD** No service retirement in this slice.
- **PIVOTED** The Sources screen reviews saved Studio file versions inline, then uses the Platform Apply operation. Browse and Search find originals. Cells opens the placed Packages and their file reader.
- **RULINGS** Keep Concept 02 with Cell and placement below the picker on desktop. Create Cell immediately updates and selects the destination while preserving the Package draft. Apply the exact reviewed source versions.
- **UNCOMMITTED** No implementation changes remain. Other chats still have work in the shared checkout.
- **BLOCKED ON OWNER** No decision is needed to finish this workflow. The application-wide destination names and domain, source, device and ownership categories were outside this placement release.

## Verified production behavior

- The live browser created and selected `workbench_placement_check_20261208` (`ctr_8dba1f2a5c07c8db286ac7866a461da1`), opened its row in Cells and returned with `placement_check_readme` still in the draft. The initial Package is `pkg_c5ee5b0b6e32e186a9db7ac2c5437343`, Activity `placement_7dbdf33a87177afa8fc449c07f0675bb`, receipt `afe20f0a0e9245293853ee56fdfdf0aa` and Cell revision 2.
- The second browser run used the same Cell and placed `placement_check_receipt` (`pkg_06805458181c74e42e9f72df9295cb9a`, receipt `895fa7184ed701930d76abbdff74a34e`, revision 3). The browser saw the completed placement and opened that exact Package. Both Package folders include the file, `.PACK/manifest.json` and `.PACK/package.yaml`. B2 readback verified both checksums against the existing public transfer-canary source, which remains at its original key.
- The live 390 px view reopened the first Package, rendered its Markdown text, and measured 390 px document scroll width. In the same live pass, checking a real Search result did not open its preview. The query, Type filter and selected result survived switching Browse and Search.
- The builds ran on the existing ovh-files devbox. Production and Storybook builds passed. Scoped frontend lint returned zero errors and two prior warnings in `package-view.tsx`. The existing Studio contract smoke has one inherited compact-workspace assertion for the old `Containers` label. The changed preparation/Apply assertion passed.

## Changes and release evidence

- `4f8f1108e` joins the reviewed UI to Studio preparation and direct Apply. The preparation stores exact, complete file selections and reuses their immutable pins on replay.
- `24e3e4eed` treats the optional catalog source ID as missing when Surreal omits it from an Activity receipt. The existing completed Activity returned 200 with the native receipt after rollout `mfrlfesiw5hmgkf8bru4xvx5`.
- `6aea26570` reads the stored Package type in the reader. `f4b9ff5f5` contains horizontal table scrolling inside the narrow Cell view. They were served by Platform API rollout `1iuwrdudc9hptrtlipekmd6a`.
- `6546e96a0` opened the exact B2 destination version for supported text-like placed file previews through the existing Studio route. Platform API rollout `zj1wyawi2yqvhwamq3oidjin` finished at this commit. The second Package's Preview returned 200 and the same version as its saved Package member while its mounted path still returned ENOENT. The 14,854 preview bytes matched the original SHA-256 `9efa76721c026a98b545fdf486f9136236b89257aae29f187c1fa0c2c8bf7a79`. The live 390 px browser reopened the second Package and rendered the file text at 390 px document width.

[Workbench Sources](https://workbench.int.mitechconsult.com/workspace?view=units&src_data=browse) · [Stele TASK-72](https://app.stele-ai.dev/p/propria-bhian/nodes/TASK-72) · Engram `conv_oru-IXrDKFxiqnIcgagFa`
