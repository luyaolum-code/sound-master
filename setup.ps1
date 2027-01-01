# Windows PowerShell 5.1 or PowerShell 7. Optional: ./setup.ps1 -Python C:\Python312\python.exe
param([string]$Python = $env:SHENLV_PYTHON)
$ErrorActionPreference = 'Stop'
$venv = Join-Path $PSScriptRoot '.venv'
$exe = Join-Path $venv 'Scripts\python.exe'

if (!(Test-Path -LiteralPath $venv)) {
    if (!$Python) {
        $selector = Join-Path $HOME '.cache\codex-runtimes\codex-primary-runtime\selected-framework'
        if (Test-Path -LiteralPath $selector -PathType Leaf) {
            $candidate = Join-Path (Get-Content -Raw -LiteralPath $selector).Trim() 'dependencies\python\python.exe'
            if (Test-Path -LiteralPath $candidate -PathType Leaf) { $Python = $candidate }
        }
    }
    if (!$Python) { $Python = 'python' }
    & $Python -I -X utf8 -c 'import sys, venv; sys.exit(sys.version_info < (3, 10))'
    if ($LASTEXITCODE) { throw 'Install Python 3.10+ with venv or pass ./setup.ps1 -Python <python.exe>.' }
    Write-Host "Creating $venv"
    & $Python -I -X utf8 -m venv $venv
    if ($LASTEXITCODE) { throw "Could not create $venv. Check Python and folder permissions." }
}
if (!(Test-Path -LiteralPath (Join-Path $venv 'pyvenv.cfg') -PathType Leaf) -or
    !(Test-Path -LiteralPath $exe -PathType Leaf) -or
    ((Get-Item -Force -LiteralPath $venv).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw "Expected a local Python virtual environment at $venv. Please move the existing entry aside."
}
& $exe -I -X utf8 -c 'import sys, pathlib; sys.exit(sys.prefix == sys.base_prefix or sys.version_info < (3, 10) or pathlib.Path(sys.prefix).resolve() != pathlib.Path(sys.argv[1]).resolve())' $venv
if ($LASTEXITCODE) { throw 'The existing .venv requires a working Python 3.10+. Move it aside before running setup again.' }

Write-Host 'Checking dependencies in .venv'
& $exe -I -X utf8 -m pip --isolated --disable-pip-version-check install --only-binary=:all: -r (Join-Path $PSScriptRoot 'requirements.txt')
if ($LASTEXITCODE) { throw 'Dependency installation failed. Check your PyPI connection and Python version.' }

$previous = $env:SHENLV_PYTHON
try {
    $env:SHENLV_PYTHON = $exe
    & (Join-Path $PSScriptRoot 'scripts\sound.ps1') doctor
    if ($LASTEXITCODE) { throw 'Audio check failed. Check FFmpeg and any SHENLV_FFMPEG override.' }
} finally {
    $env:SHENLV_PYTHON = $previous
}
Write-Host 'Ready. Run ./scripts/sound.ps1 demo ./sound-demo from the repository root.'
