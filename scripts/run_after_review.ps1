param(
    [string]$ReviewDirectory = 'data/work/review-answers-only',
    [string]$Worksheet,
    [string]$HeldoutReviewDirectory = 'data/work/review-heldout',
    [switch]$Preflight
)

$ErrorActionPreference = 'Stop'

function Invoke-ProofLedgerPython {
    & uv run --locked python @args
    if ($LASTEXITCODE -ne 0) {
        throw "ProofLedger command failed with exit code $LASTEXITCODE"
    }
}

$freezePath = 'results/generation-freeze.json'
if (-not $Worksheet) {
    $Worksheet = Join-Path $ReviewDirectory 'review.completed.csv'
}
if ($Preflight) {
    Invoke-ProofLedgerPython -m proofledger.scoring $ReviewDirectory --worksheet $Worksheet --preflight
    return
}
$lockPath = Join-Path (Get-Location) 'data/work/run-after-review.lock'
$studyLock = [System.IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
try {
    if (-not (Test-Path -LiteralPath $freezePath)) {
        Invoke-ProofLedgerPython -m proofledger.scoring $ReviewDirectory --worksheet $Worksheet --expected-trials 180 --split development
        Invoke-ProofLedgerPython scripts/freeze_generation.py --catalog data/work/catalog-v3.json
    }
    $freeze = Get-Content -Raw -LiteralPath $freezePath | ConvertFrom-Json
    $progress = Invoke-ProofLedgerPython -c 'import json; from proofledger.generation import heldout_progress; print(json.dumps(heldout_progress()))' | ConvertFrom-Json
    if (-not $progress.complete) {
        Invoke-ProofLedgerPython -m proofledger.generation --split generation --base $freeze.retriever --k $freeze.k --methods memory bm25 dense hybrid calculator excerpt independent gold
    }
    Invoke-ProofLedgerPython -m proofledger.generation --split generation --progress
    if (-not (Test-Path -LiteralPath $HeldoutReviewDirectory)) {
        Invoke-ProofLedgerPython -m proofledger.generation --split generation --blind $HeldoutReviewDirectory --answered-only
    }
    Invoke-ProofLedgerPython -m proofledger.generation --split generation --validate-review $HeldoutReviewDirectory
    if (-not (Test-Path -LiteralPath (Join-Path $HeldoutReviewDirectory 'review.html'))) {
        Invoke-ProofLedgerPython -m proofledger.review_workbench $HeldoutReviewDirectory
    }
    $sample = Join-Path $HeldoutReviewDirectory 'independent'
    if (-not (Test-Path -LiteralPath $sample)) {
        Invoke-ProofLedgerPython -m proofledger.review_workbench $HeldoutReviewDirectory --independent $sample
    }
} finally {
    $studyLock.Dispose()
}
