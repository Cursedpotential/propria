import { randomUUID } from "node:crypto";
import { mkdir, open, readFile, rename, rm, stat } from "node:fs/promises";
import { join, resolve } from "node:path";
import { accountClient, configuredAccounts } from "./auth.js";
import { driveLiteral, metadataScore, oldestLegitimateDate, parseMediaDate, rankFiles } from "./triage-rules.js";

const folderType = "application/vnd.google-apps.folder";
const defaultQuery = "trashed = false and mimeType != " + driveLiteral(folderType);
const fileFields = "id,name,mimeType,size,version,sha256Checksum,md5Checksum,modifiedTime,createdTime,parents,webViewLink,originalFilename,imageMediaMetadata,videoMediaMetadata,description,starred,properties,appProperties,trashed,capabilities(canMoveItemWithinDrive)";
const suspects = new Set(["SUSPECT_ZERO_BYTE", "SUSPECT_ZERO_FILLED"]);
const quarantineFlags = new Set(["DUP_CANDIDATE", ...suspects]);
const queues = new Map();
const googleListOptions = {supportsAllDrives: true, includeItemsFromAllDrives: true};

function requiredPath(key) {
  const value = process.env[key];
  if (!value) throw new Error(key + " is required");
  return resolve(value);
}

function accountDirectory(account) {
  if (!configuredAccounts().includes(account)) throw new Error("Unknown Drive account alias");
  return join(requiredPath("DATA_DIR"), account);
}

function withAccountWriter(account, operation) {
  const previous = queues.get(account) || Promise.resolve();
  const next = previous.catch(() => {}).then(operation);
  queues.set(account, next);
  return next.finally(() => {
    if (queues.get(account) === next) queues.delete(account);
  });
}

async function save(path, content) {
  const temporary = path + "." + randomUUID() + ".tmp";
  try {
    const file = await open(temporary, "wx", 0o600);
    try {
      await file.writeFile(content);
      await file.sync();
    } finally {
      await file.close();
    }
    await rename(temporary, path);
  } finally {
    await rm(temporary, {force: true});
  }
}

async function loadIndex(account) {
  try {
    return JSON.parse(await readFile(join(accountDirectory(account), "index.json"), "utf8"));
  } catch (err) {
    if (err.code !== "ENOENT") throw err;
    return {query: null, page_token: null, complete: false, files: []};
  }
}

async function saveIndex(account, state) {
  const directory = accountDirectory(account);
  await mkdir(directory, {recursive: true, mode: 0o700});
  await save(join(directory, "index.json"), JSON.stringify(state));
}

function counts(state) {
  const statuses = {};
  for (const file of state.files) statuses[file.triage_status] = (statuses[file.triage_status] || 0) + 1;
  return {total: state.files.length, complete: state.complete, query: state.query, statuses};
}

async function driveActor(drive) {
  const {data} = await drive.about.get({fields: "user(permissionId)"});
  if (!data.user?.permissionId) throw new Error("Google Drive did not return an account identity");
  return data.user.permissionId;
}

export async function listAuthenticatedAccounts() {
  const result = await Promise.all(configuredAccounts().map(async account => {
    try {
      await driveActor(accountClient(account).drive);
      return {account, verified: true};
    } catch (err) {
      return {account, verified: false, status: err.response?.status || "unavailable"};
    }
  }));
  return {
    accounts: result.filter(row => row.verified).map(row => row.account),
    unavailable: result.filter(row => !row.verified).map(({account, status}) => ({account, status}))
  };
}

