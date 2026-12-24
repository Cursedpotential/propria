// Proposals review screen: the pure reading of proposals (summary, order, error wording) and its routes.
// Pure-function and source checks only; they prove no live behaviour. The live list and detail are checked on the deployed Workbench.
// Byline: Claude Code · Opus 5.5 · 2026-11-12. Blocks (S4): Claude Code · Opus 5.5 · 2026-11-16.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";
import test from "node:test";
import ts from "typescript";

function load(relative) {
  const source = readFileSync(new URL(relative, import.meta.url), "utf8");
  const code = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
    },
  }).outputText;
  const module = { exports: {} };
  runInNewContext(code, {
    module,
    exports: module.exports,
    require: (id) => {
      throw new Error(`Unexpected runtime dependency: ${id}`);
    },
    Date,
    Number,
  });
  return module.exports;
}
const p = load("../src/lib/studio-proposals.ts");

// The shape of the real pending proposal on 2026-11-12 (create container "chatgpt", proposed by an agent).
const created = {
  proposal_id: "prop_9ac67e6e206dad5b2c1648b80a7ccb2b",
  kind: "create_container",
  target: "",
  state: "pending",
  fingerprint:
    "c501adbaa4b68aacd6c8059864749a6d6bbde0962c8c4c26c267eb656f0113a6",
  proposed_by: "keycloak-sa:052b7b25-85e4-4112-a247-0302a3160c93",
  proposed_at: "2026-11-12T22:27:25.604468+00:00",
  request: {
    basis_enumeration_id: null,
    label: "chatgpt",
    request_key: "propose-container-chatgpt-20261112",
  },
};
const adopt = {
  ...created,
  proposal_id: "prop_b",
  kind: "adopt_packages",
  target: "ctr_1",
  state: "approved",
  proposed_at: "2026-11-12T23:00:00Z",
  request: {
    request_key: "k",
    expected_membership_revision: 1,
    packages: [
      { proposal_id: "pkg_1", proposal_revision: "f1" },
      { proposal_id: "pkg_2", proposal_revision: "f2" },
    ],
    member_decisions: [{ entry_id: "e1", decision: "exclude" }],
    edits: [],
  },
};
const failed = {
  ...created,
  proposal_id: "prop_c",
  state: "failed",
  proposed_at: "2026-11-11T00:00:00Z",
};
const rejected = {
  ...created,
  proposal_id: "prop_d",
  state: "rejected",
  proposed_at: "2026-11-13T00:00:00Z",
};
const newerPending = {
  ...created,
  proposal_id: "prop_e",
  proposed_at: "2026-11-12T23:59:00Z",
};

test("pending first (newest first), then failed, approved, rejected; input untouched", () => {
  const input = [rejected, adopt, failed, created, newerPending];
  assert.deepEqual(
    [...p.sortProposals(input).map((x) => x.proposal_id)],
    ["prop_e", created.proposal_id, "prop_c", "prop_b", "prop_d"],
  );
  assert.equal(input[0], rejected);
  assert.equal(p.waitingCount(input), 2, "a failed attempt stays in history without counting as a pending decision");
});

test("each kind reads in plain words from its own request", () => {
  assert.match(
    p.proposalSummary(created),
    /Create a new, empty cell named “chatgpt”\. No files are adopted or moved\./,
  );
  assert.match(
    p.proposalSummary(adopt),
    /Place 2 Packages in Cell ctr_1, with 1 file decision\./,
  );
  assert.match(
    p.proposalSummary({
      ...created,
      kind: "edit_membership",
      target: "ctr_2",
      request: {
        edits: [{ operation: "remove_package", package_id: "pkg_9" }],
      },
    }),
    /Cell ctr_2 holds: 1 layout edit/,
  );
  assert.match(
    p.proposalSummary({
      ...created,
      kind: "reassign_package",
      target: "pkg_3",
      request: {
        source_container_id: "ctr_a",
        target_container_id: "ctr_b",
        reason: "wrong case",
      },
    }),
    /Move Package pkg_3 from Cell ctr_a to Cell ctr_b \(“wrong case”\)/,
  );
  assert.equal(
    p.editText({
      operation: "set_relative_path",
      association_id: "a1",
      path: null,
    }),
    "Clear the folder path of association a1",
  );
  assert.equal(
    p.editText({
      operation: "create_package",
      label: "Texts",
      member_entry_ids: ["x", "y"],
    }),
    "Make a new package “Texts” from 2 listed files",
  );
  assert.equal(
    p.decisionText({ association_id: "a2", decision: "include" }),
    "Include association a2",
  );
});

