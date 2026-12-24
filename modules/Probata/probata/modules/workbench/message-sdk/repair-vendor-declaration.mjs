// npm surqlize@0.1.0 ships an invalid generated type alias referencing the
// reserved TypeScript keyword infer. Repair exactly that vendor declaration;
// runtime JavaScript remains byte-for-byte npm release. Remove when fixed.
import { readFileSync, writeFileSync } from "node:fs";
const path = new URL("./node_modules/surqlize/dist/index.d.ts", import.meta.url);
const original = "type t_infer<T extends AbstractType | Workable> = infer<T>;";
const fixed = 'type t_infer<T extends AbstractType | Workable> = T extends Workable<WorkableContext, infer R> ? R["infer"] : T extends AbstractType ? T["infer"] : never;';
const contents = readFileSync(path, "utf8");
if (!contents.includes(original)) throw new Error("Unexpected Surqlize declaration; review pinned package");
writeFileSync(path, contents.replace(original, fixed));
