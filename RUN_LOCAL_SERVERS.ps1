param(
  [switch]$Build,
  [switch]$SkipMigrate,
  [switch]$SkipBrowser,
  [switch]$ShowLogs
)

$ErrorActionPreference = 'Stop'

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$FrontendUrl = 'http://localhost:3000'
$LoginUrl = 'http://localhost:3000/auth/login'
$PilotWalkthroughUrl = 'http://localhost:3000/dashboard/platform/pilot-walkthrough'
$BackendUrl = 'http://localhost:8000'

function Write-Step {
  param([string]$Message)
  Write-Host ""
  Write-Host "==> $Message" -ForegroundColor Cyan
}

function Write-Ok {
  param([string]$Message)
  Write-Host "OK: $Message" -ForegroundColor Green
}

function Require-Command {
  param([string]$Name)
  if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
    throw "$Name was not found. Install Docker Desktop and make sure '$Name' is available in PATH."
  }
}

function Invoke-CheckedCommand {
  param(
    [string]$Command,
    [string[]]$Arguments,
    [string]$FailureMessage
  )

  & $Command @Arguments
  if ($LASTEXITCODE -ne 0) {
    throw $FailureMessage
  }
}

function Test-DockerDaemon {
  docker info *> $null
  return $LASTEXITCODE -eq 0
}

function Get-DockerDesktopPath {
  $paths = @(
    (Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe')
  )
  if (${env:ProgramFiles(x86)}) {
    $paths += Join-Path ${env:ProgramFiles(x86)} 'Docker\Docker\Docker Desktop.exe'
  }
  return $paths | Where-Object { Test-Path $_ } | Select-Object -First 1
}

function Wait-DockerDaemon {
  param([int]$TimeoutSeconds = 150)

  $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
  while ((Get-Date) -lt $deadline) {
    if (Test-DockerDaemon) {
      Write-Host ""
      return $true
    }
    Write-Host "." -NoNewline
    Start-Sleep -Seconds 3
  }

  Write-Host ""
  return $false
}

function Show-DockerTroubleshooting {
  $service = Get-Service com.docker.service -ErrorAction SilentlyContinue
  $currentUser = whoami

  Write-Host ""
  Write-Host "Docker did not become ready." -ForegroundColor Red
  Write-Host "Current shell user: $currentUser"
  if ($service) {
    Write-Host "Docker Desktop Service: $($service.Status)"
  }
  Write-Host ""
  Write-Host "Try these fixes:" -ForegroundColor Yellow
  Write-Host "1. Open Docker Desktop from the Start Menu and wait until it says Docker is running."
  Write-Host "2. If Windows asks for permission/UAC, allow it."
  Write-Host "3. If the service is stopped, open PowerShell as Administrator and run:"
  Write-Host "   Start-Service com.docker.service"
  Write-Host "4. If you were just added to docker-users, sign out of Windows and sign back in."
  Write-Host ""
}

Set-Location $ProjectRoot

Write-Host "SaaS Website local launcher" -ForegroundColor Green
Write-Host "Project: $ProjectRoot"

Require-Command docker

Write-Step "Checking Docker Desktop"
if (-not (Test-DockerDaemon)) {
  $dockerDesktopPath = Get-DockerDesktopPath
  if ($dockerDesktopPath) {
    Write-Host "Docker is not ready. Starting Docker Desktop and waiting for the engine..."
    Start-Process -FilePath $dockerDesktopPath -WindowStyle Hidden
    if (-not (Wait-DockerDaemon -TimeoutSeconds 150)) {
      Show-DockerTroubleshooting
      throw "Docker engine is not ready."
    }
  } else {
    Show-DockerTroubleshooting
    throw "Docker Desktop executable was not found."
  }
}
Write-Ok "Docker is running"

if ($Build) {
  Write-Step "Starting database and Redis to prepare setup"
  Invoke-CheckedCommand -Command docker -Arguments @('compose', 'up', '-d', '--build', 'db', 'redis') -FailureMessage "Failed to build/start db and redis containers."

  if (-not $SkipMigrate) {
    Write-Step "Running Django migrations"
    Invoke-CheckedCommand -Command docker -Arguments @('compose', 'run', '--rm', 'api', 'python', 'manage.py', 'migrate') -FailureMessage "Django migrations failed."

    Write-Step "Seeding platform catalogs"
    Invoke-CheckedCommand -Command docker -Arguments @('compose', 'run', '--rm', 'api', 'python', 'manage.py', 'seed_platform') -FailureMessage "Platform catalog seeding failed."

    Write-Step "Seeding local acceptance test data"
    Invoke-CheckedCommand -Command docker -Arguments @('compose', 'run', '--rm', 'api', 'python', 'manage.py', 'seed_local_acceptance') -FailureMessage "Local acceptance data seeding failed."

    Write-Step "Verifying local setup"
    Invoke-CheckedCommand -Command docker -Arguments @('compose', 'run', '--rm', 'api', 'python', 'manage.py', 'verify_local_setup') -FailureMessage "Local setup verification failed."

    Write-Step "Preparing sample websites"
    Invoke-CheckedCommand -Command docker -Arguments @('compose', 'run', '--rm', 'api', 'python', 'manage.py', 'prepare_institution_type_sample_sites', '--apply') -FailureMessage "Failed to prepare sample websites."
  }

  Write-Step "Building and starting web, api, and worker services"
  Invoke-CheckedCommand -Command docker -Arguments @('compose', 'up', '-d', '--build') -FailureMessage "Failed to build and start full docker compose stack."
} else {
  Write-Step "Starting local servers"
  Invoke-CheckedCommand -Command docker -Arguments @('compose', 'up', '-d') -FailureMessage "Failed to start local servers."
}

Write-Step "Current service status"
docker compose ps

Write-Step "Useful URLs"
Write-Host "Frontend:          $FrontendUrl"
Write-Host "Login:             $LoginUrl"
Write-Host "Pilot Walkthrough: $PilotWalkthroughUrl"
Write-Host "API Swagger:       $BackendUrl"

if (-not $SkipBrowser) {
  Write-Step "Opening frontend homepage"
  Start-Process $FrontendUrl
}

Write-Ok "Local servers are running"
Write-Host ""
Write-Host "Default Local Logins:" -ForegroundColor Yellow
Write-Host "  Platform Admin: platform-admin@example.com / Demo@12345"
Write-Host "  Tenant Admin:   demo-admin@example.com / Demo@12345"
Write-Host ""
Write-Host "To stop everything later, run from this folder:" -ForegroundColor Yellow
Write-Host "  docker compose down"
Write-Host ""
Write-Host "To watch logs now, run:" -ForegroundColor Yellow
Write-Host "  docker compose logs -f api web"

if ($ShowLogs) {
  Write-Step "Watching api and web logs. Press Ctrl+C to stop."
  docker compose logs -f api web
}
