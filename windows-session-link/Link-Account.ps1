param([ValidatePattern('^\d{9}$')][string]$AllyCode,[string]$Config=(Join-Path $PSScriptRoot 'config.json'))
$ErrorActionPreference='Stop'
# No credentials are command-line arguments or files. Use existing Python only.
$pythonCommand=Get-Command python -ErrorAction SilentlyContinue
if(-not $pythonCommand){throw 'Existing Python with cryptography is required; no packages were installed.'}
$linkScript=Join-Path $PSScriptRoot 'renew.py'
if($AllyCode){& $pythonCommand.Source $linkScript --config $Config --ally-code $AllyCode}
else{& $pythonCommand.Source $linkScript --config $Config}
exit $LASTEXITCODE
