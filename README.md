# Change order extractor

Turns a construction change order (PDF, scan or pasted text) into validated JSON with a confidence
per field and a `needs_review` flag.

## Setup

Needs Python 3.11+ and GNU make.

```
cp .env.example .env    # then fill in LLM_API_KEY
make extract FILE=samples/CO-01.pdf
```

The six sample PDFs are not in the repo because they contain names and email addresses. Put them in
`samples/` to reproduce `outputs/`.

`LLM_API_KEY` and `LLM_BASE_URL` can also be plain environment variables, and they win over `.env`.
Any OpenAI-compatible endpoint works, as long as the model accepts images. `LLM_MODEL` picks the
model and defaults to `gpt-4.1-mini`.

| Command | What it does |
| --- | --- |
| `make extract FILE=<path>` | JSON on stdout, review reasons on stderr |
| `make samples` | runs everything in `samples/` into `outputs/` |
| `make test` | unit tests, no API key needed |
| `make eval` | scores the pipeline on the labelled cases in `evals/` |
| `make schema` | regenerates `schema/change_order.schema.json` |

Pasted text works through stdin: `python -m co_extract - < email.txt`.

## Output

```json
{
  "amount": { "value": -32175.0, "confidence": 0.97 },
  "contract_number": { "value": null, "confidence": 0.97 },
  "needs_review": false
}
```

(shortened, every field is always present)

A missing field has `value: null`. Its confidence is how sure we are that it really is missing.
`approval_status` is one of `approved`, `pending`, `rejected`, `void`.

See [WRITEUP.md](WRITEUP.md) for the approach and failure modes.
