param(
    [string]$SuperUserName = "admin",
    [string]$SuperUserEmail = "admin@example.com",
    [string]$SuperUserPassword = "Admin123!",
    [switch]$InstallDeps
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

# Tolerate values pasted with literal quotes from cmd.exe.
$SuperUserName = $SuperUserName.Trim("'", '"')
$SuperUserEmail = $SuperUserEmail.Trim("'", '"')

if ($SuperUserName -notmatch '^[\w.@+-]+$') {
    throw "Invalid SuperUserName '$SuperUserName'. Use only letters, numbers, and @/./+/-/_ characters."
}

$PythonPath = Join-Path $ProjectRoot "..\venv\Scripts\python.exe"
if (!(Test-Path $PythonPath)) {
    throw "Python executable not found at $PythonPath. Create venv first."
}

if (!(Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example"
}

if ($InstallDeps) {
    & $PythonPath -m pip install -r requirements.txt
}
else {
    $MissingCoreDeps = & $PythonPath -c "import importlib.util as u; missing=[m for m in ('django','dotenv') if u.find_spec(m) is None]; print(','.join(missing))"
    if (![string]::IsNullOrWhiteSpace($MissingCoreDeps)) {
        Write-Host "Missing core dependencies in venv: $MissingCoreDeps"
        & $PythonPath -m pip install -r requirements.txt
    }
}

& $PythonPath manage.py migrate

$EscapedUser = $SuperUserName.Replace("'", "\\'")
$EscapedEmail = $SuperUserEmail.Replace("'", "\\'")
$EscapedPassword = $SuperUserPassword.Replace("'", "\\'")

$CreateSuperUserCode = @"
from django.contrib.auth import get_user_model
User = get_user_model()
username = '$EscapedUser'
email = '$EscapedEmail'
password = '$EscapedPassword'
obj, created = User.objects.get_or_create(username=username, defaults={"email": email})
obj.email = email
obj.is_active = True
obj.is_staff = True
obj.is_superuser = True
obj.set_password(password)
obj.save()
print('superuser_created' if created else 'superuser_updated')
"@

& $PythonPath manage.py shell -c $CreateSuperUserCode

$SchedulerCommand = "Set-Location '$ProjectRoot'; & '$PythonPath' manage.py run_scheduler"
$WebCommand = "Set-Location '$ProjectRoot'; & '$PythonPath' manage.py runserver 0.0.0.0:8000"

Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit", "-Command", $SchedulerCommand | Out-Null
Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit", "-Command", $WebCommand | Out-Null

Write-Host "Started scheduler and web server in separate PowerShell windows."
Write-Host "Dashboard URL: http://127.0.0.1:8000/dashboard"
Write-Host "Admin URL: http://127.0.0.1:8000/admin"
