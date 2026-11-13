[CmdletBinding(DefaultParameterSetName = 'Submit')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Submit', Position = 0)]
    [ValidateNotNullOrEmpty()][string]$Prompt,
    [Parameter(ParameterSetName = 'Submit')]
    [ValidateSet('codex', 'opencode')][string]$Harness = 'codex',
    [Parameter(ParameterSetName = 'Submit')][string]$Workspace = '.',
    [Parameter(ParameterSetName = 'Submit')][switch]$WriteAccess,
    [Parameter(Mandatory, ParameterSetName = 'Status')]
    [Parameter(Mandatory, ParameterSetName = 'Reply')][guid]$TaskId,
    [Parameter(Mandatory, ParameterSetName = 'Reply')]
    [ValidateNotNullOrEmpty()][string]$Reply,
    [ValidateRange(0, 3600)][int]$WaitSeconds = 300
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$endpoint = 'https://mcp.mitechconsult.com/agent-workers/mcp'
if (!$env:CF_MCP_CLIENT_TOKEN) { throw 'CF_MCP_CLIENT_TOKEN is missing from this shell. Open a new shell with your workstation credential.' }
$headers = @{
    Authorization = "Bearer $env:CF_MCP_CLIENT_TOKEN"
    Accept = 'application/json, text/event-stream'
}
$requestId = 0

function Invoke-WorkerRpc([string]$Method, [hashtable]$Parameters, [switch]$Notify) {
    $packet = @{ jsonrpc = '2.0'; method = $Method; params = $Parameters }
    if (!$Notify) {
        $script:requestId++
        $packet.id = $script:requestId
    }
    $json = $packet | ConvertTo-Json -Depth 12 -Compress
    $http = Invoke-WebRequest -UseBasicParsing -Uri $endpoint -Method Post -Headers $headers -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($json)) -TimeoutSec 35 -MaximumRedirection 0
    $session = $http.Headers['Mcp-Session-Id']
    if ($session) { $headers['Mcp-Session-Id'] = [string]$session }
    if ($Notify) { return }
    $body = [string]$http.Content
    if ($http.Headers['Content-Type'] -match 'text/event-stream') {
        $events = @($body -split '\r?\n' | Where-Object { $_ -match '^data:\s*\{' } | ForEach-Object { ($_ -replace '^data:\s*', '') | ConvertFrom-Json })
        $reply = $events | Where-Object { $_.PSObject.Properties['id'] -and $_.id -eq $packet.id } | Select-Object -First 1
    } else { $reply = $body | ConvertFrom-Json }
    if (!$reply) { throw "No gateway response to $Method." }
    if ($reply.PSObject.Properties['error']) { throw $reply.error.message }
    return $reply.result
}

function Invoke-WorkerTool([string]$Name, [hashtable]$Arguments) {
    $result = Invoke-WorkerRpc 'tools/call' @{name = "propria-remote-codex-worker-$Name"; arguments = $Arguments}
    $text = (@($result.content | Where-Object type -eq 'text' | ForEach-Object { $_.text }) -join [Environment]::NewLine)
    if ($result.PSObject.Properties['isError'] -and $result.isError) { throw $text }
    return $text
}

if ($WriteAccess -and $Harness -eq 'opencode') { throw 'OpenCode analyzes supplied text. Choose Codex for workspace writes.' }
$init = Invoke-WorkerRpc 'initialize' @{protocolVersion = '2025-03-26'; capabilities = @{}; clientInfo = @{name = 'devbox-agent-powershell'; version = '1.0'}}
$headers['MCP-Protocol-Version'] = [string]$init.protocolVersion
Invoke-WorkerRpc 'notifications/initialized' @{} -Notify
switch ($PSCmdlet.ParameterSetName) {
    'Submit' {
        $receipt = Invoke-WorkerTool 'submit' @{prompt = $Prompt; harness = $Harness; workspace = $Workspace; write_access = [bool]$WriteAccess}
        if ($receipt -notmatch '(?m)^task_id:\s*["'']?([0-9a-fA-F-]{36})') { throw "No task ID in gateway receipt: $receipt" }
        $TaskId = [guid]$Matches[1]
    }
    'Reply'  { $null = Invoke-WorkerTool 'reply' @{task_id = "$TaskId"; answer = $Reply} }
    'Status' { Invoke-WorkerTool 'result' @{task_id = "$TaskId"}; return }
}
Write-Output "Task $TaskId"
$timer = [Diagnostics.Stopwatch]::StartNew()
$delay = 2
while ($true) {
    $detail = Invoke-WorkerTool 'result' @{task_id = "$TaskId"}
    if ($detail -notmatch '(?m)^status:\s*["'']?([A-Za-z_-]+)') { throw "Unrecognized state for $TaskId. Use -TaskId $TaskId to check again." }
    $state = $Matches[1]
    if ($state -notin @('queued','submitted','working','running','pending','processing')) {
        Write-Output $detail
        if ($state -in @('failed','rejected','cancelled','canceled')) { exit 1 }
        return
    }
    $remaining = $WaitSeconds - [int][Math]::Floor($timer.Elapsed.TotalSeconds)
    if ($remaining -le 0) { Write-Output "$state. Check again with -TaskId $TaskId"; return }
    Start-Sleep -Seconds ([Math]::Min($delay, $remaining))
    $delay = [Math]::Min($delay + 2, 8)
}