function folderReader(drive) {
  const details = new Map();
  const children = new Map();
  async function readFolder(id) {
    if (!details.has(id)) {
      const {data} = await drive.files.get({fileId: id, fields: "id,name,parents", supportsAllDrives: true});
      details.set(id, data);
    }
    return details.get(id);
  }

  async function readChildren(id) {
    if (!children.has(id)) {
      const found = new Map();
      let pageToken;
      do {
        const {data} = await drive.files.list({
          ...googleListOptions,
          q: driveLiteral(id) + " in parents and trashed = false and (mimeType = " +
            driveLiteral(folderType) + " or name = 'index.html' or name = '.keep')",
          pageSize: 1000,
          pageToken,
          fields: "nextPageToken,files(id,name,mimeType)"
        });
        for (const item of data.files || []) found.set(item.name.toLowerCase(), item);
        pageToken = data.nextPageToken;
      } while (pageToken);
      children.set(id, found);
    }
    return children.get(id);
  }

  return async function readPlacement(file) {
    const paths = [];
    let bundle = null;
    for (const parent of file.parents || []) {
      const chain = [];
      const seen = new Set();
      for (let current = parent; current && !seen.has(current);) {
        seen.add(current);
        const folder = await readFolder(current);
        chain.unshift(folder);
        current = folder.parents?.[0];
      }
      paths.push("/" + chain.map(folder => folder.name).join("/"));
      for (const folder of chain) {
        if (bundle) break;
        if (/_files$/i.test(folder.name)) {
          bundle = folder.id;
        } else if (folder.parents?.length) {
          const contents = await readChildren(folder.id);
          if (contents.has(".keep") || contents.has("index.html")) bundle = folder.id;
        }
      }
    }
    const parent = file.parents?.[0];
    if (!bundle && parent && (file.mimeType === "text/html" || /\.html?$/i.test(file.name))) {
      const contents = await readChildren(parent);
      const base = file.name.replace(/\.html?$/i, "").toLowerCase();
      const candidate = [base + "_files", "attachments", "assets", "media", "resources"]
        .map(name => contents.get(name))
        .find(item => item?.mimeType === folderType);
      bundle = candidate?.id || null;
    }
    return {folder_path: paths.join(" | ") || "/", bundle_id: bundle};
  };
}

function indexEntry(file, placement) {
  const exif = parseMediaDate(file.imageMediaMetadata?.time);
  return {
    file_id: file.id, filename: file.name, mime_type: file.mimeType,
    size_bytes: file.size ?? null, source_version: file.version ?? null,
    modified_time: file.modifiedTime ?? null, created_time: file.createdTime ?? null,
    original_filename: file.originalFilename ?? null, exif_media_time: exif,
    md5_checksum: file.md5Checksum ?? null, sha256_checksum: file.sha256Checksum ?? null,
    web_view_link: file.webViewLink ?? null, parent_folder_ids: file.parents || [],
    oldest_legitimate_date: oldestLegitimateDate(exif, file.createdTime, file.modifiedTime),
    metadata_score: metadataScore(file), ...placement,
    triage_status: placement.bundle_id ? "LOCKED_BUNDLE" : "PENDING"
  };
}

export function startDriveIndex({account, query, reset, pageSize, maxPages}) {
  return withAccountWriter(account, async () => {
    let state = await loadIndex(account);
    const effective = query?.trim() || state.query || defaultQuery;
    if (!reset && state.query && effective !== state.query) {
      throw new Error("The requested query differs from the saved scan. Use reset to start a different scan.");
    }
    if (reset || !state.query) state = {query: effective, page_token: null, complete: false, files: []};
    if (state.complete) return {...counts(state), pages_processed: 0};
    const {drive} = accountClient(account);
    const readPlacement = folderReader(drive);
    const files = new Map(state.files.map(file => [file.file_id, file]));
    let pages = 0;
    while (!state.complete && pages < maxPages) {
      const {data} = await drive.files.list({
        ...googleListOptions,
        q: effective, pageSize, pageToken: state.page_token || undefined,
        fields: "nextPageToken,incompleteSearch,files(" + fileFields + ")"
      });
      if (data.incompleteSearch) throw new Error("Drive reported an incomplete search. Use a narrower query.");
      for (const file of data.files || []) {
        if (file.trashed || file.mimeType === folderType) continue;
        files.set(file.id, indexEntry(file, await readPlacement(file)));
      }
      state.files = [...files.values()];
      state.page_token = data.nextPageToken || null;
      state.complete = !state.page_token;
      await saveIndex(account, state);
      pages += 1;
    }
    return {...counts(state), pages_processed: pages};
  });
}

export async function getIndexStatus(account) {
  return counts(await loadIndex(account));
}

export function rankDuplicates(account) {
  return withAccountWriter(account, async () => {
    const state = await loadIndex(account);
    const duplicate_groups = rankFiles(state.files);
    if (state.query) await saveIndex(account, state);
    return {...counts(state), duplicate_groups};
  });
}

