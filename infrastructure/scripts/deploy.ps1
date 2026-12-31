<#
.SYNOPSIS
    Deploy the Case File Analyzer stack: Lambdas, DynamoDB tables, HTTP API and website.

.DESCRIPTION
    1. Reads CASEFILE_BUCKET (an S3 bucket ARN) from the repo's .env and checks the bucket
       is reachable and in -Region. No other .env value is read or printed.
    2. Checks the account's S3 Block Public Access settings allow the public website bucket.
    3. Creates or updates the artifacts bucket case-file-analyzer-artifacts-<account>-<region>
       (versioned, private, encrypted, HTTPS only, old versions expire after 30 days).
    4. Uploads the embedding model to it, unless it's already there or -SkipModelUpload.
    5. Builds the three Lambda zips (package_lambdas.py) and uploads any that are new.
       Zips are named by content hash, so CloudFormation updates exactly the changed ones.
    6. Creates or updates the CloudFormation stack (cloudformation/complete-stack.yaml).
    7. Builds the frontend (npm ci, npm run build), writes config.json, and uploads it to
       the website bucket, unless -SkipFrontend.
    8. Prints the website URL, API endpoint and table names.

    The case-file bucket is only read, never changed. Run it again at any time: unchanged
    parts are skipped. -WhatIf shows the changes without making them (checks still run).

    Needs: AWS CLI v2, Python 3 with this repo's dependencies (pip, fastembed), and for
    the frontend Node 22.22.2+ or 24.15+ (or fnm with Node 24 installed).

.EXAMPLE
    .\deploy.ps1 -Profile irudnick -Region us-east-2

.EXAMPLE
    .\deploy.ps1 -Profile irudnick -Region us-east-2 -SkipFrontend -WhatIf
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    # AWS CLI profile. Defaults to the CLI's own default credentials.
    [Alias("Profile")][string]$AwsProfile,
    # AWS region. Defaults to AWS_REGION, AWS_DEFAULT_REGION, then the profile's region.
    [string]$Region,
    [ValidatePattern('^[A-Za-z][A-Za-z0-9-]{0,127}$')][string]$StackName = "case-file-analyzer",
    [ValidateSet("dev", "staging", "prod")][string]$Environment = "dev",
    [switch]$SkipFrontend,
    [switch]$SkipModelUpload,
    # Extra CORS origin for the API (e.g. http://localhost:5173). Not needed for
    # `npm run dev` with API_PROXY_TARGET, which proxies same-origin.
    [ValidatePattern('^$|^https?://[A-Za-z0-9.-]+(:[0-9]+)?$')][string]$ExtraAllowedOrigin = "",
    # Override the template's Bedrock inference profile.
    [ValidatePattern('^$|^[A-Za-z0-9.:-]+$')][string]$BedrockModelId = "",
    # Override how many case files one parse run handles (1-100).
    [ValidateRange(0, 100)][int]$ParseBatchSize = 0
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version 3.0
. (Join-Path $PSScriptRoot "common.ps1")

$Template = Join-Path $script:RepoRoot "infrastructure\cloudformation\complete-stack.yaml"
$FrontendDir = Join-Path $script:RepoRoot "infrastructure\frontend"
$ModelName = "sentence-transformers/all-MiniLM-L6-v2"
$ModelPrefix = "models/all-MiniLM-L6-v2/"  # matches the template's EmbeddingModelPrefix default
$ModelRequired = @("model.onnx", "tokenizer.json", "config.json")
$Functions = @("parse", "vectorize", "visualize")

# ------------------------------------------------------------------ helpers

function Test-S3Object([string]$Bucket, [string]$Key) {
    $r = Invoke-Aws -Arguments @("s3api", "head-object", "--bucket", $Bucket, "--key", $Key) -AllowFailure
    if ($r.ExitCode -eq 0) { return $true }
    if ($r.Stderr -match "404|Not Found|NoSuchKey") { return $false }
    throw "Couldn't check s3://$Bucket/${Key}: $($r.Stderr)"
}

