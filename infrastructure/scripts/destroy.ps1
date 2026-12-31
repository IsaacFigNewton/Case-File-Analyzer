<#
.SYNOPSIS
    Delete the Case File Analyzer stack.

.DESCRIPTION
    1. Asks you to type the stack name, unless -Force.
    2. Empties the website bucket (CloudFormation can't delete a bucket with objects).
    3. Deletes the stack and waits: the Lambdas, API, roles, log groups, website bucket and
       vectorized table go with it.
    4. The parsed table is kept on purpose (each item cost a Bedrock call). Its name is
       printed. -DeleteParsedData deletes it too, after you type its name (or with -Force).
    5. -DeleteArtifacts empties (every object version) and deletes the artifacts bucket
       case-file-analyzer-artifacts-<account>-<region>. Other stacks of this project in
       the same account and region use it too.
    6. Removes the local frontend build (dist/), which holds this stack's config.json.

    The case-file bucket from .env is never touched: any bucket this script would empty or
    delete is checked against it first. -WhatIf shows what would happen.

.EXAMPLE
    .\destroy.ps1 -Profile irudnick -Region us-east-2

.EXAMPLE
    .\destroy.ps1 -Profile irudnick -Region us-east-2 -DeleteParsedData -DeleteArtifacts
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [Alias("Profile")][string]$AwsProfile,
    [string]$Region,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9-]{0,127}$')][string]$StackName = "case-file-analyzer",
    # Don't ask for confirmation (needed when running non-interactively).
    [switch]$Force,
    # Also delete the parsed table, which the stack keeps.
    [switch]$DeleteParsedData,
    # Also empty and delete the artifacts bucket (Lambda zips, embedding model, templates).
    [switch]$DeleteArtifacts
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version 3.0
. (Join-Path $PSScriptRoot "common.ps1")

$FrontendDist = Join-Path $script:RepoRoot "infrastructure\frontend\dist"

function Confirm-Typed([string]$Prompt, [string]$Expected) {
    if ($Force -or $WhatIfPreference) { return }
    $answer = Read-Host "$Prompt Type '$Expected' to continue"
    if ($answer -cne $Expected) { throw "Not confirmed; nothing more was changed." }
}

function Assert-NotCasefileBucket([string]$Bucket) {
    if ($script:CasefileBucketName -and $Bucket -eq $script:CasefileBucketName) {
        throw "Refusing to touch ${Bucket}: it's the case-file bucket from .env."
    }
}

function Test-Bucket([string]$Bucket) {
    $r = Invoke-Aws -Arguments @("s3api", "head-bucket", "--bucket", $Bucket) -AllowFailure
    if ($r.ExitCode -eq 0) { return $true }
    if ($r.Stderr -match "404|Not Found") { return $false }
    throw "Couldn't check bucket ${Bucket}: $($r.Stderr)"
}

<# Delete every object version and delete marker, 1000 at a time. #>
function Clear-VersionedBucket([string]$Bucket) {
    $work = New-TempFolder "cfa-empty"
    try {
        while ($true) {
            $listing = Invoke-Aws -Arguments @("s3api", "list-object-versions", "--bucket", $Bucket, "--max-items", "1000",
                "--query", "{Versions: Versions[].{Key: Key, VersionId: VersionId}, Markers: DeleteMarkers[].{Key: Key, VersionId: VersionId}}") -Json
            $objects = @()
            if ($listing.Data.Versions) { $objects += @($listing.Data.Versions) }
            if ($listing.Data.Markers) { $objects += @($listing.Data.Markers) }
            if ($objects.Count -eq 0) { break }
            $batch = Join-Path $work "delete.json"
            Write-Utf8File $batch (@{ Objects = $objects; Quiet = $true } | ConvertTo-Json -Depth 5)
            Invoke-Aws -Arguments @("s3api", "delete-objects", "--bucket", $Bucket, "--delete", "file://$batch") | Out-Null
            Write-Detail "Deleted $($objects.Count) object version(s)."
        }
    } finally {
        Remove-Item -Recurse -Force $work -ErrorAction SilentlyContinue
    }
}

