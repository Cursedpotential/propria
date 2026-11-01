/** Existing SurrealFS DAV bridge configuration. Secrets never enter storageRef. */
export function surrealfsStorageConfig(env: NodeJS.ProcessEnv = process.env): {
  baseUrl: string;
  password: string;
} | null {
  const raw = env.EVIDENCE_SURREALFS_DAV_URL?.trim();
  const password = env.EVIDENCE_SURREALFS_DAV_PASSWORD;
  if (!raw && !password) return null;
  if (!raw || !password || /[\r\n]/.test(password)) {
    throw new Error('SurrealFS requires EVIDENCE_SURREALFS_DAV_URL and EVIDENCE_SURREALFS_DAV_PASSWORD');
  }
  let url: URL;
  try { url = new URL(raw); } catch { throw new Error('Invalid SurrealFS DAV base URL'); }
  if (!['http:', 'https:'].includes(url.protocol) || url.username || url.password || url.search || url.hash || url.pathname.replace(/\/$/, '') !== '/surrealfs-dav') {
    throw new Error('SurrealFS DAV URL must be a fixed http(s) /surrealfs-dav endpoint without credentials, query or fragment');
  }
  return { baseUrl: url.href.replace(/\/$/, ''), password };
}
