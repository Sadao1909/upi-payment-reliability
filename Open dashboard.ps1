$ErrorActionPreference = 'Stop'
$folder = Join-Path $PSScriptRoot 'dashboard/data'
$project = Join-Path $PSScriptRoot 'dashboard/UPI.pbip'
$parameter = Join-Path $PSScriptRoot 'dashboard/UPI.SemanticModel/definition/expressions.tmdl'
$fact = Join-Path $folder 'FactAttempt.csv'
if (-not (Test-Path -LiteralPath $fact)) {
    throw 'The Power BI data folder is missing. Generate the inputs with python -m upi.'
}
$localPath = (Resolve-Path -LiteralPath $folder).Path.Replace('"', '""')
$value = 'expression DataFolder = "' + $localPath + '" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]'
[IO.File]::WriteAllText($parameter, $value + [Environment]::NewLine, [Text.UTF8Encoding]::new($false))
Start-Process -FilePath $project
