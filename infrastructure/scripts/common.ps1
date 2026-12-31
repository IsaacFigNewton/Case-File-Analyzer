# Shared helpers for deploy.ps1 and destroy.ps1. Dot-source it; it defines functions only.
# Works in Windows PowerShell 5.1 and PowerShell 7.

$script:RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$script:ProjectTag = "case-file-analyzer"

function Write-Step([string]$Text) {
    Write-Host ""
    Write-Host "==> $Text" -ForegroundColor Cyan
}

function Write-Detail([string]$Text) {
    Write-Host "    $Text"
}

<#
Run a native command. Captured: returns {ExitCode, Stdout, Stderr} and throws on a
non-zero exit unless -AllowFailure. -Live: output goes straight to the console (for
long commands that print progress) and it throws on a non-zero exit.
Windows PowerShell turns native stderr into error records, which stop the script when
$ErrorActionPreference is Stop, so it is lowered to Continue around the call.
#>
function Invoke-Native {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [string[]]$Arguments = @(),
        [switch]$AllowFailure,
        [switch]$Live,
        [string]$Label = ""
    )
    if (-not $Label) { $Label = "$([IO.Path]::GetFileName($FilePath)) $($Arguments | Select-Object -First 2)" }
    if ($Live) {
        $previous = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            & $FilePath @Arguments
            $code = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $previous
        }
        if ($code -ne 0) { throw "$Label failed (exit code $code)." }
        return
    }

    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $lines = & $FilePath @Arguments 2>&1
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $previous
    }
    $out = New-Object System.Collections.Generic.List[string]
    $err = New-Object System.Collections.Generic.List[string]
    foreach ($line in @($lines)) {
        if ($line -is [System.Management.Automation.ErrorRecord]) {
            # Windows PowerShell wraps each stderr line; a blank line comes through as
            # the exception's type name, so take the original text when it's there.
            $text = if ($line.TargetObject -is [string]) { $line.TargetObject } else { $line.Exception.Message }
            if ($text -and $text -ne "System.Management.Automation.RemoteException") { $err.Add($text) }
        } else {
            $out.Add([string]$line)
        }
    }
    $result = [pscustomobject]@{ ExitCode = $code; Stdout = ($out -join "`n"); Stderr = ($err -join "`n").Trim() }
    if ($code -ne 0 -and -not $AllowFailure) {
        throw "$Label failed (exit code $code): $($result.Stderr)"
    }
    return $result
}

<# Find the AWS CLI, settle the region, and check the credentials work. Sets script-wide state. #>
function Initialize-Aws {
    param([string]$AwsProfile, [string]$Region)
    $cli = Get-Command aws -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $cli) { throw "The AWS CLI (aws) isn't on PATH. Install AWS CLI v2: https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html" }
    $script:AwsExe = $cli.Source
    $script:AwsProfile = $AwsProfile
    $script:AwsGlobal = @("--no-cli-pager")
    if ($AwsProfile) { $script:AwsGlobal += @("--profile", $AwsProfile) }

    if (-not $Region) { $Region = $env:AWS_REGION }
    if (-not $Region) { $Region = $env:AWS_DEFAULT_REGION }
    if (-not $Region) {
        $configured = Invoke-Native -FilePath $script:AwsExe -Arguments (@("configure", "get", "region") + $script:AwsGlobal) -AllowFailure
        $Region = $configured.Stdout.Trim()
    }
    if (-not $Region) { throw "No AWS region: pass -Region, or set one for the profile (aws configure set region us-east-2)." }
    $script:AwsRegion = $Region

    $identity = Invoke-Aws -Arguments @("sts", "get-caller-identity") -Json -AllowFailure
    if ($identity.ExitCode -ne 0) {
        $login = if ($AwsProfile) { "aws login --profile $AwsProfile" } else { "aws login" }
        throw "AWS credentials don't work: $($identity.Stderr)`nSign in with '$login' (or pass -Profile) and run this again."
    }
    $script:AwsAccount = [string]$identity.Data.Account
    return [pscustomobject]@{ Account = $script:AwsAccount; Arn = [string]$identity.Data.Arn; Region = $Region }
}

<# Run `aws <args> --region <region> [--profile p]`. -Json parses stdout into .Data. #>
function Invoke-Aws {
    param(
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [switch]$Json,
        [switch]$AllowFailure,
        [switch]$Live
    )
    $all = @($Arguments) + $script:AwsGlobal + @("--region", $script:AwsRegion)
    if ($Json) { $all += @("--output", "json") }
    $label = "aws $($Arguments[0]) $($Arguments[1])"
    if ($Live) {
        Invoke-Native -FilePath $script:AwsExe -Arguments $all -Live -Label $label
        return
    }
    $result = Invoke-Native -FilePath $script:AwsExe -Arguments $all -AllowFailure:$AllowFailure -Label $label
    $data = $null
    if ($Json -and $result.ExitCode -eq 0 -and $result.Stdout.Trim()) { $data = $result.Stdout | ConvertFrom-Json }
    $result | Add-Member -NotePropertyName Data -NotePropertyValue $data
    return $result
}