test("an agent's service account is named as an agent", () => {
  assert.equal(p.proposerLabel(created.proposed_by), "Agent (service account)");
  assert.equal(
    p.proposerLabel("keycloak:b9da3042-31cb-4f82-84b9-5e3f29290620"),
    "Owner sign-in",
  );
});

test("refusals are worded by code first: 403 is Matt-only, proposal_decided is already decided, other 409s are conflicts", () => {
  assert.match(
    p.proposalErrorText({
      status: 403,
      code: "http_error",
      message: "Only Matt creates containers…",
    }),
    /^Only Matt can approve or reject/,
  );
  assert.match(
    p.proposalErrorText({
      status: 409,
      code: "proposal_decided",
      message: "This proposal is already approved",
    }),
    /^Already decided: This proposal is already approved/,
  );
  assert.match(
    p.proposalErrorText({
      status: 409,
      code: "membership_revision_conflict",
      message: "Head moved",
    }),
    /changed since it was proposed: Head moved\. The proposal is marked failed/,
  );
  assert.match(
    p.proposalErrorText({
      status: 502,
      code: "create_step_failed",
      message: "B2 down",
      details: { step: "b2_home", rolled_back: ["container_row"] },
    }),
    /“b2_home” step failed: B2 down\. Undone: container_row\./,
  );
  assert.equal(
    p.proposalErrorText({
      status: 404,
      code: "http_error",
      message: "Unknown proposal",
    }),
    "This proposal no longer exists.",
  );
});

test("message counts use the detector's own stat and say what they count", () => {
  assert.deepEqual(
    { ...p.messageCount({ message_count: 84 }) },
    { label: "Messages", value: 84 },
  );
  assert.deepEqual(
    { ...p.messageCount({ mapping_nodes: 12, record_index: 3 }) },
    { label: "Message nodes", value: 12 },
  );
  assert.equal(p.messageCount({ record_index: 3 }), null);
  assert.equal(p.messageCount(undefined), null);
});

test("the proposal URL round-trips, and approval results are spelled out", () => {
  assert.equal(
    p.proposalHref(created.proposal_id),
    "/proposals/prop_9ac67e6e206dad5b2c1648b80a7ccb2b",
  );
  assert.equal(
    p.proposalIdFromPath("/proposals/prop_9ac67e6e206dad5b2c1648b80a7ccb2b"),
    created.proposal_id,
  );
  assert.equal(p.proposalIdFromPath("/proposals"), "");
  assert.equal(p.proposalIdFromPath("/proposals/a/b"), "");
  assert.equal(
    p.approvalResultText({ container_id: "ctr_9", membership_revision: 1 }),
    "cell ctr_9, membership revision 1",
  );
  assert.equal(
    p.readErrorText({ status: 503, message: "documents_unavailable" }),
    "Cell Studio returned 503: documents_unavailable",
  );
});

