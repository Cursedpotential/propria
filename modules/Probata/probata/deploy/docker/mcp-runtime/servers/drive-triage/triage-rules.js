import { createHash } from "node:crypto";

const minimumTime = Date.UTC(1990, 0, 1);
const zeroHashes = new Map();

export function driveLiteral(value) {
  return "'" + String(value).replaceAll("\\", "\\\\").replaceAll("'", "\\'") + "'";
}

export function parseMediaDate(value) {
  const match = value?.match(/^(\d{4}):(\d{2}):(\d{2})[ T](\d{2}):(\d{2}):(\d{2})$/);
  if (!match) return null;
  const [, year, month, day, hour, minute, second] = match;
  const iso = year + "-" + month + "-" + day + "T" + hour + ":" + minute + ":" + second + "Z";
  const time = Date.parse(iso);
  if (!Number.isFinite(time)) return null;
  const strict = new Date(time).toISOString();
  return strict === iso.replace("Z", ".000Z") ? strict : null;
}

export function oldestLegitimateDate(...values) {
  const max = Date.now() + 86400000;
  const dates = values.map(Date.parse).filter(time => time >= minimumTime && time <= max);
  return dates.length ? new Date(Math.min(...dates)).toISOString() : null;
}

export function metadataScore(file) {
  const photo = file.imageMediaMetadata;
  return (photo ? 2 : 0) +
    (photo && (photo.time || photo.cameraMake || photo.cameraModel || photo.location) ? 2 : 0) +
    (file.videoMediaMetadata ? 2 : 0) + (file.description?.trim() ? 2 : 0) +
    (Object.keys(file.properties || {}).length || Object.keys(file.appProperties || {}).length ? 2 : 0) +
    (file.starred ? 1 : 0) +
    (file.originalFilename && file.originalFilename === file.name ? 2 : 0) +
    (file.name && !/^(Copy of |.* \(\d+\)(\.[^.]+)?$)/i.test(file.name) ? 1 : 0);
}

function ambiguousDate(value) {
  const time = Date.parse(value);
  return Number.isFinite(time) ? time : Number.MAX_SAFE_INTEGER;
}

function isZeroFilled(file) {
  const size = Number(file.size_bytes);
  if (!file.md5_checksum || size < 512 || size > 65536 || size % 512 !== 0) return false;
  if (!zeroHashes.has(size)) zeroHashes.set(size, createHash("md5").update(Buffer.alloc(size)).digest("hex"));
  return file.md5_checksum === zeroHashes.get(size);
}

export function rankFiles(files) {
  const groups = new Map();
  for (const file of files) {
    if (file.triage_status === "QUARANTINED") continue;
    const locked = Boolean(file.bundle_id);
    file.triage_status = locked ? "LOCKED_BUNDLE" : "UNIQUE_NO_HASH";
    file.duplicate_flag = null;
    if (!locked && (file.size_bytes === "0" || file.size_bytes === 0)) {
      file.triage_status = "SUSPECT_ZERO_BYTE";
      continue;
    }
    if (!locked && isZeroFilled(file)) {
      file.triage_status = "SUSPECT_ZERO_FILLED";
      continue;
    }
    if (!file.md5_checksum || file.size_bytes == null) continue;
    const key = file.md5_checksum + ":" + file.size_bytes;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(file);
  }
  for (const group of groups.values()) {
    group.sort((a,b) => Number(Boolean(b.bundle_id)) - Number(Boolean(a.bundle_id)) ||
      ambiguousDate(a.oldest_legitimate_date) - ambiguousDate(b.oldest_legitimate_date) ||
      b.metadata_score - a.metadata_score ||
      ambiguousDate(a.created_time) - ambiguousDate(b.created_time) ||
      a.folder_path.length - b.folder_path.length ||
      a.file_id.localeCompare(b.file_id));
    const [winner,...copies] = group;
    winner.duplicate_flag = copies.length ? "ORIGINAL_MASTER" : "UNIQUE";
    if (!winner.bundle_id) winner.triage_status = copies.length ? "KEEP_ORIGINAL" : "UNIQUE_KEEP";
    for (const copy of copies) {
      copy.duplicate_flag = "DUP_OF:" + winner.file_id;
      if (!copy.bundle_id) copy.triage_status = "DUP_CANDIDATE";
    }
  }
  return [...groups.values()].filter(group => group.length > 1).length;
}
