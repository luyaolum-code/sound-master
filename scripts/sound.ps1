# Run Sound Master from any working directory without activating a virtual environment.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$action = if ($args.Count) { $args[0] } else { '--help' }
$remaining = @($args | Select-Object -Skip 1)
$entry = Join-Path $PSScriptRoot 'audio.py'
$pythonPath = $env:SHENLV_PYTHON
if ($action -eq 'separate') {
    $entry = Join-Path $PSScriptRoot 'separate.py'
    if ($env:SHENLV_SEPARATE_PYTHON) { $pythonPath = $env:SHENLV_SEPARATE_PYTHON }
} elseif ($action -eq 'resolve') {
    $entry = Join-Path $PSScriptRoot 'resolve_audio.py'
} elseif ($action -eq 'compare') {
    $entry = Join-Path $PSScriptRoot 'compare.py'
} elseif ($action -eq 'demo') {
    $entry = Join-Path $root 'examples\demo.py'
}
if (!$pythonPath) {
    $candidate = Join-Path $root '.venv\Scripts\python.exe'
    if (Test-Path -LiteralPath $candidate -PathType Leaf) { $pythonPath = $candidate }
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
# Share the bundled FFmpeg with the optional, separately installed PyTorch runtime.
$previous = $env:SHENLV_FFMPEG
try {
    if (!$previous) {
        $dirs = @()
        if ($env:SHENLV_RUNTIME) { $dirs += $env:SHENLV_RUNTIME }
        $dirs += Join-Path $root '.venv\Lib\site-packages'
        foreach ($dir in $dirs) {
            $bin = Join-Path $dir 'imageio_ffmpeg\binaries'
            if (Test-Path -LiteralPath $bin -PathType Container) {
                $exe = Get-ChildItem -LiteralPath $bin -Filter 'ffmpeg*.exe' -File | Sort-Object Name | Select-Object -Last 1
                if ($exe) { $env:SHENLV_FFMPEG = $exe.FullName; break }
            }
        }
    }
    if ($action -eq 'separate') {
        & $pythonPath -I -B -X utf8 $entry @remaining
    } elseif ($action -in @('resolve', 'compare', 'demo')) {
        & $pythonPath -B -s -X utf8 $entry @remaining
    } else {
        & $pythonPath -B -s -X utf8 $entry @args
    }
    $status = $LASTEXITCODE
} finally {
    $env:SHENLV_FFMPEG = $previous
}
exit $status