export async function getTriageBatch({account, status, search, mimeTypeContains, limit, offset}) {
  const {files} = await loadIndex(account);
  const needle = search?.toLowerCase();
  const mime = mimeTypeContains?.toLowerCase();
  const candidates = files.filter(file =>
    (!status || file.triage_status === status) &&
    (!needle || file.filename.toLowerCase().includes(needle) || file.folder_path.toLowerCase().includes(needle)) &&
    (!mime || file.mime_type.toLowerCase().includes(mime)));
  return {total: candidates.length, offset, files: candidates.slice(offset, offset + limit)};
}

export async function inspectSuspectActivity({account, fileIds, limit}) {
  const {files} = await loadIndex(account);
  const ids = (fileIds || files.filter(file => suspects.has(file.triage_status)).map(file => file.file_id));
  const {activity} = accountClient(account);
  const entries = [];
  for (const id of [...new Set(ids)].slice(0, limit)) {
    try {
      const {data} = await activity.activity.query({requestBody: {itemName: "items/" + id, pageSize: 5}});
      entries.push({file_id: id, activities: data.activities || []});
    } catch (err) {
      entries.push({file_id: id, error: err.response?.status || "unavailable"});
    }
  }
  return {entries};
}

function identity(account, file) {
  return {
    account, file_id: file.id, filename: file.name, parents: file.parents || [],
    version: file.version ?? null, sha256: file.sha256Checksum ?? null,
    md5: file.md5Checksum ?? null, size_bytes: file.size ?? null
  };
}

async function recordMove(entry) {
  const directory = requiredPath("DRIVE_TRIAGE_LEDGER_DIR");
  const file = await open(join(directory, "drive-triage-moves.jsonl"), "a", 0o600);
  try {
    await file.writeFile(JSON.stringify({...entry, time: new Date().toISOString()}) + "\n");
    await file.sync();
  } finally {
    await file.close();
  }
}

async function getFile(drive, fileId) {
  const {data} = await drive.files.get({fileId, fields: fileFields, supportsAllDrives: true});
  return data;
}

async function destinationFolder(drive, name, parentId) {
  const parent = await getFile(drive, parentId || "root");
  if (parent.trashed || parent.mimeType !== folderType) throw new Error("The destination parent is not an active Drive folder");
  const {data} = await drive.files.list({
    ...googleListOptions,
    q: driveLiteral(parent.id) + " in parents and trashed = false and mimeType = " +
      driveLiteral(folderType) + " and name = " + driveLiteral(name),
    fields: "nextPageToken,files(id,name,webViewLink)", pageSize: 2
  });
  if (data.nextPageToken || data.files?.length > 1) throw new Error("The destination folder name is ambiguous");
  if (data.files?.length === 1) return data.files[0];
  return (await drive.files.create({
    supportsAllDrives: true,
    requestBody: {name, mimeType: folderType, parents: [parent.id]},
    fields: "id,name,webViewLink"
  })).data;
}

async function moveOne(drive, account, actor, plan, destination) {
  const file = await getFile(drive, plan.file_id);
  if (file.trashed || file.mimeType === folderType || !file.version) throw new Error("Drive did not return an active, versioned file");
  const source = identity(account, file);
  if (source.parents.length === 1 && source.parents[0] === destination.id) {
    return {file_id: file.id, disposition: "already_in_destination"};
  }
  if (plan.expected_version && plan.expected_version !== source.version) throw new Error("Drive file changed after it was reviewed");
  if (plan.expected_version && (await folderReader(drive)(file)).bundle_id) {
    throw new Error("Drive currently places this file inside a locked bundle");
  }
  if (file.capabilities?.canMoveItemWithinDrive === false) throw new Error("Drive account cannot move this file");
  const operation_id = randomUUID();
  const event = {operation_id, actor, source,
    intended_destination: {account, file_id: file.id, folder_id: destination.id, folder_name: destination.name}};
  await recordMove({...event, status: "pending"});
  let observed;
  try {
    await drive.files.update({
      fileId: file.id, supportsAllDrives: true, addParents: destination.id,
      removeParents: source.parents.filter(id => id !== destination.id).join(",") || undefined,
      requestBody: {}, fields: "id"
    }, {retry: false});
    observed = identity(account, await getFile(drive, file.id));
    if (observed.file_id !== source.file_id || observed.parents.length !== 1 ||
        observed.parents[0] !== destination.id || observed.size_bytes !== source.size_bytes ||
        observed.sha256 !== source.sha256 || observed.md5 !== source.md5) {
      throw new Error("Drive move could not be verified");
    }
  } catch (err) {
    if (!observed) {
      try { observed = identity(account, await getFile(drive, file.id)); } catch {}
    }
    await recordMove({...event, status: "failed", observed: observed || null,
      source_disposition: !observed ? "unknown" :
        (observed.parents.some(parent => source.parents.includes(parent)) ? "source_parent_present" : "source_parent_absent"),
      failure: String(err.response?.status || err.message)});
    throw err;
  }
  await recordMove({...event, status: "verified", verified_destination: observed,
    source_disposition: "original_parent_links_removed"});
  return {file_id: file.id, operation_id, disposition: "moved", parent_folder_ids: observed.parents,
    source_version: observed.version, size_bytes: observed.size_bytes};
}

