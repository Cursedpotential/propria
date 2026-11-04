$ErrorActionPreference = 'Stop'
$audit = 'E:\AI_Workspace\Projects\Propria\docs\planning\donor-reconciliation-20261029'
$taskPrompt = Get-Content -LiteralPath (Join-Path $audit 'free-unit-workspace.prompt.txt') -Raw
& 'C:\Users\matts\.codex\devbox-nim.ps1' -Model ultra -AllowShell -Json -Prompt $taskPrompt 1> (Join-Path $audit 'free-unit-workspace-retry.events.jsonl') 2> (Join-Path $audit 'free-unit-workspace-retry.stderr.log')
$taskExit = $LASTEXITCODE
[System.IO.File]::WriteAllText((Join-Path $audit 'free-unit-workspace-retry.exit.txt'), [string]$taskExit)
exit $taskExit
