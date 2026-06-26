param(
    [string]$SourceRoot = "",
    [string]$OutputDir = "",
    [string]$ZipName = ""
)

$ErrorActionPreference = "Stop"
$canCreateArchive = $true

if ([string]::IsNullOrWhiteSpace($SourceRoot)) {
    if (-not [string]::IsNullOrWhiteSpace($PSScriptRoot)) {
        $SourceRoot = $PSScriptRoot
    }
    else {
        $currentPath = (Get-Location).ProviderPath
        if ($currentPath -like "$env:WINDIR*") {
            $message = @"
This script was pasted or run interactively from:
  $currentPath

PowerShell only sets `$PSScriptRoot when a .ps1 file is run as a file.
Run the saved script from the project folder instead:
  cd D:\SaaS_Website
  powershell -ExecutionPolicy Bypass -File .\create_source_zip.ps1
"@
            Write-Host $message -ForegroundColor Red
            $canCreateArchive = $false
        }
        else {
            Write-Warning "PSScriptRoot is empty; using the current directory as SourceRoot: $currentPath"
            $SourceRoot = $currentPath
        }
    }
}

if ($canCreateArchive -and [string]::IsNullOrWhiteSpace($OutputDir)) {
    $OutputDir = Join-Path $SourceRoot "_exports"
}

function Test-IsExcludedPath {
    param(
        [string]$RelativePath,
        [bool]$IsDirectory
    )

    $path = $RelativePath -replace "\\", "/"
    $name = [System.IO.Path]::GetFileName($path)

    $excludedDirs = @(
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "env",
        "node_modules",
        ".next",
        "media",
        "docs",
        "_exports",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".turbo",
        "coverage",
        "htmlcov",
        "dist",
        "build"
    )

    foreach ($dir in $excludedDirs) {
        if (
            $path -eq $dir -or
            $path -like "$dir/*" -or
            $path -like "*/$dir" -or
            $path -like "*/$dir/*"
        ) {
            return $true
        }
    }

    if ($IsDirectory) {
        return $false
    }

    $excludedFileNames = @(
        ".env",
        ".env.local",
        "db.sqlite3",
        "tsconfig.tsbuildinfo",
        ".DS_Store",
        "Thumbs.db"
    )

    if ($excludedFileNames -contains $name) {
        return $true
    }

    $excludedExtensions = @(
        ".zip",
        ".7z",
        ".rar",
        ".tar",
        ".gz",
        ".pyc",
        ".pyo",
        ".log",
        ".sqlite",
        ".sqlite3",
        ".db"
    )

    if ($excludedExtensions -contains ([System.IO.Path]::GetExtension($name))) {
        return $true
    }

    return $false
}

function Get-RelativeArchivePath {
    param(
        [string]$RootPath,
        [string]$FullPath
    )

    $rootFull = [System.IO.Path]::GetFullPath($RootPath)
    if (-not $rootFull.EndsWith([System.IO.Path]::DirectorySeparatorChar)) {
        $rootFull = $rootFull + [System.IO.Path]::DirectorySeparatorChar
    }

    $fileFull = [System.IO.Path]::GetFullPath($FullPath)
    if ($fileFull.StartsWith($rootFull, [System.StringComparison]::OrdinalIgnoreCase)) {
        return $fileFull.Substring($rootFull.Length)
    }

    return Split-Path -Leaf $fileFull
}

function Get-IncludedSourceFiles {
    param(
        [string]$RootPath
    )

    $pendingDirs = New-Object 'System.Collections.Generic.Stack[string]'
    $pendingDirs.Push($RootPath)

    while ($pendingDirs.Count -gt 0) {
        $currentDir = $pendingDirs.Pop()

        try {
            $children = Get-ChildItem -LiteralPath $currentDir -Force -ErrorAction Stop | Sort-Object FullName
        }
        catch {
            Write-Warning "Skipping unreadable path: $currentDir ($($_.Exception.Message))"
            continue
        }

        foreach ($child in $children) {
            $relative = Get-RelativeArchivePath -RootPath $RootPath -FullPath $child.FullName

            if (Test-IsExcludedPath -RelativePath $relative -IsDirectory:$child.PSIsContainer) {
                continue
            }

            if ($child.PSIsContainer) {
                $pendingDirs.Push($child.FullName)
                continue
            }

            $child
        }
    }
}

if ($canCreateArchive) {
    $root = (Resolve-Path -LiteralPath $SourceRoot).Path
    if (-not (Test-Path -LiteralPath $OutputDir)) {
        New-Item -ItemType Directory -Path $OutputDir | Out-Null
    }
    $outputRoot = (Resolve-Path -LiteralPath $OutputDir).Path

    if ([string]::IsNullOrWhiteSpace($ZipName)) {
        $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
        $ZipName = "saas_website_source_$timestamp.zip"
    }

    $zipPath = Join-Path $outputRoot $ZipName
    if (Test-Path -LiteralPath $zipPath) {
        Remove-Item -LiteralPath $zipPath -Force
    }
    $zipFullPath = [System.IO.Path]::GetFullPath($zipPath)

    Add-Type -AssemblyName System.IO.Compression
    Add-Type -AssemblyName System.IO.Compression.FileSystem

    $zip = [System.IO.Compression.ZipFile]::Open($zipPath, [System.IO.Compression.ZipArchiveMode]::Create)
    try {
        $files = Get-IncludedSourceFiles -RootPath $root | Where-Object {
            [System.IO.Path]::GetFullPath($_.FullName) -ne $zipFullPath
        }

        $count = 0
        foreach ($file in $files) {
            $relative = (Get-RelativeArchivePath -RootPath $root -FullPath $file.FullName) -replace "\\", "/"
            $entry = $zip.CreateEntry($relative, [System.IO.Compression.CompressionLevel]::Optimal)
            $entry.LastWriteTime = $file.LastWriteTime

            $entryStream = $entry.Open()
            $fileStream = [System.IO.File]::OpenRead($file.FullName)
            try {
                $fileStream.CopyTo($entryStream)
            }
            finally {
                $fileStream.Dispose()
                $entryStream.Dispose()
            }

            $count++
        }
    }
    finally {
        $zip.Dispose()
    }

    $item = Get-Item -LiteralPath $zipPath
    Write-Host "Created source archive:"
    Write-Host "  $($item.FullName)"
    Write-Host "Files included: $count"
    Write-Host ("Size: {0:N2} MB" -f ($item.Length / 1MB))
}
