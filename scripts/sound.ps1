# Use the selected Codex runtime without altering the parent shell.
$ErrorActionPreference = 'Stop'
$action = if ($args.Count) { $args[0] } else { '--help' }
$remaining = @($args | Select-Object -Skip 1)
$entry = Join-Path $PSScriptRoot 'audio.py'
$pythonPath = $env:SHENLV_PYTHON
if ($action -eq 'separate') {
    $entry = Join-Path $PSScriptRoot 'separate.py'
    if ($env:SHENLV_SEPARATE_PYTHON) { $pythonPath = $env:SHENLV_SEPARATE_PYTHON }
} elseif ($action -eq 'resolve') {
    $entry = Join-Path $PSScriptRoot 'resolve_audio.py'
}
if (!$pythonPath -and $env:VIRTUAL_ENV) {
    $candidate = Join-Path $env:VIRTUAL_ENV 'Scripts\python.exe'
    if (Test-Path -LiteralPath $candidate -PathType Leaf) { $pythonPath = $candidate }
}
if (!$pythonPath) {
    $selector = Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\selected-framework'
    if (Test-Path -LiteralPath $selector) {
        $candidate = Join-Path (Get-Content -Raw -LiteralPath $selector).Trim() 'dependencies\python\python.exe'
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { $pythonPath = $candidate }
    }
}
if (!$pythonPath) { $pythonPath = (Get-Command python -CommandType Application).Source }
if (!(Test-Path -LiteralPath $pythonPath -PathType Leaf) -or !(Test-Path -LiteralPath $entry -PathType Leaf)) {
    throw "Missing executable or script. Check $pythonPath and $entry"
}
if ($action -eq 'separate') {
    & $pythonPath -I -B -X utf8 $entry @remaining
} elseif ($action -eq 'resolve') {
    & $pythonPath -B -s -X utf8 $entry @remaining
} else {
    & $pythonPath -B -s -X utf8 $entry @args
}
exit $LASTEXITCODE