test("routes, navigation and the Sources card reach the screen; only the decision panel writes", () => {
  const router = readFileSync(
    new URL("../src/router.tsx", import.meta.url),
    "utf8",
  );
  assert.match(router, /path:\s*"proposals",\s*component:\s*proposalsPage\b/);
  assert.match(
    router,
    /path:\s*"proposals\/\$proposalId",\s*component:\s*proposalsPage\b/,
  );
  assert.match(
    readFileSync(
      new URL("../src/surfaces/primary/navigation.ts", import.meta.url),
      "utf8",
    ),
    /href: "\/proposals"/,
  );
  // The rail moved into the one app frame (2026-11-23): its Proposals entry links to /proposals, keeping the container.
  const chrome = readFileSync(
    new URL("../src/app/unit-workspace/workspace-chrome.tsx", import.meta.url),
    "utf8",
  );
  assert.match(chrome, /if \(id === "proposals"\) return entry\(id, Inbox, "Proposals"/);
  assert.match(chrome, /if \(place === "search" \|\| place === "proposals" \|\| place === "sms"\)\s*return `\/\$\{place\}/);
  assert.match(
    readFileSync(
      new URL(
        "../src/app/unit-workspace/create-container.tsx",
        import.meta.url,
      ),
      "utf8",
    ),
    /href="\/proposals"/,
  );
  const detail = readFileSync(
    new URL("../src/app/proposals/proposal-detail.tsx", import.meta.url),
    "utf8",
  );
  assert.equal(
    (detail.match(/proposalApi\.(approve|reject)\(/g) ?? []).length,
    2,
  );
  for (const file of ["page.tsx", "proposal-parts.tsx", "proposal-blocks.tsx"]) {
    assert.doesNotMatch(
      readFileSync(
        new URL(`../src/app/proposals/${file}`, import.meta.url),
        "utf8",
      ),
      /proposalApi\.(approve|reject)/,
    );
  }
});

test("every proposal reads as blocks; a block proposal sends only the names Matt changed and what he unticked (owner 2026-11-16 C1/C4)", () => {
  const blocks = {
    ...created,
    proposal_id: "prop_f",
    kind: "blocks",
    state: "pending",
    request: { request_key: "b", blocks: [
      { block: "container", mode: "create", label: "SMS-K_KINZEL" },
      { block: "package", proposal_id: "pkg_1", proposal_revision: "f1", label: "SMS-KK-8102689630-021825" },
      { block: "package", proposal_id: "pkg_2", proposal_revision: "f2", label: "SMS-KK-0000000000-000000" },
    ] },
  };
  blocks.blocks = blocks.request.blocks;
  assert.match(p.proposalSummary(blocks), /Place 2 Packages in a new Cell “SMS-K_KINZEL”/);
  assert.equal(p.KIND_LABELS.blocks, "Cell and packages");
  assert.equal(p.approvalBody(blocks, p.NO_EDITS), undefined);
  const body = p.approvalBody(blocks, {
    container: "SMS-K_KINZEL",
    packages: { pkg_1: { label: "SMS-KK-8102689630-021826", excluded: ["m2", "m1"] }, pkg_2: { adopt: false } },
  });
  assert.deepEqual(JSON.parse(JSON.stringify(body)), { blocks: [
    { block: "package", proposal_id: "pkg_1", label: "SMS-KK-8102689630-021826", exclude_member_ids: ["m1", "m2"] },
    { block: "package", proposal_id: "pkg_2", adopt: false },
  ] });
  assert.deepEqual(JSON.parse(JSON.stringify(p.approvalBody(blocks, { container: "Typed", packages: {} }))),
    { blocks: [{ block: "container", label: "Typed" }] });
  assert.deepEqual([...p.keptPackages(p.proposalBlocks(blocks), { packages: { pkg_2: { adopt: false } } }).kept], ["pkg_1"]);
  // An older adoption keeps its package checkboxes and is read as blocks too.
  const old = { ...adopt, state: "pending" };
  assert.deepEqual([...p.proposalBlocks(old).map((b) => b.block)], ["container", "package", "package"]);
  assert.deepEqual(JSON.parse(JSON.stringify(p.approvalBody(old, { packages: { pkg_2: { adopt: false } } }))), { packages: ["pkg_1"] });
  assert.equal(p.namesEditable(old), false);
  assert.equal(p.proposalBlocks({ ...created, kind: "edit_membership", target: "ctr_2", request: {} })[0].block, "change");
  assert.equal(p.landingPath("SMS-KK-1/sms.xml", "SMS-KK-1", "Typed"), "Typed/sms.xml");
  assert.equal(p.landingPath("SMS-KK-1/sms.xml", "SMS-KK-1", undefined), "SMS-KK-1/sms.xml");
  // Name guard (task studio, Matt 2026-11-16 10:29-10:30): A-Z a-z 0-9 _ - only, at most 100 characters.
  assert.match(p.nameProblem("a/b", "package"), /^Only letters, digits/);
  assert.match(p.nameProblem("CHATGPT-MS-matt.salemnet-122025", "package"), /not '.'/);
  assert.match(p.nameProblem("B3 test", "container"), /not space/);
  assert.match(p.nameProblem("x".repeat(101), "container"), /^Up to 100 characters/);
  assert.equal(p.nameProblem("CHATGPT-M_SALEM", "container"), null);
  assert.equal(p.nameProblem("SMS-KK-8102689630-021825", "package"), null);
  assert.equal(p.nameProblem(" ", "container"), "Type a name.");
  assert.equal(p.STATE_LABELS.approving, "Being carried out");
});

test("Approve sends only the ticked packages, says how many, and nothing when all are kept (owner 2026-11-13 02:17)", () => {
  const pinned = ["pkg_a", "pkg_b", "pkg_c"];
  assert.equal(p.approveSelection(pinned, []), undefined);
  assert.deepEqual([...p.approveSelection(pinned, ["pkg_b"]).packages], ["pkg_a", "pkg_c"]);
  assert.deepEqual([...p.approveSelection(pinned, pinned).packages], []);
  assert.equal(p.approveLabel(3, 3), "Approve");
  assert.equal(p.approveLabel(1, 2), "Approve 1 of 2");
  const detail = readFileSync(new URL("../src/app/proposals/proposal-detail.tsx", import.meta.url), "utf8");
  assert.match(detail, /proposalApi\.approve\(proposal\.proposal_id, selection\)/);
});

test("Matt reshapes candidates at approval; the page refuses a split file or ripped dependent files (owner 2026-11-16 02:05)", () => {
  const file = (id, path, uri = `b2://salem-data/${path}`) => ({ member_id: id, source_path: path, source_uri: uri, container_relative_path: path, collisions: [] });
  const proposal = {
    proposal_id: "prop_g", kind: "blocks", target: "", state: "pending", proposed_by: "x", proposed_at: "", fingerprint: "",
    request: { request_key: "g", blocks: [] },
    blocks: [
      { block: "container", mode: "create", label: "SMS-K_KINZEL" },
      { block: "package", proposal_id: "pkg_sms", proposal_revision: "f", label: "SMS-KK",
        files: [file("m1", "sms/sms-1.xml"), file("m2", "sms/sms-1.attachments/a.jpg"), file("m3", "sms/notes.txt")] },
      { block: "package", proposal_id: "pkg_other", proposal_revision: "f", label: "OTHER", files: [file("m4", "other/x.pdf")] },
    ],
  };
  const groups = p.dependencyGroups(["sms/sms-1.xml", "sms/sms-1.attachments/a.jpg", "sms/notes.txt", "web/page.html", "web/page_files/s.css"]);
  assert.deepEqual(JSON.parse(JSON.stringify(groups.map((g) => [...g].sort()))).sort(),
    [["sms/sms-1.attachments/a.jpg", "sms/sms-1.xml"], ["web/page.html", "web/page_files/s.css"]]);
  assert.equal(p.boundaryProblem(proposal.blocks, p.NO_EDITS), null);
  // A split that keeps the XML with its attachments is fine; moving the XML alone is refused.
  const split = { packages: {}, composes: [{ key: "n1", label: "NOTES" }], moved: { m3: "n1" } };
  assert.equal(p.boundaryProblem(proposal.blocks, split), null);
  assert.deepEqual(JSON.parse(JSON.stringify(p.approvalBody(proposal, split))), { blocks: [{ block: "compose", label: "NOTES", member_ids: ["m3"] }] });
  assert.match(p.boundaryProblem(proposal.blocks, { packages: {}, composes: [{ key: "n1", label: "X" }], moved: { m1: "n1" } }),
    /depend on each other and must stay in one package/);
  assert.match(p.boundaryProblem(proposal.blocks, { packages: { pkg_sms: { excluded: ["m2"] } } }), /must stay in one package/);
  // Merging everything into one package (the whole export) is allowed.
  const merged = { packages: {}, composes: [{ key: "n1", label: "WHOLE" }], moved: { m1: "n1", m2: "n1", m3: "n1", m4: "n1" } };
  assert.equal(p.boundaryProblem(proposal.blocks, merged), null);
  // The same file named by two candidates may not land in two packages.
  const twice = { ...proposal, blocks: [proposal.blocks[0], proposal.blocks[1],
    { block: "package", proposal_id: "pkg_dup", proposal_revision: "f", label: "DUP", files: [file("m9", "sms/notes.txt")] }] };
  assert.match(p.boundaryProblem(twice.blocks, p.NO_EDITS), /One file would be in two packages/);
  assert.equal(p.composedPath("fb/inbox/a/m.json", ["fb/inbox/a/m.json", "fb/inbox/b/m.json"], "INBOX"), "INBOX/a/m.json");
  assert.equal(p.composedPath("sms/sms-1.xml", ["sms/sms-1.xml"], "ONE"), "ONE/sms-1.xml");
  assert.deepEqual([...p.folderChoices(["a/b/c.txt", "a/d.txt"])], ["a", "a/b"]);
});

test("the page's dependency rules match the server's narrowed ones (S5b, 2026-11-16)", () => {
  // An archive's extracted copy and a generic content folder bind nothing; a thread's media binds to its messages;
  // attachments/ binds every backup beside it. Same expectations as tests/test_detector_hard_rule.py (Container Studio).
  const groups = p.dependencyGroups([
    "mydata~1.zip", "mydata~1/json/chat_history.json",
    "Takeout/archive_browser.html", "Takeout/Photos/2020/c.jpg",
    "fb/inbox/a_1/message_1.json", "fb/inbox/a_1/photos/x.jpg",
    "sms/sms-1.xml", "sms/calls-1.xml", "sms/attachments/p.jpg"]);
  assert.deepEqual(JSON.parse(JSON.stringify(groups.map((g) => [...g].sort()))).sort(), [
    ["fb/inbox/a_1/message_1.json", "fb/inbox/a_1/photos/x.jpg"],
    ["sms/attachments/p.jpg", "sms/calls-1.xml", "sms/sms-1.xml"]]);
});

test("Resource files are never bound to the backup beside them (task studio, 2026-11-16)", () => {
  // Matt 2026-11-16 11:20: "That's a resource file / It has a different home"; 11:22: "the parse key and extract key".
  // Once processing writes attachments/ beside the XML, a viewer file may not be bound to it. The invented
  // drive-comments "own candidate" rule is gone (Claude Code · Fable 5.2 · 2026-11-19).
  const groups = p.dependencyGroups(["sms/sms-1.xml", "sms/attachments/p.jpg", "sms/sms.js", "sms/sms_bc.css",
    "sms/sms_themes.xsl", "sms/sms-1.xml.derived/m.json"]);
  assert.deepEqual(JSON.parse(JSON.stringify(groups.map((g) => [...g].sort()))),
    [["sms/attachments/p.jpg", "sms/sms-1.xml", "sms/sms-1.xml.derived/m.json"]]);
  assert.equal(p.isResource("a/sms_bubble.css"), true);
  assert.equal(p.isResource("a/sms-1.xml"), false);
  assert.equal(p.isResource("a/sms-1.xml-drive-comments.html"), false);
});

test("A rename proposal reads as rename blocks, and Approve sends only the names Matt changed (task studio)", () => {
  const rename = { proposal_id: "prop_r", kind: "rename", target: "ctr_c", state: "pending", request: {
    container_label: "CHATGPT-M_SALEM", packages: [{ package_id: "pkg_1", label: "CHATGPT-MS-matt_salemnet-122025" }] },
    blocks: [{ block: "rename", target: "container", container_id: "ctr_c", label: "CHATGPT-M_SALEM" },
      { block: "rename", target: "package", container_id: "ctr_c", proposal_id: "pkg_1", label: "CHATGPT-MS-matt_salemnet-122025" }] };
  assert.equal(p.namesEditable(rename), true);
  assert.match(p.proposalSummary(rename), /File names stay as they are/);
  assert.equal(p.approvalBody(rename, p.NO_EDITS), undefined);
  assert.deepEqual(JSON.parse(JSON.stringify(p.approvalBody(rename, { packages: { pkg_1: { label: "CHATGPT-MS-typed-122025" } } }))),
    { blocks: [{ block: "package", proposal_id: "pkg_1", label: "CHATGPT-MS-typed-122025" }] });
});

test("A container path may change only the folder, never the file's own name (Matt 2026-11-16 11:24, task studio)", () => {
  assert.equal(p.sourceFileName(null, "b2://salem-data/a/export%202025.zip"), "export 2025.zip");
  assert.equal(p.sourceFileName("OLD/x.zip", "file:///mnt/y.zip"), "x.zip");
  assert.equal(p.fileRenameProblem("CHATGPT-MS-matt_salemnet-122025/x.zip", "x.zip"), null);
  assert.match(p.fileRenameProblem("CHATGPT-MS-matt_salemnet-122025/renamed.zip", "x.zip"), /keeps its own name/);
  assert.equal(p.fileRenameProblem("", "x.zip"), null);
});

// Task searchpkg (Matt 2026-11-21 01:23): a package from his own selection, with a package type; the type on a candidate
// starts on its detector's format. Byline: Claude Code · Opus 5.5 · 2026-11-21.
test("selection blocks send their name, type and unticked files; a dependent left out is refused on the page", () => {
  const sel = { block: "selection", selection_id: "sel_1", enumeration_id: "e1", root_id: "r", folder: "phone", items: [{ root_id: "r", path: "phone/sms-1.xml" }],
    file_count: 2, files: [
      { package_id: "sel_1", member_id: "m1", source_path: "phone/sms-1.xml", source_uri: "u1", container_relative_path: "S/sms-1.xml", collisions: [] },
      { package_id: "sel_1", member_id: "m2", source_path: "phone/attachments/a.jpg", source_uri: "u2", container_relative_path: "S/attachments/a.jpg", dependent: true, collisions: [] }] };
  const cand = { block: "package", proposal_id: "pkg_1", proposal_revision: "f1", sniffed_format: "detected_x", files: [] };
  const proposal = { proposal_id: "prop_s", kind: "blocks", state: "pending", target: "", request: {}, blocks: [{ block: "container", mode: "create", label: "C" }, sel, cand] };
  assert.equal(p.approvalBody(proposal, p.NO_EDITS), undefined);
  assert.deepEqual(JSON.parse(JSON.stringify(p.approvalBody(proposal, { packages: { sel_1: { label: "S", package_format: "type_a" }, pkg_1: { package_format: "detected_x" } } }))),
    { blocks: [{ block: "selection", selection_id: "sel_1", label: "S", package_format: "type_a" }] }, "an unchanged detector format is not sent");
  assert.equal(p.boundaryProblem(proposal.blocks, p.NO_EDITS), null);
  assert.match(p.boundaryProblem(proposal.blocks, { packages: { sel_1: { excluded: ["m2"] } } }), /depend on each other/);
  assert.equal(p.blockId(sel), "sel_1");
  assert.equal(p.blockId(cand), "pkg_1");
});
