# Write-up

## Approach

1. **Load.** PDF pages are flattened first, so typed-in form values become normal text. Text comes
   from the text layer with its layout kept. Each page is also rendered,
   because stamps, checkboxes and signatures often never reach the text layer. Pages with almost
   no text are treated as scans and transcribed first, separately for each read.
2. **Read three times.** The model gets the same document three times, independently. For each field
   it returns a value and the exact quote that proves it.
3. **Vote.** The most common value wins.
4. **Check the evidence.** Plain code, not the model, checks that the quote exists in the document
   and that the value follows from it: `$61.5k` proves 61500, "two weeks" proves 14.
5. **Apply rules.** See below.

The JSON is built from pydantic models, and the published schema is generated from the same models.

## Confidence

The model is never asked how confident it is. The score is

    confidence = share of reads that agree x evidence, limited by a ceiling

| Evidence | Factor |
| --- | --- |
| quote is in the document and proves the value | 1.0 |
| quote is in the document but does not prove the value | 0.5 |
| value is null but the text has something that looks like the field | 0.4 |
| quote is not in the document | 0.2 |

The ceiling is 0.97, 0.9 if any page is a scan, and 0.5 if a rule fails on that field or the
document contradicts itself. Below 0.7 a field goes to review, so one dissenting read out of three
is enough.

### Does the score mean anything?

`make eval` runs 31 labelled documents I made up (emails, tables, credits, OCR noise, scans, a prompt
injection, documents that contradict themselves) and compares confidence with accuracy.
With `gemini-2.5-flash`, 279 fields in total:

| Confidence | Fields | Wrong | Error rate |
| --- | --- | --- | --- |
| 0.7 and above | 262 | 2 | 0.8% |
| below 0.7 | 17 | 2 | 12% |

So a field below the review line was wrong far more often than one above it. The model is not
deterministic: over my last three full runs the lower group was wrong 12% to 27% of the time and the
upper group stayed under 1%. The low scores are too pessimistic as probabilities (around 0.5
confidence, but mostly correct), which I prefer to the opposite. Read the score as a ranking for review, not as an exact probability.

I looked at 23 of the documents while building and kept 8 as a holdout. The first holdout run had
98.6% of fields right, one inconsistent document that was not flagged and two that were flagged for
no good reason. It exposed two bugs (completion dates were not being copied, and "dollars ($500.00)"
was read as a negative), which I fixed. The samples then led to more changes, listed below. In the final run nothing was missed and three of
31 were flagged needlessly. Since I fixed bugs based on it, the holdout is no longer untouched. I
also relabelled one case (`20_unsigned`) from null to pending when I settled the signature rule.

The limits: the set is small, synthetic and written by the same person who wrote the rules, and
results move a little between runs. Before trusting the 0.7 line in production I would label a few
hundred real change orders and fit the factors to them. Full results are in `evals/results.json`.

## The six samples

I compared all 54 output fields with the pages by eye. Five of the six go to review.

| File | Why it is flagged |
| --- | --- |
| CO-01 | dated April 2025, but the contract is dated November 2025. Signatures are blank |
| CO-02 | 676,835.23 - 17,180.23 is not the 643,655.00 printed on the form. Signatures are blank |
| CO-03 | approval is real, but the scanned text is too garbled to match the quote |
| CO-04 | date has broken spacing in the text, and one read took the contract price as its number |
| CO-05 | not flagged |
| CO-06 | no schedule impact is stated, the output says 0 with 0.5 |

What I would mark as wrong: `pending` on CO-01 and CO-02 and `0` days on CO-06 should be null. All
three have 0.5 confidence. CO-03 has no `requested_by`, although "Ordered by Engineer" is ticked, and
that one is not caught.

The samples changed the code more than my own cases did:

- CO-04 and CO-05 keep their typed values in annotations, which text extraction skips. CO-05 looked
  like an empty form until I flattened the pages.
- CO-04 came back as approved with 0.97 although the owner never signed and the form says it is not
  valid until signed. That is now pending, and a blank required signature blocks "approved".
- The cost breakdown in CO-06's email adds up to 78,043, not 77,583. One run caught this and the
  final one did not, because the model does not always copy every line item.

## Rules that set `needs_review`

- project name, change order number or amount is missing
- date in the future or before 1990, amount over $100M, schedule impact over two years
- sign of the amount disagrees with the wording (credit, deduct, parentheses)
- contract price before + amount is not the price after
- line items do not add up to the amount
- old and new completion dates do not match the days
- contract and change order numbers are identical
- approved but undated, or approved with a required signature blank
- change order dated before the contract
- numeric date is ambiguous and the document uses day-first dates elsewhere
- not a change order, more than one change order, or too many pages

## Known failure modes

- **Consistent misreadings.** If all three reads make the same mistake and the quote contains the
  wrong number (a subtotal, say), confidence stays high. The arithmetic rules catch this only when
  the document gives enough figures.
- **Scans.** The evidence check runs against a transcript made by the same model. At first all three
  reads shared one transcript and a year misread as 2023 came back with 0.9. Now each read makes its
  own transcript, so a misread digit usually shows up as disagreement. If all three misread it the
  same way it still gets through.
- **Rules depend on the model copying the supporting figures.** If it skips the contract totals or
  completion dates, the matching rule silently does not run. A figure found by any of the three reads
  is used, which helps but does not remove the problem.
- **"Pending" is overused.** On a blank form the model took "awaiting subcontractor pricing" as the
  approval status, with 0.97. This is the one clearly wrong high-confidence value in the eval.
- **Stamps on digital PDFs.** A stamp that exists only in the image cannot be matched to the text,
  so it lands in review even when it was read correctly.
- **Several change orders in one file.** The output is one object per document, so these are flagged
  but not split.
- **Dates** are read as month/day/year unless the document shows otherwise.
- **Working days** are returned as written, not converted to calendar days.
- **Long files.** Only the first 15 pages are read, and the result is flagged.
- **Descriptions** are only checked by word overlap, so that score means the least.
- **Cost.** Three reads cost three times as much as one.

## Choices the brief left open

- A null field keeps the `{"value": null, "confidence": ...}` shape so consumers can treat every
  field the same way.
- A blank signature line alone gives `approval_status: null`. If the form says it is not valid until
  signed, a missing signature makes it `pending`.
- Review reasons go to stderr so stdout stays exactly the requested object.