function Get-Python {
    foreach ($name in @("python", "python3")) {
        $cmd = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cmd -and $cmd.Source -notmatch "WindowsApps") { return $cmd.Source }
    }
    throw "Python 3 isn't on PATH (the Microsoft Store alias doesn't count). Install Python 3.12 and this repo's dependencies."
}

<# True if version $Version satisfies an npm range made of '^x.y.z' / '>=x.y.z' parts joined by '||'. #>
function Test-NodeVersion([string]$Version, [string]$Range) {
    $v = [version]($Version.TrimStart("v"))
    foreach ($part in ($Range -split '\|\|')) {
        $p = $part.Trim()
        if ($p -match '^\^(\d+)\.(\d+)\.(\d+)$') {
            if ($v -ge [version]"$($Matches[1]).$($Matches[2]).$($Matches[3])" -and $v.Major -eq [int]$Matches[1]) { return $true }
        } elseif ($p -match '^>=\s*(\d+)\.(\d+)\.(\d+)$') {
            if ($v -ge [version]"$($Matches[1]).$($Matches[2]).$($Matches[3])") { return $true }
        } else {
            throw "Can't read the Node version range '$p' in package.json engines."
        }
    }
    return $false
}

<# How to run npm with a Node that meets package.json's engines: {FilePath, Prefix, Version}. #>
function Get-NpmRunner {
    $package = Get-Content (Join-Path $FrontendDir "package.json") -Raw | ConvertFrom-Json
    $range = $package.engines.node
    $npm = if ($env:OS -eq "Windows_NT") { "npm.cmd" } else { "npm" }
    $found = @()

    $node = Get-Command node -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($node) {
        $version = (Invoke-Native -FilePath $node.Source -Arguments @("--version")).Stdout.Trim()
        $found += "node $version on PATH"
        if (Test-NodeVersion $version $range) {
            $npmCmd = (Get-Command $npm -ErrorAction Stop | Select-Object -First 1).Source
            return [pscustomobject]@{ FilePath = $npmCmd; Prefix = @(); Version = $version }
        }
    }
    $fnm = Get-Command fnm -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($fnm) {
        $want = (Get-Content (Join-Path $FrontendDir ".node-version") -Raw).Trim()
        $probe = Invoke-Native -FilePath $fnm.Source -Arguments @("exec", "--using=$want", "--", "node", "--version") -AllowFailure
        if ($probe.ExitCode -eq 0) {
            $version = $probe.Stdout.Trim()
            $found += "node $version via fnm"
            if (Test-NodeVersion $version $range) {
                return [pscustomobject]@{ FilePath = $fnm.Source; Prefix = @("exec", "--using=$want", "--", $npm); Version = $version }
            }
        } else {
            $found += "fnm without Node $want (run: fnm install $want)"
        }
    }
    $seen = if ($found) { $found -join "; " } else { "no Node found" }
    throw "Building the frontend needs Node $range ($seen). Install it (e.g. fnm install 24) or pass -SkipFrontend."
}

function Invoke-Npm($Runner, [string[]]$Arguments) {
    Push-Location $FrontendDir
    try {
        Invoke-Native -FilePath $Runner.FilePath -Arguments (@($Runner.Prefix) + $Arguments) -Live -Label "npm $($Arguments -join ' ')"
    } finally {
        Pop-Location
    }
}

# ------------------------------------------------------------------ main