$previousEncoding = [Console]::OutputEncoding
[Console]::OutputEncoding = [Text.Encoding]::UTF8
try {
    Write-Step "AWS account"
    $who = Initialize-Aws -AwsProfile $AwsProfile -Region $Region
    $Region = $who.Region
    Write-Detail "Account $($who.Account), region $Region, signed in as $($who.Arn)"
    $script:CasefileBucketName = $null
    try { $script:CasefileBucketName = (Read-CasefileBucket).Name } catch { Write-Detail "(.env has no usable CASEFILE_BUCKET; the stack's output is used for the guard instead.)" }

    $stack = Get-StackInfo $StackName
    $outputs = if ($stack) { $stack.Outputs } else { @{} }
    if ($outputs.ContainsKey("CasefileBucketName") -and -not $script:CasefileBucketName) { $script:CasefileBucketName = $outputs["CasefileBucketName"] }
    $artifacts = if ($outputs.ContainsKey("LambdaCodeBucketName")) { $outputs["LambdaCodeBucketName"] } else { Get-ArtifactsBucketName }

    # Parsed tables: the stack's output, or (stack already gone) tables CloudFormation named after it.
    $parsedTables = @()
    if ($outputs.ContainsKey("ParsedTableName")) {
        $parsedTables = @($outputs["ParsedTableName"])
    } elseif ($DeleteParsedData) {
        $tables = Invoke-Aws -Arguments @("dynamodb", "list-tables", "--query", "TableNames[?starts_with(@, '$StackName-ParsedCasefilesTable-')]") -Json
        $parsedTables = @($tables.Data | Where-Object { $_ })
    }

    Write-Step "Plan"
    if ($stack) {
        Write-Detail "Delete stack $StackName ($($stack.Status)): Lambdas, API, roles, log groups, vectorized table."
        if ($outputs.ContainsKey("WebsiteBucketName")) { Write-Detail "Empty and delete website bucket $($outputs['WebsiteBucketName'])." }
    } else {
        Write-Detail "Stack $StackName doesn't exist in $Region; nothing to delete there."
    }
    if ($DeleteParsedData) {
        if ($parsedTables.Count) { foreach ($t in $parsedTables) { Write-Detail "Delete parsed table $t (all parsed case files)." } }
        else { Write-Detail "No parsed table found to delete." }
    } elseif ($parsedTables.Count) {
        Write-Detail "Keep parsed table $($parsedTables[0]) (pass -DeleteParsedData to delete it)."
    }
    if ($DeleteArtifacts) { Write-Detail "Empty and delete artifacts bucket $artifacts (shared by this project's stacks in $Region)." }
    else { Write-Detail "Keep artifacts bucket $artifacts (pass -DeleteArtifacts to delete it)." }
    if ($script:CasefileBucketName) { Write-Detail "Never touched: case-file bucket $($script:CasefileBucketName)." }

    if (-not $stack -and -not $DeleteArtifacts -and -not ($DeleteParsedData -and $parsedTables.Count)) {
        Write-Step "Nothing to do"
        return
    }
    Confirm-Typed "This deletes the resources above." $StackName

    # 2-3 ---------------------------------------------------------- stack
    if ($stack) {
        if ($outputs.ContainsKey("WebsiteBucketName")) {
            $site = $outputs["WebsiteBucketName"]
            Assert-NotCasefileBucket $site
            if ((Test-Bucket $site) -and $PSCmdlet.ShouldProcess($site, "Delete every object")) {
                Write-Step "Emptying website bucket $site"
                Invoke-Aws -Arguments @("s3", "rm", "s3://$site", "--recursive", "--only-show-errors") -Live
            }
        }
        if ($PSCmdlet.ShouldProcess($StackName, "Delete the stack")) {
            Write-Step "Deleting stack $StackName (this takes a few minutes)"
            Invoke-Aws -Arguments @("cloudformation", "delete-stack", "--stack-name", $StackName) | Out-Null
            $wait = Invoke-Aws -Arguments @("cloudformation", "wait", "stack-delete-complete", "--stack-name", $StackName) -AllowFailure
            if ($wait.ExitCode -ne 0) {
                Show-StackFailures $StackName
                throw "The stack didn't delete cleanly: $($wait.Stderr)"
            }
            Write-Detail "Deleted."
        }
    }

    # 4 ------------------------------------------------------------ parsed table
    if ($DeleteParsedData) {
        foreach ($table in $parsedTables) {
            Confirm-Typed "Deleting $table removes every parsed case file (re-parsing costs Bedrock calls)." $table
            if ($PSCmdlet.ShouldProcess($table, "Delete the DynamoDB table")) {
                Write-Step "Deleting parsed table $table"
                Invoke-Aws -Arguments @("dynamodb", "delete-table", "--table-name", $table) | Out-Null
                Invoke-Aws -Arguments @("dynamodb", "wait", "table-not-exists", "--table-name", $table) | Out-Null
                Write-Detail "Deleted."
            }
        }
    } elseif ($parsedTables.Count) {
        Write-Step "Kept parsed table $($parsedTables[0])"
        Write-Detail "A new deploy creates a new, empty parsed table; this one stays until you delete it:"
        Write-Detail "  aws dynamodb delete-table --table-name $($parsedTables[0]) --region $Region"
    }

    # 5 ------------------------------------------------------------ artifacts
    if ($DeleteArtifacts) {
        Assert-NotCasefileBucket $artifacts
        if (-not (Test-Bucket $artifacts)) {
            Write-Step "Artifacts bucket $artifacts doesn't exist"
        } elseif ($PSCmdlet.ShouldProcess($artifacts, "Delete every object version and the bucket")) {
            Write-Step "Deleting artifacts bucket $artifacts"
            Clear-VersionedBucket $artifacts
            Invoke-Aws -Arguments @("s3api", "delete-bucket", "--bucket", $artifacts) | Out-Null
            Write-Detail "Deleted."
        }
    }

    # 6 ------------------------------------------------------------ local build
    if ((Test-Path $FrontendDist) -and $PSCmdlet.ShouldProcess($FrontendDist, "Remove the local frontend build")) {
        Remove-Item -Recurse -Force $FrontendDist
        Write-Detail "Removed $FrontendDist"
    }
    Write-Step "Done"
} finally {
    [Console]::OutputEncoding = $previousEncoding
}
