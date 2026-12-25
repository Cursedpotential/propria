import { readFileSync } from "node:fs";
import { Surreal, type RecordId } from "surrealdb";
import { orm, table, t } from "surqlize";

// Canonical, bounded normalized message projection from Analysis. The parent
// API preserves all linked raw/source/attachment descriptors; this process
// does not expose a listener, credentials or SQL execution to a browser.
const message = table("message", {
  date: t.date(),
  thread: t.record("thread"),
});
const katrinaMessage = table("katrina_message", {
  date: t.option(t.date()),
  thread: t.option(t.record("katrina_thread")),
});
type Authentication = {username:string; password:string; namespace?:string; database?:string};
type Window = {offset:number; limit:number; descending:boolean; table?:"message"|"katrina_message"};
type Request = {
  connection: {url:string; namespace:string; database:string; authentication:Authentication};
  statements: string[];
  variables?: Record<string, unknown>;
  window?: Window;
};
export async function readMessages(input: Request): Promise<unknown[]> {
  const {connection,window,statements} = input;
  if (!statements.every(s => /^SELECT\b/i.test(s.trim()))) throw new Error("Read-only message projection required");
  const db = new Surreal();
  try {
    await db.connect(connection.url, {namespace:connection.namespace, database:connection.database, authentication:connection.authentication});
    const variables = {...input.variables};
    if (window) {
      const {offset,limit,descending,table:source = "message"} = window;
      if (!Number.isSafeInteger(offset) || offset < 0 || !Number.isSafeInteger(limit) || limit < 1 || limit > 401) throw new Error("Invalid window");
      if (source !== "message" && source !== "katrina_message") throw new Error("Invalid message source");
      const direction = descending ? "DESC" : "ASC";
      const rows = source === "message"
        ? await orm(db, message).select("message").orderBy("date", direction).orderBy("id", direction)
          .start(offset).limit(limit).return(m => ({id:m.id, date:m.date}))
        : await orm(db, katrinaMessage).select("katrina_message").orderBy("date", direction).orderBy("id", direction)
          .start(offset).limit(limit).return(m => ({id:m.id, date:m.date}));
      variables.sdk_window_ids = rows.map(row => row.id satisfies RecordId);
    }
    const query = statements.map(s => `RETURN encoding::json::encode((${s.trim().replace(/;$/, "")}));`).join("\n");
    const result = await db.query(query, variables).collect();
    return result.map(value => {
      if (typeof value !== "string") throw new Error("Unexpected database encoding");
      return JSON.parse(value) as unknown;
    });
  } finally {
    await db.close();
  }
}

async function main() {
  try {
    const input = JSON.parse(readFileSync(0, "utf8")) as Request;
    const result = await readMessages(input);
    process.stdout.write(JSON.stringify({result}));
  } catch {
    // No database exception text: it can contain user search values, record
    // content or connection metadata. The API reports the failed operation.
    process.stderr.write("Message SDK query failed\n");
    process.exitCode = 1;
  }
}

if (process.argv.includes("--stdio")) void main();
