import { readFile, writeFile } from "node:fs/promises";
import { build } from "esbuild";

const { outputFiles } = await build({
  entryPoints: ["picker.js"],
  bundle: true,
  minify: true,
  write: false,
  platform: "browser",
  format: "esm",
});
const template = await readFile("picker.html", "utf8");
const script = outputFiles[0].text.replace(/<\/script/gi, "<\\/script");
await writeFile("dist.html", template.replace("/* PICKER_SCRIPT */", () => script), "utf8");
