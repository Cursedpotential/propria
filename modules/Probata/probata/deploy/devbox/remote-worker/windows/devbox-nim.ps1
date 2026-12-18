param(
    [string]$Prompt,
    [ValidateSet('ultra', 'ultra-free', 'lightning-free', 'nemotron', 'minimax')][string]$Model = 'ultra',
    [string]$WorkerHost = $env:RUNTIME_HOST,
    [string]$IdentityFile = $env:RUNTIME_HOST_KEY,
    [string]$WorkDir = '/home/kasm-user/agent-sandbox',
    [switch]$AllowShell,
    [switch]$Json,
    [switch]$Check
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (!$WorkerHost) { throw 'Set RUNTIME_HOST or pass -WorkerHost for the Linode devbox.' }
$sshArgs = @('-T', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8')
if ($IdentityFile) { $sshArgs += @('-i', $IdentityFile) }
$sshArgs += $WorkerHost
$lookup = 'sudo -n docker ps --quiet --no-trunc --filter label=com.docker.compose.project=propria-devbox --filter label=com.docker.compose.service=devbox'
$ids = @(& ssh @sshArgs $lookup)
if ($LASTEXITCODE -ne 0 -or $ids.Count -ne 1 -or $ids[0] -notmatch '^[0-9a-f]{64}$') {
    throw 'Could not resolve exactly one managed devbox.'
}
$container = $ids[0]
if ($Check) {
    & ssh @sshArgs "sudo -n docker exec --user root $container /usr/bin/test -x /root/.local/libexec/propria-worker && sudo -n docker exec --user kasm-user $container codex --version"
    exit $LASTEXITCODE
}
if ([string]::IsNullOrWhiteSpace($Prompt)) {
    throw 'Provide a prompt or use -Check.'
}
if ($WorkDir -notmatch '^/home/kasm-user/(?:[A-Za-z0-9_ .-]+/)*[A-Za-z0-9_ .-]+$' -or ($WorkDir.Split('/') -contains '..')) {
    throw 'Select a scoped workspace within /home/kasm-user.'
}
$mode = if ($AllowShell) { 'workspace-write' } else { 'read-only' }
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