$previousEncoding = [Console]::OutputEncoding
[Console]::OutputEncoding = [Text.Encoding]::UTF8  # aws and python print UTF-8
$tempFolders = New-Object System.Collections.Generic.List[string]
try {
    if (-not (Test-Path $Template)) { throw "Template not found: $Template" }

    Write-Step "AWS account"
    $who = Initialize-Aws -AwsProfile $AwsProfile -Region $Region
    $Region = $who.Region
    $ArtifactsBucket = Get-ArtifactsBucketName
    Write-Detail "Account $($who.Account), region $Region, signed in as $($who.Arn)"
    Write-Detail "Stack $StackName ($Environment)"

    # 1 ------------------------------------------------------------ case-file bucket
    Write-Step "Case-file bucket (from .env CASEFILE_BUCKET)"
    $casefile = Read-CasefileBucket
    $head = Invoke-Aws -Arguments @("s3api", "head-bucket", "--bucket", $casefile.Name) -AllowFailure
    if ($head.ExitCode -ne 0) {
        throw "Can't reach the case-file bucket $($casefile.Name): $($head.Stderr). It must exist in this account and be readable."
    }
    $location = (Invoke-Aws -Arguments @("s3api", "get-bucket-location", "--bucket", $casefile.Name) -Json).Data.LocationConstraint
    $bucketRegion = if (-not $location) { "us-east-1" } elseif ($location -eq "EU") { "eu-west-1" } else { $location }
    if ($bucketRegion -ne $Region) {
        throw "The case-file bucket $($casefile.Name) is in $bucketRegion, but the stack is going to $Region. Deploy with -Region $bucketRegion."
    }
    $listed = Invoke-Aws -Arguments @("s3api", "list-objects-v2", "--bucket", $casefile.Name, "--prefix", "unparsed/",
        "--max-items", "1000", "--query", "Contents[?ends_with(Key, '.txt')].Key") -Json
    $rawCount = @($listed.Data | Where-Object { $_ }).Count
    Write-Detail "$($casefile.Name) in $bucketRegion; $rawCount .txt file(s) under unparsed/ (first 1000 checked)"
    if ($rawCount -eq 0) { Write-Warning "No .txt files under s3://$($casefile.Name)/unparsed/ yet: Parse will have nothing to do." }

    # 2 ------------------------------------------------------------ account settings
    Write-Step "Account-level S3 Block Public Access"
    $pab = Invoke-Aws -Arguments @("s3control", "get-public-access-block", "--account-id", $who.Account) -Json -AllowFailure
    if ($pab.ExitCode -eq 0) {
        $cfg = $pab.Data.PublicAccessBlockConfiguration
        if ($cfg.BlockPublicPolicy -or $cfg.RestrictPublicBuckets) {
            throw ("The account's S3 Block Public Access settings (BlockPublicPolicy=$($cfg.BlockPublicPolicy), " +
                "RestrictPublicBuckets=$($cfg.RestrictPublicBuckets)) would block the public website bucket, so the stack " +
                "would fail or the site would return 403. Turn those two off for the account, or host the site differently.")
        }
        Write-Detail "Public bucket policies are allowed."
    } elseif ($pab.Stderr -match "NoSuchPublicAccessBlockConfiguration") {
        Write-Detail "No account-level block configured."
    } else {
        Write-Warning "Couldn't read the account's Block Public Access settings ($($pab.Stderr)). If the stack fails on WebsiteBucketPolicy, check them."
    }

    # 3 ------------------------------------------------------------ artifacts bucket
    Write-Step "Artifacts bucket $ArtifactsBucket"
    $exists = Invoke-Aws -Arguments @("s3api", "head-bucket", "--bucket", $ArtifactsBucket) -AllowFailure
    if ($exists.ExitCode -ne 0 -and $exists.Stderr -notmatch "404|Not Found") {
        throw "The bucket name $ArtifactsBucket is taken by another account, or not accessible: $($exists.Stderr)"
    }
    if ($PSCmdlet.ShouldProcess($ArtifactsBucket, $(if ($exists.ExitCode -eq 0) { "Apply bucket settings" } else { "Create bucket" }))) {
        if ($exists.ExitCode -ne 0) {
            $create = @("s3api", "create-bucket", "--bucket", $ArtifactsBucket)
            if ($Region -ne "us-east-1") { $create += @("--create-bucket-configuration", "LocationConstraint=$Region") }
            Invoke-Aws -Arguments $create | Out-Null
            Invoke-Aws -Arguments @("s3api", "wait", "bucket-exists", "--bucket", $ArtifactsBucket) | Out-Null
            Write-Detail "Created."
        }
        $settings = New-TempFolder "cfa-bucket"
        $tempFolders.Add($settings)
        $policy = @{
            Version   = "2012-10-17"
            Statement = @(@{
                Sid = "DenyInsecureTransport"; Effect = "Deny"; Principal = "*"; Action = "s3:*"
                Resource = @("arn:aws:s3:::$ArtifactsBucket", "arn:aws:s3:::$ArtifactsBucket/*")
                Condition = @{ Bool = @{ "aws:SecureTransport" = "false" } }
            })
        }
        $lifecycle = @{
            Rules = @(@{
                ID = "expire-old-versions"; Status = "Enabled"; Filter = @{ Prefix = "" }
                NoncurrentVersionExpiration = @{ NoncurrentDays = 30 }
                AbortIncompleteMultipartUpload = @{ DaysAfterInitiation = 7 }
            })
        }
        Write-Utf8File (Join-Path $settings "policy.json") ($policy | ConvertTo-Json -Depth 10)
        Write-Utf8File (Join-Path $settings "lifecycle.json") ($lifecycle | ConvertTo-Json -Depth 10)
        Invoke-Aws -Arguments @("s3api", "put-public-access-block", "--bucket", $ArtifactsBucket, "--public-access-block-configuration",
            "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true") | Out-Null
        Invoke-Aws -Arguments @("s3api", "put-bucket-ownership-controls", "--bucket", $ArtifactsBucket, "--ownership-controls",
            "Rules=[{ObjectOwnership=BucketOwnerEnforced}]") | Out-Null
        Invoke-Aws -Arguments @("s3api", "put-bucket-encryption", "--bucket", $ArtifactsBucket, "--server-side-encryption-configuration",
            "Rules=[{ApplyServerSideEncryptionByDefault={SSEAlgorithm=AES256}}]") | Out-Null
        Invoke-Aws -Arguments @("s3api", "put-bucket-versioning", "--bucket", $ArtifactsBucket, "--versioning-configuration", "Status=Enabled") | Out-Null
        Invoke-Aws -Arguments @("s3api", "put-bucket-policy", "--bucket", $ArtifactsBucket, "--policy", "file://$(Join-Path $settings 'policy.json')") | Out-Null
        Invoke-Aws -Arguments @("s3api", "put-bucket-lifecycle-configuration", "--bucket", $ArtifactsBucket,
            "--lifecycle-configuration", "file://$(Join-Path $settings 'lifecycle.json')") | Out-Null
        Invoke-Aws -Arguments @("s3api", "put-bucket-tagging", "--bucket", $ArtifactsBucket, "--tagging",
            "TagSet=[{Key=Project,Value=$($script:ProjectTag)}]") | Out-Null
        Write-Detail "Versioning, encryption, public access block, HTTPS-only policy and lifecycle rule applied."
    }

    $python = Get-Python

    # 4 ------------------------------------------------------------ embedding model
    Write-Step "Embedding model ($ModelName)"
    $haveModel = $false
    if ($exists.ExitCode -eq 0) {
        $haveModel = $true
        foreach ($file in $ModelRequired) { if (-not (Test-S3Object $ArtifactsBucket "$ModelPrefix$file")) { $haveModel = $false } }
    }
    if ($haveModel) {
        Write-Detail "Already in s3://$ArtifactsBucket/$ModelPrefix"
    } elseif ($SkipModelUpload) {
        Write-Warning "The model isn't in s3://$ArtifactsBucket/$ModelPrefix and -SkipModelUpload was given: parse and vectorize will fail until it is."
    } elseif ($PSCmdlet.ShouldProcess("s3://$ArtifactsBucket/$ModelPrefix", "Download the model with fastembed and upload it")) {
        $staging = New-TempFolder "cfa-model"
        $tempFolders.Add($staging)
        $flat = Join-Path $staging "model"
        Invoke-Native -FilePath $python -Arguments @((Join-Path $PSScriptRoot "stage_embedding_model.py"), "--out", $flat, "--model", $ModelName) -Live -Label "stage_embedding_model.py"
        Invoke-Aws -Arguments @("s3", "sync", $flat, "s3://$ArtifactsBucket/$ModelPrefix", "--only-show-errors") -Live
        Write-Detail "Uploaded."
    }

    # 5 ------------------------------------------------------------ Lambda zips
    Write-Step "Lambda packages"
    $codeKeys = @{}
    if ($PSCmdlet.ShouldProcess("parse, vectorize, visualize", "Build the Lambda zips and upload new ones to s3://$ArtifactsBucket")) {
        $build = New-TempFolder "cfa-lambdas"
        $tempFolders.Add($build)
        $reportPath = Join-Path $build "report.json"
        Write-Detail "Building (pip downloads Linux wheels; the first build takes a few minutes)..."
        Invoke-Native -FilePath $python -Arguments @((Join-Path $PSScriptRoot "package_lambdas.py"), "--out-dir", $build, "--report", $reportPath) -Live -Label "package_lambdas.py"
        $report = Get-Content $reportPath -Raw | ConvertFrom-Json
        foreach ($fn in $Functions) {
            $entry = $report.$fn
            $codeKeys[$fn] = $entry.s3_key
            if (Test-S3Object $ArtifactsBucket $entry.s3_key) {
                Write-Detail "$fn unchanged ($($entry.s3_key))"
            } else {
                Write-Detail "$fn uploading $($entry.s3_key) ($($entry.zipped_mb) MB zipped, $($entry.unzipped_mb) MB unzipped)"
                Invoke-Aws -Arguments @("s3", "cp", $entry.zip_path, "s3://$ArtifactsBucket/$($entry.s3_key)", "--only-show-errors") -Live
            }
        }
    }

    # 6 ------------------------------------------------------------ stack
    Write-Step "CloudFormation stack $StackName"
    $stack = Get-StackInfo $StackName
    if ($stack) {
        Write-Detail "Current status: $($stack.Status)"
        if ($stack.Status -eq "ROLLBACK_COMPLETE") {
            Show-StackFailures $StackName
            throw "The stack's first create failed and it can't be updated. Remove it with .\destroy.ps1 -StackName $StackName, fix the cause above, and deploy again."
        }
        if ($stack.Status -like "*_IN_PROGRESS" -and $stack.Status -ne "REVIEW_IN_PROGRESS") {
            throw "The stack is busy ($($stack.Status)). Wait for it to finish, then deploy again."
        }
    }
    if ($PSCmdlet.ShouldProcess($StackName, "Create or update the stack from complete-stack.yaml")) {
        $overrides = @(
            "Environment=$Environment",
            "CasefileBucketArn=$($casefile.Arn)",
            "LambdaCodeBucket=$ArtifactsBucket",
            "ParseCodeKey=$($codeKeys['parse'])",
            "VectorizeCodeKey=$($codeKeys['vectorize'])",
            "VisualizeCodeKey=$($codeKeys['visualize'])",
            "EmbeddingModelPrefix=$ModelPrefix",
            "ExtraAllowedOrigin=$ExtraAllowedOrigin"
        )
        if ($BedrockModelId) { $overrides += "BedrockModelId=$BedrockModelId" }
        if ($ParseBatchSize -gt 0) { $overrides += "ParseBatchSize=$ParseBatchSize" }
        try {
            Invoke-Aws -Arguments (@("cloudformation", "deploy", "--stack-name", $StackName, "--template-file", $Template,
                "--s3-bucket", $ArtifactsBucket, "--s3-prefix", "cloudformation",
                "--capabilities", "CAPABILITY_IAM", "--no-fail-on-empty-changeset",
                "--tags", "Project=$($script:ProjectTag)", "Environment=$Environment",
                "--parameter-overrides") + $overrides) -Live
        } catch {
            Show-StackFailures $StackName
            throw
        }
    }

    # 7 ------------------------------------------------------------ frontend
    $stack = Get-StackInfo $StackName
    $outputs = if ($stack) { $stack.Outputs } else { @{} }
    if ($SkipFrontend) {
        Write-Step "Frontend skipped (-SkipFrontend)"
    } elseif (-not $outputs.ContainsKey("WebsiteBucketName")) {
        Write-Step "Frontend skipped (the stack has no outputs yet)"
    } else {
        Write-Step "Frontend"
        $npm = Get-NpmRunner
        Write-Detail "Node $($npm.Version)"
        if ($PSCmdlet.ShouldProcess("s3://$($outputs['WebsiteBucketName'])", "Build the frontend and upload it")) {
            Invoke-Npm $npm @("ci", "--no-audit", "--no-fund")
            Invoke-Npm $npm @("run", "build")
            $dist = Join-Path $FrontendDir "dist"
            Write-Utf8File (Join-Path $dist "config.json") (@{ apiEndpoint = $outputs["ApiEndpoint"] } | ConvertTo-Json)

            $site = "s3://$($outputs['WebsiteBucketName'])"
            $immutable = "public, max-age=31536000, immutable"
            # Hashed assets first, so pages never point at files that aren't there yet.
            # Content types are explicit: browsers refuse module scripts served with a
            # wrong type, and the CLI's guess comes from the Windows registry.
            Invoke-Aws -Arguments @("s3", "sync", (Join-Path $dist "assets"), "$site/assets", "--exclude", "*", "--include", "*.js",
                "--content-type", "text/javascript; charset=utf-8", "--cache-control", $immutable, "--only-show-errors") -Live
            Invoke-Aws -Arguments @("s3", "sync", (Join-Path $dist "assets"), "$site/assets", "--exclude", "*", "--include", "*.css",
                "--content-type", "text/css; charset=utf-8", "--cache-control", $immutable, "--only-show-errors") -Live
            Invoke-Aws -Arguments @("s3", "sync", (Join-Path $dist "assets"), "$site/assets", "--exclude", "*.js", "--exclude", "*.css",
                "--cache-control", $immutable, "--only-show-errors") -Live
            foreach ($page in Get-ChildItem $dist -Filter "*.html" -File) {
                Invoke-Aws -Arguments @("s3", "cp", $page.FullName, "$site/$($page.Name)",
                    "--content-type", "text/html; charset=utf-8", "--cache-control", "no-cache", "--only-show-errors") -Live
            }
            Invoke-Aws -Arguments @("s3", "cp", (Join-Path $dist "config.json"), "$site/config.json",
                "--content-type", "application/json", "--cache-control", "no-cache", "--only-show-errors") -Live
            # Then remove what the new build no longer has (old hashed assets, old pages).
            Invoke-Aws -Arguments @("s3", "sync", $dist, $site, "--delete", "--size-only", "--exclude", "assets/*", "--only-show-errors") -Live
            Invoke-Aws -Arguments @("s3", "sync", (Join-Path $dist "assets"), "$site/assets", "--delete", "--size-only", "--only-show-errors") -Live
            Write-Detail "Uploaded to $site"
        }
    }

    # 8 ------------------------------------------------------------ summary
    Write-Step "Done"
    if ($outputs.Count -gt 0) {
        $api = $outputs["ApiEndpoint"]
        Write-Detail "Website:          $($outputs['WebsiteURL'])"
        Write-Detail "Analytics:        $($outputs['WebsiteURL'])/analytics.html"
        Write-Detail "API:              $api"
        Write-Detail "Parsed table:     $($outputs['ParsedTableName'])  (kept if the stack is deleted)"
        Write-Detail "Vectorized table: $($outputs['VectorizedTableName'])"
        Write-Detail "Artifacts bucket: $ArtifactsBucket"
        Write-Host ""
        Write-Detail "Try the API:"
        Write-Detail "  curl.exe -s $api/parse"
        Write-Detail "  curl.exe -s $api/vectorize"
        Write-Detail "  curl.exe -s $api/visualize"
        Write-Detail "Start a run (Parse calls Bedrock for each new case file):"
        Write-Detail "  curl.exe -s -X POST $api/parse"
        $profileArg = if ($AwsProfile) { " -Profile $AwsProfile" } else { "" }
        Write-Detail "Remove it all: .\destroy.ps1$profileArg -Region $Region -StackName $StackName"
    }
} finally {
    foreach ($folder in $tempFolders) {
        if (Test-Path $folder) { Remove-Item -Recurse -Force $folder -ErrorAction SilentlyContinue }
    }
    [Console]::OutputEncoding = $previousEncoding
}
