# AI Design Studio V1.1 - Windows PowerShell launcher.
# Run without arguments to show doctor. This does not alter PATH persistently.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not $root) { throw 'Save this script as studio.ps1 and execute it from the extracted studio.' }
function Find-StudioPython {
    param([switch]$BaseOnly)
    $candidates = @()
    if ($env:STUDIO_PYTHON) { $candidates += $env:STUDIO_PYTHON }
    if (-not $BaseOnly) { $candidates += (Join-Path $root '.venv\Scripts\python.exe') }
    if ($env:USERPROFILE) {
        $candidates += (Join-Path $env:USERPROFILE '.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe')
        $runtimeRoot = Join-Path $env:USERPROFILE '.cache\codex-runtimes'
        if (Test-Path -LiteralPath $runtimeRoot) {
            $candidates += @(Get-ChildItem -LiteralPath $runtimeRoot -Directory -ErrorAction SilentlyContinue |
                Sort-Object LastWriteTime -Descending | ForEach-Object { Join-Path $_.FullName 'dependencies\python\python.exe' })
        }
    }
    $candidates += @(Get-Command python.exe -CommandType Application -All -ErrorAction SilentlyContinue | ForEach-Object Source)
    foreach ($candidate in $candidates | Select-Object -Unique) {
        if (-not $candidate -or $candidate -match '\\WindowsApps\\' -or -not (Test-Path -LiteralPath $candidate -PathType Leaf)) { continue }
        & $candidate -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)' 2>$null
        if ($LASTEXITCODE -eq 0) { return $candidate }
    }
    throw 'No usable Python 3.10+ found. Set STUDIO_PYTHON to a verified python.exe path, or run this inside the Codex workspace.'
}
function Find-StudioCodex {
    if ($env:STUDIO_CODEX_CLI -and (Test-Path -LiteralPath $env:STUDIO_CODEX_CLI -PathType Leaf)) { return $env:STUDIO_CODEX_CLI }
    $found = Get-Command codex.exe -CommandType Application -ErrorAction SilentlyContinue
    if ($found -and (Test-Path -LiteralPath $found.Source -PathType Leaf)) { return $found.Source }
    if ($env:LOCALAPPDATA) {
        $bin = Join-Path $env:LOCALAPPDATA 'OpenAI\Codex\bin'
        if (Test-Path -LiteralPath $bin) {
            $candidate = Get-ChildItem -LiteralPath $bin -Filter 'codex.exe' -File -Recurse -ErrorAction SilentlyContinue |
              Sort-Object LastWriteTime -Descending | Select-Object -First 1
            if ($candidate) { return $candidate.FullName }
        }
    }
    $fallback = Get-Command codex -CommandType Application -ErrorAction SilentlyContinue
    if ($fallback) { return $fallback.Source }
    return $null
}
$forward = @($args)
if ($forward.Count -eq 0) { $forward = @('doctor') }
$code = 1
$oldCodex = $env:STUDIO_CODEX_CLI
try {
    Push-Location -LiteralPath $root
    $cli = Find-StudioCodex
    if ($cli) { $env:STUDIO_CODEX_CLI = $cli; Write-Host "Codex CLI: $cli" }
    else { Write-Warning 'Codex CLI was not located. Doctor and fixture generation can still run; real task execution requires CLI.' }
    if ($forward[0] -eq 'prepare') {
        # Explicit command only. Install ezdxf into the studio's private venv, not the managed Codex runtime.
        $basePython = Find-StudioPython -BaseOnly
        $venvPython = Join-Path $root '.venv\Scripts\python.exe'
        if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
            if (Test-Path -LiteralPath (Join-Path $root '.venv')) { throw 'Existing .venv is incomplete; inspect it before retrying. No existing environment will be overwritten.' }
            & $basePython -m venv --system-site-packages (Join-Path $root '.venv')
            if ($LASTEXITCODE -ne 0) { throw 'venv creation failed; inspect the embedded Python venv support and workspace permissions.' }
        }
        & $venvPython -c 'import ezdxf' 2>$null
        if ($LASTEXITCODE -ne 0) {
            & $venvPython -m pip install 'ezdxf>=1.3'
            if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed. Check network and pip availability; do not alter the managed Codex runtime.' }
        }
        Write-Host 'Project environment:'
        & $venvPython -m pip check
        if ($LASTEXITCODE -ne 0) { throw 'pip check failed; resolve dependency conflicts before real production.' }
        & $venvPython (Join-Path $root 'studio.py') doctor
        $code = $LASTEXITCODE
    } elseif ($forward[0] -eq 'fixtures') {
        $python = Find-StudioPython
        $output = if ($forward.Count -ge 2) { $forward[1] } else { 'native-test' }
        & $python (Join-Path $root 'adapters\native_fixture.py') $output
        $code = $LASTEXITCODE
    } elseif ($forward[0] -eq 'selftest') {
        $python = Find-StudioPython
        & $python -m unittest discover -s tests -v
        $code = $LASTEXITCODE
    } else {
        $python = Find-StudioPython
        Write-Host "Python: $python"
        & $python (Join-Path $root 'studio.py') @forward
        $code = $LASTEXITCODE
    }
} catch {
    Write-Error $_ -ErrorAction Continue
    $code = 1
} finally {
    Pop-Location
    if ($null -eq $oldCodex) { Remove-Item Env:STUDIO_CODEX_CLI -ErrorAction SilentlyContinue }
    else { $env:STUDIO_CODEX_CLI = $oldCodex }
}
exit $code
