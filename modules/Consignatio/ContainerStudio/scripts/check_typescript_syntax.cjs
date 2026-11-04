// Syntax-only offline check, NOT a semantic typecheck or a production build.
const fs = require('fs'), path = require('path')
const ts = require(process.env.TYPESCRIPT_MODULE || 'typescript')
const root = path.resolve(__dirname, '..', 'web')
let files = [], failures = []
function walk(dir) { for (const item of fs.readdirSync(dir, {withFileTypes:true})) {
  if (item.name === 'node_modules' || item.name === 'src-tauri' || item.name === 'dist') continue
  const p = path.join(dir,item.name)
  if (item.isDirectory()) walk(p)
  else if (/\.tsx?$/.test(item.name) && !item.name.endsWith('.d.ts')) files.push(p)
}}
walk(root)
for (const file of files) {
 const result = ts.transpileModule(fs.readFileSync(file,'utf8'), {fileName:file,reportDiagnostics:true,
   compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext,jsx:ts.JsxEmit.ReactJSX}})
 for (const d of result.diagnostics || []) if (d.category === ts.DiagnosticCategory.Error)
    failures.push({file:path.relative(root,file),message:ts.flattenDiagnosticMessageText(d.messageText,'\n')})
}
console.log(JSON.stringify({check:'typescript_syntax_only',files:files.length,failures,
  semantic_typecheck:false,production_build:false},null,2))
process.exitCode = failures.length ? 1 : 0
