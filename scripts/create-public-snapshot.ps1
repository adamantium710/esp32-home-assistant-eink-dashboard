param(
    [Parameter(Mandatory = $true)]
    [string] $Destination
)

$ErrorActionPreference = "Stop"
$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$destinationPath = [System.IO.Path]::GetFullPath($Destination)

if ($destinationPath.StartsWith($repositoryRoot + [System.IO.Path]::DirectorySeparatorChar)) {
    throw "Destination must be outside the source repository."
}
if (Test-Path -LiteralPath $destinationPath) {
    throw "Destination already exists: $destinationPath"
}

$publishableFiles = git -C $repositoryRoot ls-files --cached --others --exclude-standard
if ($LASTEXITCODE -ne 0) {
    throw "Could not enumerate publishable files."
}

New-Item -ItemType Directory -Path $destinationPath | Out-Null
foreach ($relativePath in $publishableFiles) {
    $sourcePath = Join-Path $repositoryRoot $relativePath
    if (-not (Test-Path -LiteralPath $sourcePath -PathType Leaf)) {
        continue
    }
    $targetPath = Join-Path $destinationPath $relativePath
    $targetDirectory = Split-Path -Parent $targetPath
    if (-not (Test-Path -LiteralPath $targetDirectory)) {
        New-Item -ItemType Directory -Path $targetDirectory -Force | Out-Null
    }
    Copy-Item -LiteralPath $sourcePath -Destination $targetPath
}

Write-Host "Public snapshot created at $destinationPath"
Write-Host "It contains no .git history and includes only files allowed by .gitignore."