<# The artifacts bucket shared by every stack of this project in one account and region. #>
function Get-ArtifactsBucketName {
    return "$($script:ProjectTag)-artifacts-$($script:AwsAccount)-$($script:AwsRegion)"
}

<#
CASEFILE_BUCKET from the repo's .env, as {Arn, Name}. Only that key is read, and no
other value from the file is ever printed (it also holds API keys).
#>
function Read-CasefileBucket {
    $envFile = Join-Path $script:RepoRoot ".env"
    if (-not (Test-Path $envFile)) { throw "No .env at $envFile. It needs CASEFILE_BUCKET=arn:aws:s3:::<bucket>." }
    $value = $null
    foreach ($line in [IO.File]::ReadAllLines($envFile)) {
        if ($line -match '^\s*(?:export\s+)?CASEFILE_BUCKET\s*=\s*(.*?)\s*$') {
            $value = $Matches[1].Trim().Trim('"').Trim("'")
        }
    }
    if (-not $value) { throw "CASEFILE_BUCKET isn't set in .env. Add CASEFILE_BUCKET=arn:aws:s3:::<bucket>." }
    if ($value -notmatch '^arn:aws[a-zA-Z-]*:s3:::([a-z0-9][a-z0-9.-]{1,61}[a-z0-9])$') {
        throw "CASEFILE_BUCKET in .env isn't an S3 bucket ARN (expected arn:aws:s3:::<bucket>)."
    }
    return [pscustomobject]@{ Arn = $value; Name = $Matches[1] }
}

<# {Status, Outputs (hashtable)} for a stack, or $null when it doesn't exist. #>
function Get-StackInfo([string]$StackName) {
    $result = Invoke-Aws -Arguments @("cloudformation", "describe-stacks", "--stack-name", $StackName) -Json -AllowFailure
    if ($result.ExitCode -ne 0) {
        if ($result.Stderr -match "does not exist") { return $null }
        throw "aws cloudformation describe-stacks failed: $($result.Stderr)"
    }
    $stack = $result.Data.Stacks[0]
    $outputs = @{}
    if ($stack.PSObject.Properties.Name -contains "Outputs" -and $stack.Outputs) {
        foreach ($o in $stack.Outputs) { $outputs[$o.OutputKey] = $o.OutputValue }
    }
    return [pscustomobject]@{ Status = $stack.StackStatus; Outputs = $outputs }
}

<# Print the failed events of the stack's latest operation (describe-events, FailedEvents=true). #>
function Show-StackFailures([string]$StackName) {
    $query = "OperationEvents[].{Resource:LogicalResourceId,Type:ResourceType,Status:ResourceStatus,Reason:ResourceStatusReason,Validation:ValidationStatusReason}"
    $result = Invoke-Aws -Arguments @("cloudformation", "describe-events", "--stack-name", $StackName,
        "--filters", "FailedEvents=true", "--max-items", "25", "--query", $query) -Json -AllowFailure
    if ($result.ExitCode -ne 0 -or -not $result.Data) {
        Write-Warning "Couldn't read the stack's failed events: $($result.Stderr)"
        Write-Detail "See them in the CloudFormation console, or run: aws cloudformation describe-events --stack-name $StackName --filters FailedEvents=true"
        return
    }
    Write-Host ""
    Write-Host "Failed events for stack ${StackName}:" -ForegroundColor Yellow
    foreach ($e in @($result.Data)) {
        $reason = if ($e.Reason) { $e.Reason } else { $e.Validation }
        Write-Host ("  {0} ({1}) {2}: {3}" -f $e.Resource, $e.Type, $e.Status, $reason)
    }
}

<# Write text as UTF-8 without a byte-order mark (Set-Content in 5.1 adds one). #>
function Write-Utf8File([string]$Path, [string]$Text) {
    [IO.File]::WriteAllText($Path, $Text, (New-Object System.Text.UTF8Encoding($false)))
}

<# A new empty temp folder. #>
function New-TempFolder([string]$Prefix) {
    $path = Join-Path ([IO.Path]::GetTempPath()) ("$Prefix-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
    New-Item -ItemType Directory -Path $path | Out-Null
    return $path
}
