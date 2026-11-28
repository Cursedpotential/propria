import { App } from "@modelcontextprotocol/ext-apps";

const app = new App({ name: "Propria Docstore", version: "1.0.0" }, {});
const form = document.querySelector("form");
const search = form.querySelector("button");
const status = document.querySelector("#status");
const results = document.querySelector("#results");
const preview = document.querySelector(".document");
const attach = document.querySelector("#attach");
let searchVersion = 0;
let selectionVersion = 0;
let selected = null;

function payload(result) {
  if (result.isError) throw new Error(result.content?.find(item => item.type === "text")?.text);
  if (result.structuredContent) return result.structuredContent;
  return JSON.parse(result.content.find(item => item.type === "text").text);
}

const toolNames = {
  search: { gateway: "docstore-search", native: "coco_docstore_search" },
  get: { gateway: "docstore-get", native: "docstore_get" },
};

async function callDocstoreTool(operation, args) {
  const { gateway, native } = toolNames[operation];
  try {
    return payload(await app.callServerTool({ name: gateway, arguments: args }));
  } catch (error) {
    // Native development hosts expose the original names. Try them only when
    // the host explicitly reports that the public alias does not exist.
    if (error?.code !== -32001) throw error;
    return payload(await app.callServerTool({ name: native, arguments: args }));
  }
}

function options(control, values, current) {
  control.replaceChildren(...values.map(value => new Option(value, value)));
  control.value = current;
}

app.ontoolresult = (result) => {
  try {
    const config = payload(result);
    options(form.elements.domain, config.domains, config.domain);
    options(form.elements.kind, config.kinds, config.kind);
    form.elements.query.value = config.query ?? "";
    search.disabled = false;
    status.textContent = "";
  } catch {
    status.textContent = "Docstore could not open. Reopen the app to retry.";
  }
};

async function showDocument(id, button) {
  const version = ++selectionVersion;
  selected = null;
  attach.disabled = true;
  for (const row of results.querySelectorAll("button")) row.setAttribute("aria-pressed", String(row === button));
  preview.hidden = true;
  status.textContent = "Opening document…";
  try {
    const documentResult = await callDocstoreTool("get", { record_id: id });
    if (version !== selectionVersion) return;
    if (documentResult.id !== id || typeof documentResult.body !== "string") {
      throw new Error("Docstore returned a different record or no document body.");
    }
    selected = { id, title: documentResult.title || id, path: documentResult.source_path || "" };
    document.querySelector("#title").textContent = selected.title;
    document.querySelector("#source").textContent = [selected.path, id].filter(Boolean).join(" · ");
    document.querySelector("#body").textContent = documentResult.body;
    preview.hidden = false;
    attach.disabled = false;
    status.textContent = "";
  } catch (error) {
    if (version === selectionVersion) status.textContent = error.message || "Unable to open the document.";
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const args = Object.fromEntries(new FormData(form));
  args.query = args.query.trim();
  if (args.query.length < 2) {
    status.textContent = "Enter at least two characters.";
    return;
  }
  const version = ++searchVersion;
  selectionVersion += 1;
  selected = null;
  preview.hidden = true;
  results.replaceChildren();
  status.textContent = "Searching Docstore…";
  try {
    const data = await callDocstoreTool("search", { ...args, limit: 10, presentation: "compact" });
    if (version !== searchVersion) return;
    const table = (data.data ?? data).results;
    const rows = Array.isArray(table) ? table : table.rows.map(
      row => Object.fromEntries(table.columns.map((column, index) => [column, row[index]])),
    );
    for (const row of rows) {
      if (typeof row.id !== "string") continue;
      const item = document.createElement("li");
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = row.title || row.id;
      button.setAttribute("aria-pressed", "false");
      button.addEventListener("click", () => showDocument(row.id, button));
      item.append(button);
      results.append(item);
    }
    const count = results.childElementCount;
    status.textContent = count ? `${count} ${count === 1 ? "result" : "results"}` : "No matching documents.";
  } catch (error) {
    if (version === searchVersion) status.textContent = error.message || "Docstore search failed.";
  }
});

attach.addEventListener("click", async () => {
  if (!selected) return;
  const doc = selected;
  attach.disabled = true;
  try {
    const result = await app.updateModelContext({
      content: [{ type: "text", text: `Selected Propria Docstore document: ${doc.id}\nSource: ${doc.path || "use Docstore Get"}` }],
    });
    if (result?.isError) throw new Error("The host declined the reference.");
    if (selected === doc) status.textContent = "Reference added for your next message.";
  } catch {
    if (selected === doc) {
      status.textContent = `This host could not attach the reference. Copy the document ID: ${doc.id}`;
      attach.disabled = false;
    }
  }
});

try {
  await app.connect();
} catch {
  status.textContent = "Could not connect to the Docstore tools.";
}
