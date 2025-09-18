# Fix Vault PATH Issue
# This script helps find and add Vault to the system PATH

Write-Host "🔍 Vault PATH Troubleshooter" -ForegroundColor Green
Write-Host "=================================" -ForegroundColor Green

# Check if Vault is already in PATH
Write-Host "`n📋 Checking current PATH..." -ForegroundColor Yellow
try {
    $vaultVersion = vault --version 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ Vault is already accessible: $vaultVersion" -ForegroundColor Green
        exit 0
    }
} catch {
    Write-Host "❌ Vault not found in PATH" -ForegroundColor Red
}

# Search for Vault installation
Write-Host "`n🔍 Searching for Vault installation..." -ForegroundColor Yellow
$searchPaths = @(
    "C:\Program Files",
    "C:\Program Files (x86)",
    "C:\HashiCorp",
    "C:\Vault",
    "C:\Tools",
    "$env:USERPROFILE\AppData\Local",
    "$env:PROGRAMDATA"
)

$vaultPaths = @()

foreach ($searchPath in $searchPaths) {
    if (Test-Path $searchPath) {
        Write-Host "Searching in $searchPath..." -ForegroundColor Gray
        try {
            $foundVault = Get-ChildItem $searchPath -Recurse -Name "vault.exe" -ErrorAction SilentlyContinue
            foreach ($vault in $foundVault) {
                $fullPath = Join-Path $searchPath $vault
                $directory = Split-Path $fullPath -Parent
                $vaultPaths += $directory
                Write-Host "Found: $fullPath" -ForegroundColor Cyan
            }
        } catch {
            # Ignore access denied errors
        }
    }
}

if ($vaultPaths.Count -eq 0) {
    Write-Host "`n❌ Vault not found on this system" -ForegroundColor Red
    Write-Host "`n💡 To install Vault:" -ForegroundColor Yellow
    Write-Host "   1. Download from: https://www.vaultproject.io/downloads" -ForegroundColor White
    Write-Host "   2. Extract to C:\HashiCorp\Vault\" -ForegroundColor White
    Write-Host "   3. Run this script again" -ForegroundColor White
    Write-Host "`n   Or use a package manager:" -ForegroundColor Yellow
    Write-Host "   choco install vault" -ForegroundColor White
    Write-Host "   scoop install vault" -ForegroundColor White
    exit 1
}

# Remove duplicates and sort
$vaultPaths = $vaultPaths | Sort-Object | Get-Unique

Write-Host "`n✅ Found Vault installation(s):" -ForegroundColor Green
for ($i = 0; $i -lt $vaultPaths.Count; $i++) {
    Write-Host "   [$i] $($vaultPaths[$i])" -ForegroundColor White
}

# Select which installation to use
$selectedIndex = 0
if ($vaultPaths.Count -gt 1) {
    Write-Host "`n❓ Multiple installations found. Which one would you like to use?" -ForegroundColor Yellow
    do {
        $input = Read-Host "Enter number [0-$($vaultPaths.Count-1)] or press Enter for 0"
        if ([string]::IsNullOrEmpty($input)) {
            $selectedIndex = 0
            break
        }
        if ([int]::TryParse($input, [ref]$selectedIndex)) {
            if ($selectedIndex -ge 0 -and $selectedIndex -lt $vaultPaths.Count) {
                break
            }
        }
        Write-Host "Invalid selection. Please try again." -ForegroundColor Red
    } while ($true)
}

$selectedPath = $vaultPaths[$selectedIndex]
Write-Host "`n🎯 Selected: $selectedPath" -ForegroundColor Green

# Check current PATH
$currentPath = [Environment]::GetEnvironmentVariable("Path", [EnvironmentVariableTarget]::User)
if ($currentPath -like "*$selectedPath*") {
    Write-Host "`n✅ This path is already in your user PATH" -ForegroundColor Green
    Write-Host "💡 Try restarting PowerShell or your terminal" -ForegroundColor Yellow
    exit 0
}

# Add to PATH
Write-Host "`n🔧 Adding to user PATH..." -ForegroundColor Yellow
$newPath = $currentPath + ";" + $selectedPath

try {
    [Environment]::SetEnvironmentVariable("Path", $newPath, [EnvironmentVariableTarget]::User)
    Write-Host "✅ Successfully added to PATH" -ForegroundColor Green
    
    # Update current session PATH
    $env:PATH = $newPath
    
    # Test if it works now
    Write-Host "`n🧪 Testing Vault access..." -ForegroundColor Yellow
    try {
        $vaultVersion = & "$selectedPath\vault.exe" --version 2>$null
        if ($LASTEXITCODE -eq 0) {
            Write-Host "✅ Vault is now accessible: $vaultVersion" -ForegroundColor Green
            Write-Host "`n🎉 SUCCESS! Vault has been added to your PATH" -ForegroundColor Green
            Write-Host "`n📋 Next steps:" -ForegroundColor Yellow
            Write-Host "   1. Restart PowerShell/Terminal for changes to take effect globally" -ForegroundColor White
            Write-Host "   2. Test with: vault --version" -ForegroundColor White
            Write-Host "   3. Follow automation/docs/VAULT_SETUP.md for full setup" -ForegroundColor White
        } else {
            Write-Host "⚠️ Added to PATH but executable test failed" -ForegroundColor Yellow
        }
    } catch {
        Write-Host "⚠️ Added to PATH but test failed: $($_.Exception.Message)" -ForegroundColor Yellow
    }
    
} catch {
    Write-Host "❌ Failed to update PATH: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "`n💡 You can manually add to PATH:" -ForegroundColor Yellow
    Write-Host "   1. Open System Properties > Environment Variables" -ForegroundColor White
    Write-Host "   2. Edit user PATH variable" -ForegroundColor White
    Write-Host "   3. Add: $selectedPath" -ForegroundColor White
    exit 1
}

Write-Host "`n📚 For complete Vault setup guide:" -ForegroundColor Cyan
Write-Host "   automation/docs/VAULT_SETUP.md" -ForegroundColor White 