async function moveFiles({account, plans, destinationName, parentFolderId, quarantine}) {
  const {drive} = accountClient(account);
  const actor = await driveActor(drive);
  const ledger = await stat(requiredPath("DRIVE_TRIAGE_LEDGER_DIR"));
  if (!ledger.isDirectory()) throw new Error("The configured Drive move ledger location is not a directory");
  const state = await loadIndex(account);
  const indexed = new Map(state.files.map(file => [file.file_id, file]));
  const destination = await destinationFolder(drive, destinationName, parentFolderId);
  const files = [];
  for (const plan of plans) {
    let receipt;
    try {
      receipt = await moveOne(drive, account, actor, plan, destination);
    } catch (err) {
      files.push({file_id: plan.file_id, disposition: "failed", error: String(err.response?.status || err.message)});
      continue;
    }
    const file = indexed.get(plan.file_id);
    if (file && receipt.disposition === "moved") {
      file.parent_folder_ids = receipt.parent_folder_ids;
      file.source_version = receipt.source_version;
      if (quarantine) file.triage_status = "QUARANTINED";
      try {
        const placement = await folderReader(drive)({
          parents: file.parent_folder_ids, name: file.filename, mimeType: file.mime_type
        });
        Object.assign(file, placement);
        await saveIndex(account, state);
      } catch (err) {
        receipt.index_update_error = String(err.response?.status || err.message);
      }
    }
    files.push(receipt);
  }
  return {destination, files};
}

export function createFolderAndMove({account, fileIds, destinationFolderName, parentFolderId}) {
  return withAccountWriter(account, async () => {
    const name = destinationFolderName.trim();
    if (!name || fileIds.some(id => !id.trim())) throw new Error("Use a destination name and explicit Drive file IDs");
    return moveFiles({
      account, plans: [...new Set(fileIds)].map(file_id => ({file_id})), destinationName: name, parentFolderId
    });
  });
}

export function quarantineFlaggedFiles({account, dryRun, maxFiles}) {
  return withAccountWriter(account, async () => {
    const state = await loadIndex(account);
    const candidates = state.files.filter(file => !file.bundle_id && quarantineFlags.has(file.triage_status)).slice(0, maxFiles);
    if (dryRun || !candidates.length) {
      return {dry_run: dryRun, candidates: candidates.map(file =>
        ({file_id: file.file_id, filename: file.filename, status: file.triage_status}))};
    }
    if (!state.complete) throw new Error("Complete the index before moving ranked candidates");
    if (candidates.some(file => !file.source_version)) throw new Error("Rescan candidates with missing Drive versions");
    return moveFiles({
      account, plans: candidates.map(file => ({file_id: file.file_id, expected_version: file.source_version})),
      destinationName: "Drive_Triage_Quarantine",
      quarantine: true
    });
  });
}

export function exportNdjson(account) {
  return withAccountWriter(account, async () => {
    const state = await loadIndex(account);
    const directory = join(accountDirectory(account), "exports", randomUUID());
    await mkdir(directory, {recursive: true, mode: 0o700});
    const bundles = new Map();
    for (const file of state.files) {
      if (!file.bundle_id) continue;
      if (!bundles.has(file.bundle_id)) bundles.set(file.bundle_id, {bundle_id: file.bundle_id, file_ids: []});
      bundles.get(file.bundle_id).file_ids.push(file.file_id);
    }
    const paths = {files: join(directory, "files.ndjson"), bundles: join(directory, "bundles.ndjson")};
    const ndjson = rows => rows.map(row => JSON.stringify(row) + "\n").join("");
    await save(paths.files, ndjson(state.files));
    await save(paths.bundles, ndjson([...bundles.values()]));
    return {paths, num_files: state.files.length, num_bundles: bundles.size};
  });
}
