from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from .document import Document
from .evidence import coverage, squash, support
from .llm import Client
from .models import FIELDS, ChangeOrder, Reading
from .rules import Issue, check

READS = 3
REVIEW_BELOW = 0.7
CEILING = 0.97
SCANNED_CEILING = 0.9
DISPUTED_CEILING = 0.5
FIGURES = (
    "contract_amount_before",
    "contract_amount_after",
    "completion_before",
    "completion_after",
    "contract_date",
)


def extract(doc: Document, client: Client) -> tuple[ChangeOrder, list[Issue]]:
    with ThreadPoolExecutor(READS) as pool:
        results = list(pool.map(lambda _: read_once(doc, client), range(READS)))
    texts, readings = zip(*results)
    return combine(list(readings), doc, list(texts))


def read_once(doc: Document, client: Client) -> tuple[str, Reading]:
    # each read makes its own transcript, a shared one would let a misread digit confirm itself
    text = transcribe_scans(doc, client) if doc.scanned_pages else doc.text
    return text, client.read(text, doc.images)


def transcribe_scans(doc: Document, client: Client) -> str:
    pages = [client.transcribe(doc.images[index]) for index in doc.scanned_pages]
    return "\n\n".join(filter(None, [doc.text.strip(), *pages]))


def combine(
    readings: list[Reading], doc: Document, texts: list[str] | None = None
) -> tuple[ChangeOrder, list[Issue]]:
    texts = texts or [doc.text] * len(readings)
    picks = {field: vote(field, readings) for field in FIELDS}
    values = {field: candidate.value for field, (candidate, _, _) in picks.items()}
    quotes = {field: candidate.quote for field, (candidate, _, _) in picks.items()}

    best = closest(readings, values)
    issues = check(values, quotes, fill_figures(readings, best), replace(doc, text=texts[best]))
    issues += [Issue(f"document contradicts itself on {f}", (f,)) for f in disputed(readings)]
    suspect = {field for issue in issues for field in issue.fields}

    scored = {}
    for field, (candidate, agreement, source) in picks.items():
        ceiling = SCANNED_CEILING if doc.scanned_pages else CEILING
        if field in suspect:
            ceiling = DISPUTED_CEILING
        backing = support(field, candidate.value, candidate.quote, texts[source])
        confidence = round(min(agreement * backing, ceiling), 2)
        scored[field] = {"value": candidate.value, "confidence": confidence}
        if confidence < REVIEW_BELOW and field not in suspect:
            issues.append(Issue(f"low confidence in {field}", (field,)))

    return ChangeOrder(**scored, needs_review=bool(issues)), issues


def vote(field: str, readings: list[Reading]):
    candidates = [getattr(reading, field) for reading in readings]
    votes = [sum(same(field, a.value, b.value) for b in candidates) for a in candidates]
    best = votes.index(max(votes))
    return candidates[best], votes[best] / len(candidates), best


def same(field: str, a, b) -> bool:
    if a is None or b is None:
        return a is b
    if field == "description":
        return max(coverage(a, b), coverage(b, a)) >= 0.5
    if field == "requested_by":
        return squash(a) in squash(b) or squash(b) in squash(a)
    if isinstance(a, str):
        return squash(a) == squash(b)
    return a == b


def closest(readings: list[Reading], values: dict) -> int:
    def matches(index):
        return sum(same(f, getattr(readings[index], f).value, values[f]) for f in FIELDS)

    return max(range(len(readings)), key=matches)


def fill_figures(readings: list[Reading], best: int) -> Reading:
    # a read sometimes skips a figure, and then the rule that needs it would never run
    chosen = readings[best]
    found = {}
    for name in FIGURES:
        stated = [getattr(r, name) for r in [chosen, *readings] if getattr(r, name) is not None]
        found[name] = stated[0] if stated else None
    return chosen.model_copy(update=found)


def disputed(readings: list[Reading]) -> list[str]:
    return [f for f in FIELDS if sum(f in r.conflicts for r in readings) * 2 > len(readings)]
