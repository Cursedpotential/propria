// Shared OpenAPI helpers for gen-api-schemas.mjs and check-api-schemas.mjs.
const METHODS = ["get", "post", "put", "patch", "delete"];

export function operationList(spec) {
  const ops = [];
  for (const [path, item] of Object.entries(spec.paths)) {
    for (const m of METHODS) {
      const op = item[m];
      if (!op) continue;
      ops.push({
        method: m.toUpperCase(),
        path,
        operationId: op.operationId,
        parameters: [...(item.parameters ?? []), ...(op.parameters ?? [])].map((p) => (p.$ref ? resolve(spec, p) : p)),
        responses: op.responses ?? {},
      });
    }
  }
  return ops;
}

export function resolve(spec, node) {
  let cur = node;
  while (cur && cur.$ref) {
    cur = cur.$ref
      .replace(/^#\//, "")
      .split("/")
      .reduce((acc, k) => acc?.[k.replace(/~1/g, "/").replace(/~0/g, "~")], spec);
  }
  return cur;
}

// The JSON schema of the lowest 2xx response, or undefined.
export function successSchema(spec, op) {
  const code = Object.keys(op.responses)
    .filter((c) => /^2\d\d$/.test(c))
    .sort()[0];
  if (!code) return undefined;
  const response = resolve(spec, op.responses[code]);
  return response?.content?.["application/json"]?.schema;
}

// A schema is typed when it says something about the shape beyond title/description.
export function isTyped(schema) {
  if (!schema || typeof schema !== "object") return false;
  return ["$ref", "type", "properties", "items", "anyOf", "oneOf", "allOf", "enum", "const"].some((k) => k in schema);
}
