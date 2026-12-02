"""Render the blinded worksheet as a private offline review page."""

import argparse
import csv
import json
from pathlib import Path

from .study import digest, records


def render(worksheet):
    with worksheet.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = reader.fieldnames
        rows = list(reader)
    if (
        not fields
        or "blind_id" not in fields
        or len(rows) != len({r["blind_id"] for r in rows})
    ):
        raise ValueError("Expected a worksheet with unique blind IDs")
    questions = {
        r["question"]: (r["ticker"], r["doc_type"], r["year"]) for r in records()
    }
    metadata = [questions.get(row["question"]) for row in rows]
    batch = digest(worksheet.read_bytes())
    payload = json.dumps(
        {"rows": rows, "fields": fields, "metadata": metadata, "batch": batch},
        ensure_ascii=False,
    ).replace("<", "\\u003c")
    return PAGE.replace("/* REVIEW_DATA */", payload)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ProofLedger | Blinded review</title>
<style>
:root { font: 16px/1.55 system-ui, sans-serif; color: #142d33; background: #eef4f2; }
body { margin: 0 auto; max-width: 70rem; padding: 1.5rem; }
header, nav, section, aside { padding: 1rem 1.25rem; background: white; border: 1px solid #cddbd7; border-radius: .6rem; margin-bottom: .8rem; }
h1, h2, h3 { margin: .1rem 0 .5rem; line-height: 1.25; }
nav { display: flex; flex-wrap: wrap; gap: .6rem; align-items: center; }
label { display: inline-block; margin-right: 1rem; }
button, select, input, textarea { font: inherit; padding: .35rem .6rem; }
button { background: #e5efed; border: 1px solid #93b2ab; border-radius: .3rem; cursor: pointer; }
button.primary { color: white; background: #146555; }
textarea { box-sizing: border-box; width: 100%; margin-top: .4rem; }
pre { white-space: pre-wrap; overflow-wrap: anywhere; font: inherit; }
.columns { display: grid; grid-template-columns: repeat(auto-fit,minmax(min(26rem,100%),1fr)); gap: .8rem; }
</style></head><body>
<header><h1>Blinded answer review</h1>
<p>Correctness scores the answer against the question and reference. Full support requires every material claim to follow from its cited evidence. Leave ambiguous fields blank and record why. Example: a correct revenue figure cited from the wrong year can score correct = 1 and fully supported = 0.</p></header>
<nav aria-label="Review navigation">
<button id="prev">Previous</button><button id="next">Next</button><button id="pending">Next unscored</button>
<span id="progress" aria-live="polite"></span><button id="export" class="primary">Export review CSV</button>
</nav>
<section><h2 id="question"></h2><p id="metadata"></p></section>
<div class="columns">
<section><h3>Reference answer</h3><pre id="reference"></pre></section>
<section><h3>Candidate answer and citations</h3><pre id="candidate"></pre></section>
</div>
<section><h3>Shown excerpts</h3><div id="excerpts"></div></section>
<aside><h3>Review</h3>
<label>Correctness <select id="correct"><option value="">Unscored</option><option value="1">Correct</option><option value="0">Incorrect</option></select></label>
<label>Full support <select id="fully_supported"><option value="">Unscored</option><option value="1">Supported</option><option value="0">Unsupported</option></select></label>
<label>Notes<textarea id="notes" rows="3"></textarea></label>
<p id="storage" role="status">The exported CSV is the durable review record.</p></aside>
<script>
const {rows, fields, metadata, batch} = /* REVIEW_DATA */;
const element = id => document.getElementById(id);
const editable = ["correct", "fully_supported", "notes"];
const storageKey = "proofledger-review-" + batch;
const complete = row => ["0", "1"].includes(row.correct) && ["0", "1"].includes(row.fully_supported);
let index = 0;
try {
  const saved = JSON.parse(localStorage.getItem(storageKey) || "{}");
  for (const row of rows) for (const field of editable) {
    if (saved[row.blind_id]?.[field] != null) row[field] = saved[row.blind_id][field];
  }
} catch {}
function progress() {
  element("progress").textContent = (index + 1) + " of " + rows.length +
    " · " + rows.filter(complete).length + " scored";
}
function show() {
  const row = rows[index];
  element("question").textContent = row.question;
  element("reference").textContent = row.reference;
  const info = metadata[index];
  element("metadata").textContent = info ? "Benchmark scope: " + info.join(" · ") : "";
  element("candidate").textContent = JSON.stringify(JSON.parse(row.candidate), null, 2);
  const excerpts = element("excerpts");
  excerpts.replaceChildren();
  for (const [id, text] of JSON.parse(row.excerpts)) {
    const block = document.createElement("pre");
    block.textContent = "[" + id + "] " + text;
    excerpts.appendChild(block);
  }
  for (const field of editable) element(field).value = row[field] || "";
  progress();
}
for (const field of editable) element(field).addEventListener("input", event => {
  rows[index][field] = event.target.value;
  try {
    const values = Object.fromEntries(rows.map(row => [row.blind_id,
      Object.fromEntries(editable.map(id => [id, row[id]]))]));
    localStorage.setItem(storageKey, JSON.stringify(values));
  } catch { element("storage").textContent = "Browser storage is unavailable. Export the CSV to save progress."; }
  progress();
});
element("prev").onclick = () => { index = Math.max(0,index-1); show(); };
element("next").onclick = () => { index = Math.min(rows.length-1,index+1); show(); };
element("pending").onclick = () => {
  const target = rows.findIndex((row, i) => i > index && !complete(row));
  index = target < 0 ? Math.max(0, rows.findIndex(row => !complete(row))) : target;
  show();
};
element("export").onclick = () => {
  const quote = value => '"' + String(value ?? "").replaceAll('"', '""') + '"';
  const csv = [fields.map(quote).join(","), ...rows.map(row => fields.map(key => quote(row[key])).join(","))].join("\\r\\n");
  const url = URL.createObjectURL(new Blob(["\\ufeff",csv], {type:"text/csv;charset=utf-8"}));
  const link = document.createElement("a");
  link.href = url; link.download = "review.completed.csv"; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
if (rows.length) show();
</script></body></html>
"""


def main():
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("directory", type=Path)
    args = args.parse_args()
    file = args.directory / "review.html"
    file.write_text(render(args.directory / "review.csv"), encoding="utf8")
    print(file.resolve())


if __name__ == "__main__":
    main()
