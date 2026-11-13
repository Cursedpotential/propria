param(
    [string]$Prompt,
    [ValidateSet('ultra', 'super', 'gptoss', 'nemotron', 'minimax')][string]$Model = 'ultra',
    [string]$WorkDir = '/home/kasm-user/agent-sandbox',
    [switch]$AllowShell,
    [switch]$Json,
    [switch]$Check
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$sshArgs = @('-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8', 'ovh-files-ts')
$lookup = 'sudo -n docker ps --quiet --no-trunc --filter label=com.docker.compose.project=pd3xc78ahqkfswq12bpfqgy1 --filter label=com.docker.compose.service=devbox --filter label=coolify.managed=true'
$ids = @(& ssh @sshArgs $lookup)
if ($LASTEXITCODE -ne 0 -or $ids.Count -ne 1 -or $ids[0] -notmatch '^[0-9a-f]{64}$') {
    throw 'Could not resolve exactly one managed Kasm devbox on ovh-files-ts.'
}
$container = $ids[0]
if ($Check) {
    & ssh @sshArgs "sudo -n docker exec --user root $container /usr/bin/test -x /root/.local/libexec/propria-worker && sudo -n docker exec --user kasm-user $container /usr/bin/codex --version"
    exit $LASTEXITCODE
}
if ([string]::IsNullOrWhiteSpace($Prompt)) {
    throw 'Provide a prompt or use -Check.'
}
if ($WorkDir -notmatch '^/home/kasm-user/(?:[A-Za-z0-9_ .-]+/)*[A-Za-z0-9_ .-]+$' -or ($WorkDir.Split('/') -contains '..')) {
    throw 'Select a scoped workspace within /home/kasm-user.'
}
$mode = if ($AllowShell) { 'workspace-write' } else { 'read-only' }
if ($Model -in @('gptoss', 'nemotron', 'minimax')) {
    & ssh @sshArgs "sudo -n docker exec --user kasm-user $container /home/kasm-user/.local/bin/codex-nim-background"
    if ($LASTEXITCODE -ne 0) { throw 'The existing NIM relay did not start.' }
}
$remote = "sudo -n docker exec -i --user root $container /root/.local/libexec/propria-worker $mode '$WorkDir' new $Model"
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding = $OutputEncoding
if ($Json) {
    $Prompt | & ssh @sshArgs $remote
    exit $LASTEXITCODE
}
$final = $null
$failure = $null
$Prompt | & ssh @sshArgs $remote | ForEach-Object {
    $event = ConvertFrom-Json -InputObject $_
    if ($event.type -eq 'item.completed' -and $event.item.type -eq 'agent_message') {
        $final = $event.item.text
    } elseif ($event.type -eq 'turn.failed') {
        $failure = $event.error.message
    }
}
$status = $LASTEXITCODE
if ($status -ne 0 -or $failure) {
    if ($failure) { [Console]::Error.WriteLine($failure) }
    if ($status -eq 0) { $status = 1 }
    exit $status
}
if ($null -eq $final) { throw 'Worker completed without a final response.' }
Write-Output $final
