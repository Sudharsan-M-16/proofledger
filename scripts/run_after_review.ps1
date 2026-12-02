param(
    [string]$ReviewDirectory = 'data/work/review-answers-only',
    [string]$Worksheet,
    [string]$HeldoutReviewDirectory = 'data/work/review-heldout'
)

$ErrorActionPreference = 'Stop'

function Invoke-ProofLedgerPython {
    & uv run --locked python @args
    if ($LASTEXITCODE -ne 0) {
        throw "ProofLedger command failed with exit code $LASTEXITCODE"
    }
}

$freezePath = 'results/generation-freeze.json'
if (-not (Test-Path -LiteralPath $freezePath)) {
    if (-not $Worksheet) {
        $Worksheet = Join-Path $ReviewDirectory 'review.completed.csv'
    }
    Invoke-ProofLedgerPython -m proofledger.scoring $ReviewDirectory --worksheet $Worksheet --expected-trials 180
    Invoke-ProofLedgerPython scripts/freeze_generation.py --catalog data/work/catalog-v3.json
}
$freeze = Get-Content -Raw -LiteralPath $freezePath | ConvertFrom-Json
Invoke-ProofLedgerPython -m proofledger.generation --split generation --base $freeze.retriever --k $freeze.k --methods memory bm25 dense hybrid calculator excerpt independent gold
if (-not (Test-Path -LiteralPath $HeldoutReviewDirectory)) {
    Invoke-ProofLedgerPython -m proofledger.generation --split generation --blind $HeldoutReviewDirectory --answered-only
    Invoke-ProofLedgerPython -m proofledger.review_workbench $HeldoutReviewDirectory
}
