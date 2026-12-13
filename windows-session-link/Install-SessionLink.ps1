[CmdletBinding()]
param(
 [Parameter(Mandatory)][string]$BaseUrl,
 [Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{64}$')][string]$PublicKeySha256,
 [Parameter(Mandatory)][ValidatePattern('^\d{9}$')][string]$TargetAllyCode,
 [string]$HelperRoot=(Join-Path (Split-Path $PSScriptRoot -Parent) 'helper')
)
$ErrorActionPreference='Stop'
$uri=[Uri]$BaseUrl
if($uri.Scheme -ne 'https' -or $uri.UserInfo -or $uri.Query -or $uri.Fragment -or $uri.Port -ne 443 -or $uri.AbsolutePath -notmatch '^/[a-z0-9-]+/$'){throw 'One exact HTTPS companion subpath is required.'}
$resolvedHelper=(Resolve-Path -LiteralPath $HelperRoot).Path
$pythonCommand=Get-Command python -ErrorAction Stop
& $pythonCommand.Source (Join-Path $PSScriptRoot 'check-dependencies.py') --helper-root $resolvedHelper
if($LASTEXITCODE){throw 'Use the existing companion Python/runtime. No packages were installed.'}
$installRoot=Join-Path $env:LOCALAPPDATA 'SWGoHBrowserCompanion\SessionRenewal'
New-Item -ItemType Directory -Path $installRoot -Force | Out-Null
$resolvedInstall=(Resolve-Path -LiteralPath $installRoot).Path
$expectedInstall=[IO.Path]::GetFullPath($installRoot)
if($resolvedInstall -ne $expectedInstall){throw 'Unexpected launcher installation path.'}
foreach($file in @('renew.py','check-dependencies.py','Link-Account.ps1','Link-Account.cmd')){
 $target=Join-Path $resolvedInstall $file
 if([IO.Path]::GetFullPath($target).StartsWith($resolvedInstall+[IO.Path]::DirectorySeparatorChar) -ne $true){throw 'Unexpected launcher target.'}
 Copy-Item -LiteralPath (Join-Path $PSScriptRoot $file) -Destination $target -Force
}
$config=@{baseUrl=$BaseUrl;publicKeySha256=$PublicKeySha256;helperRoot=$resolvedHelper;targetAllyCode=$TargetAllyCode}
$target=Join-Path $resolvedInstall 'config.json'
$config | ConvertTo-Json | Set-Content -LiteralPath $target -Encoding UTF8
Write-Output 'Targeted launcher installed. Open the requested official game account, then run Link-Account.cmd in the installed SessionRenewal folder.'
