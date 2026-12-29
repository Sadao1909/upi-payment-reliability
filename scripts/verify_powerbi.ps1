param([Parameter(Mandatory)][int]$Port, [Parameter(Mandatory)][string]$AdomdPath)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$null = [Reflection.Assembly]::LoadFrom($AdomdPath)
$connection = [Microsoft.AnalysisServices.AdomdClient.AdomdConnection]::new("Data Source=localhost:${Port};")
function Read-FirstRow ([string]$Query) {
    $command = $connection.CreateCommand()
    $command.CommandText = $Query
    $reader = $command.ExecuteReader()
    try {
        if (-not $reader.Read()) { throw 'DAX returned no rows' }
        $result = [ordered]@{}
        for ($index = 0; $index -lt $reader.FieldCount; $index++) {
            $result[$reader.GetName($index).Trim('[', ']')] = $reader.GetValue($index)
        }
        return $result
    }
    finally { $reader.Dispose(); $command.Dispose() }
}
try {
    $connection.Open()
    $catalog = $connection.GetSchemaDataSet('DBSCHEMA_CATALOGS', $null)
    if ($catalog.Tables[0].Rows.Count -ne 1) { throw 'Expected one open model in this Desktop instance' }
    $connection.ChangeDatabase([string]$catalog.Tables[0].Rows[0]['CATALOG_NAME'])
    $dax = @"
EVALUATE
ROW(
  "attempts", [Attempts],
  "successful_attempts", [Successful Attempts],
  "success_rate", [Attempt Success Rate],
  "failed_attempt_inr", [Failed Attempt INR],
  "payments", [Payments],
  "successful_payments", [Successful Payments],
  "eligible_inr", [Route Eligible INR],
  "risk_events", [Failure Runs],
  "flagged_merchants", [Flagged Merchants],
  "flagged_route_principal", [Route Principal for Flagged Merchant],
  "mature_risk_events", [Mature Runs],
  "quiet_events", [Quiet Runs],
  "matched_pairs", [Matched Pair Count],
  "quiet_exposed_matched", SUM(MatchedPairs[quiet_exposed]),
  "quiet_control_matched", SUM(MatchedPairs[quiet_control]),
  "route_a_attempts", CALCULATE([Attempts], DimBank[bank_name] = "Route A"),
  "route_a_successes", CALCULATE([Successful Attempts], DimBank[bank_name] = "Route A"),
  "recovery_20", CALCULATE([Recoverable INR], Scenario[Rate] = 20),
  "recovery_35", [Recoverable INR],
  "recovery_50", CALCULATE([Recoverable INR], Scenario[Rate] = 50)
)
"@
    $actual = Read-FirstRow $dax
    $expected = (Get-Content (Join-Path $root 'docs/python-results.json') -Raw | ConvertFrom-Json).synthetic
    $bank = Import-Csv (Join-Path $root 'data/generated/bank.csv') | Where-Object bank_name -eq 'Route A'
    $risk = Import-Csv (Join-Path $root 'data/generated/risk.csv')
    $flagged = @($risk.merchant_id | Sort-Object -Unique)
    $eligible = Import-Csv (Join-Path $root 'data/generated/eligible.csv')
    $flaggedPaise = ($eligible | Where-Object { $_.merchant_id -in $flagged } |
        Measure-Object amount_paise -Sum).Sum
    $checks = @{
        attempts = $expected.attempts
        successful_attempts = $expected.successful_attempts
        success_rate = $expected.success_rate
        failed_attempt_inr = $expected.failed_attempt_paise / 100
        payments = $expected.payments
        successful_payments = $expected.successful_payments
        eligible_inr = $expected.route_eligible_paise / 100
        risk_events = $expected.risk_events
        flagged_merchants = $flagged.Count
        flagged_route_principal = $flaggedPaise / 100
        mature_risk_events = $expected.mature_risk_events
        quiet_events = $expected.quiet_events
        matched_pairs = $expected.matched_pairs
        quiet_exposed_matched = $expected.quiet_exposed_matched
        quiet_control_matched = $expected.quiet_control_matched
        route_a_attempts = $bank.attempts
        route_a_successes = $bank.successes
        recovery_20 = $expected.scenario_inr.'0.2'
        recovery_35 = $expected.scenario_inr.'0.35'
        recovery_50 = $expected.scenario_inr.'0.5'
    }
    foreach ($key in $checks.Keys) {
        if (($null -eq $actual[$key]) -or [Math]::Abs([double]$actual[$key] - [double]$checks[$key]) -gt 0.000001) {
            throw "DAX discrepancy for ${key} (actual $($actual[$key]), expected $($checks[$key]))"
        }
    }
    $result = [ordered]@{ status = 'passed'; engine = 'Power BI Desktop local Analysis Services'; dax_values = $actual }
    $target = Join-Path $root 'docs/powerbi-reconciliation.json'
    [IO.File]::WriteAllText($target, ($result | ConvertTo-Json -Depth 5) + [Environment]::NewLine)
    Write-Output "Verified $($checks.Count) DAX values against Python and SQL."
}
finally { $connection.Dispose() }
