import assert from "node:assert/strict";
import { Surreal } from "surrealdb";
import { readMessages } from "./dist/index.js";
const connection = {
  url: process.env.FIXTURE_URL,
  namespace: process.env.FIXTURE_NAMESPACE,
  database: process.env.FIXTURE_DATABASE,
  authentication: {username: process.env.FIXTURE_USER, password: process.env.FIXTURE_PASSWORD},
};
assert.ok(Object.values(connection).every(Boolean));
const db = new Surreal();
await db.connect(connection.url, {authentication:connection.authentication});
try {
  await db.query("DEFINE NAMESPACE fixture; USE NS fixture; DEFINE DATABASE fixture;").collect();
  await db.use({namespace:connection.namespace,database:connection.database});
  await db.query(`
    DEFINE TABLE message SCHEMALESS;
    CREATE message:a CONTENT {date: d'2026-01-01T00:00:00Z', body:'fictional alpha'};
    CREATE message:b CONTENT {date: d'2026-01-02T00:00:00Z', body:'fictional beta'};
    CREATE message:c CONTENT {date: d'2026-01-03T00:00:00Z', body:'fictional gamma'};
    DEFINE TABLE katrina_message SCHEMALESS;
    CREATE katrina_message:a CONTENT {date: d'2026-01-01T00:00:00Z', body:'separate alpha'};
    CREATE katrina_message:b CONTENT {date: d'2026-01-02T00:00:00Z', body:'separate beta'};
    CREATE katrina_message:undated CONTENT {body:'separate screenshot'};
  `).collect();
} finally { await db.close(); }
const page = await readMessages({
  connection,
  statements: ["SELECT id,date,body FROM $sdk_window_ids ORDER BY date DESC, id DESC;", "SELECT VALUE count() FROM message GROUP ALL;"],
  window:{offset:1,limit:2,descending:true},
});
assert.deepEqual(page[0].map(r=>r.id), ["message:b","message:a"]);
assert.deepEqual(page[1],[3]);
const separate = await readMessages({
  connection,
  statements: ["SELECT id,date,body FROM $sdk_window_ids ORDER BY date DESC,id DESC;", "SELECT VALUE count() FROM katrina_message GROUP ALL;"],
  window:{table:"katrina_message",offset:0,limit:3,descending:true},
});
assert.deepEqual(separate[0].map(r=>r.id), ["katrina_message:b","katrina_message:a","katrina_message:undated"]);
assert.deepEqual(separate[1],[3]);
await assert.rejects(readMessages({connection,statements:["SELECT id FROM $sdk_window_ids;"],window:{table:"sms_raw",offset:0,limit:1,descending:false}}), /Invalid message source/);
const filtered = await readMessages({
  connection,
  statements: ["SELECT id,body FROM message WHERE body = $body;"],
  variables:{body:"fictional gamma"},
});
assert.deepEqual(filtered[0],[{id:"message:c",body:"fictional gamma"}]);
await assert.rejects(readMessages({connection,statements:["DELETE message;"]}), /Read-only/);
console.log("PASS: official SDK + Surqlize typed bounded page and SDK parameterized filter against isolated SurrealDB server");
