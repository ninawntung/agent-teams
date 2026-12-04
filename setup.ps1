# One-time setup for the agent teams on a new PC.
# Run by double-clicking "Setup.cmd". Safe to run again.
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
Write-Host "Setting up the agent teams in $root" -ForegroundColor Cyan

# 1. Put your Windows user name into the team files (they ship with YOUR-NAME).
$expected = Join-Path $env:USERPROFILE "Desktop\agent-teams"
if ($root -ne $expected) {
    Write-Host "Note: the teams expect to live in $expected" -ForegroundColor Yellow
    Write-Host "      They are in $root. Move the folder there for the 3D skills and Logo Tool paths to work." -ForegroundColor Yellow
}
$textExt = ".md", ".txt", ".toml", ".json", ".py", ".rb", ".cjs", ".js", ".html"
$files = Get-ChildItem $root -Recurse -File | Where-Object { $textExt -contains $_.Extension -and $_.FullName -notmatch "\\.git\\" }
$count = 0
foreach ($f in $files) {
    $text = [IO.File]::ReadAllText($f.FullName)
    if ($text.Contains("YOUR-NAME")) {
        [IO.File]::WriteAllText($f.FullName, $text.Replace("YOUR-NAME", $env:USERNAME), (New-Object Text.UTF8Encoding $false))
        $count++
    }
}
Write-Host "Updated $count files with user name '$env:USERNAME'."

# 2. Python packages for the dashboards.
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
    Write-Host "Python is not installed. Install Python 3.11 or newer from python.org (tick 'Add Python to PATH'), then run Setup again." -ForegroundColor Red
} else {
    python -m pip install --upgrade flask psutil pywin32 pillow
}

# 3. Node for the Logo Layout Tool (it expects runtime\node.exe).
$runtimeNode = Join-Path $root "Logo Agent\runtime\node.exe"
if (-not (Test-Path $runtimeNode)) {
    $node = Get-Command node -ErrorAction SilentlyContinue
    if ($node) {
        Copy-Item $node.Source $runtimeNode
        Write-Host "Copied node.exe into Logo Agent\runtime."
    } else {
        Write-Host "Node.js is not installed. Install the LTS version from nodejs.org, then run Setup again (needed only for the Logo Layout Tool)." -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "Setup finished. Open a team folder and double-click 'Open Dashboard.cmd'." -ForegroundColor Green
