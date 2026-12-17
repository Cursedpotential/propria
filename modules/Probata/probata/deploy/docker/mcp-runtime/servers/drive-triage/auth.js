import { readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { google } from "googleapis";

const clients = new Map();

function readJson(path) {
  return JSON.parse(readFileSync(path, "utf8"));
}

function accountPaths() {
  const path = process.env.DRIVE_TRIAGE_ACCOUNTS;
  if (!path) throw new Error("DRIVE_TRIAGE_ACCOUNTS is required");
  const paths = readJson(path);
  for (const [alias, credential] of Object.entries(paths)) {
    if (!/^[a-z0-9][a-z0-9_-]*$/i.test(alias) || typeof credential !== "string" || !credential) {
      throw new Error("Invalid Drive account configuration");
    }
  }
  return Object.fromEntries(Object.entries(paths).map(([alias, file]) =>
    [alias, resolve(dirname(path), file)]));
}

export function configuredAccounts() {
  return Object.keys(accountPaths()).sort();
}

export function accountClient(account) {
  const paths = accountPaths();
  if (!Object.hasOwn(paths, account)) throw new Error("Unknown Drive account alias");
  const path = paths[account];
  if (clients.has(path)) return clients.get(path);
  const document = readJson(path);
  const clientPath = document.oauth_client_file || document.client_file;
  const tokenPath = document.oauth_token_file || document.token_file;
  const clientDoc = clientPath ? readJson(resolve(dirname(path), clientPath)) : document;
  const client = clientDoc.installed || clientDoc.web || clientDoc;
  const token = tokenPath ? readJson(resolve(dirname(path), tokenPath)) : document.token || document;
  if (!client.client_id || !client.client_secret || !token.refresh_token) {
    throw new Error("The configured Google Drive grant is incomplete");
  }
  const auth = new google.auth.OAuth2(client.client_id, client.client_secret);
  const expiry = token.expiry_date ?? Date.parse(token.expiry);
  auth.setCredentials({
    refresh_token: token.refresh_token,
    ...(token.access_token && Number.isFinite(expiry) ?
      {access_token: token.access_token, expiry_date: expiry} : {}),
  });
  const result = {drive: google.drive({version: "v3", auth}), activity: google.driveactivity({version: "v2", auth})};
  clients.set(path, result);
  return result;
}
