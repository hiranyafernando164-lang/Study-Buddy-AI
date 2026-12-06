"""Entity extraction for StudyBot: durations, scores, dates, priorities and fuzzy matching of the user's own topics, courses and tasks.

Everything is rule based and deterministic. Each finder returns (value, (start, end)) so callers can cut the matched text out
of the message before extracting a free-text title.
"""
import difflib
import re
from datetime import date, timedelta

WEEKDAYS = {"monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "tues": 1, "wednesday": 2, "wed": 2, "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
            "friday": 4, "fri": 4, "saturday": 5, "sat": 5, "sunday": 6, "sun": 6}
MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}
MONTH_RE = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"


def _month(s: str) -> int:
    return MONTHS[s[:3].lower()]


# ---------------------------------------------------------------- durations
def find_duration(text: str):
    t = text.lower()
    pats = [
        (r"\ban hour and a half\b|\b1\.5 hours?\b", lambda m: 90),
        (r"\bhalf an hour\b|\bhalf hour\b|\ba half hour\b", lambda m: 30),
        (r"\b(\d+)\s*h(?:ours?|rs?)?\s*(?:and\s*)?(\d{1,2})\s*(?:m(?:in(?:ute)?s?)?)?\b(?!\s*(?:tasks?|cards?|topics?))", lambda m: int(m[1]) * 60 + int(m[2])),
        (r"\b(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b", lambda m: round(float(m[1]) * 60)),
        (r"\b(?:an|one|a)\s+hour\b", lambda m: 60),
        (r"\b(\d+)\s*(?:minutes?|mins?|m)\b", lambda m: int(m[1])),
    ]
    for p, f in pats:
        m = re.search(p, t)
        if m:
            return f(m), m.span()
    return None, None


# ---------------------------------------------------------------- scores
def find_score(text: str, skip: tuple | None = None):
    t = text.lower()
    if skip:  # blank out the duration so "45 minutes" is not read as a score
        t = t[:skip[0]] + " " * (skip[1] - skip[0]) + t[skip[1]:]
    m = re.search(r"\b(\d{1,3})\s*/\s*(\d{1,3})\b", t)
    if m and int(m[2]) > 0 and int(m[1]) <= int(m[2]):
        return round(100 * int(m[1]) / int(m[2])), m.span()
    m = re.search(r"\b(\d{1,3}(?:\.\d+)?)\s*(?:%|percent|pct)", t)
    if m and float(m[1]) <= 100:
        return round(float(m[1])), m.span()
    m = re.search(r"(?:scored?|got|score(?: of| was| is)?|result|marks?|grade|mark|:|,)\s*(?:a\s+|an\s+|of\s+)?(\d{1,3})\b(?!\s*(?:/|min|hour|h\b|days?))", t)
    if m and int(m[1]) <= 100:
        return int(m[1]), m.span()
    m = re.search(r"\b(?:quiz|test)\b.*?\b(\d{1,3})\b(?!\s*(?:/|min|hour|h\b|days?))", t)
    if m and int(m[1]) <= 100:
        return int(m[1]), m.span(1)
    return None, None


# ---------------------------------------------------------------- dates
def find_date(text: str, today: date | None = None):
    today = today or date.today()
    t = text.lower()
    m = re.search(r"\b(20\d\d)-(\d{1,2})-(\d{1,2})\b", t)
    if m:
        try:
            return date(int(m[1]), int(m[2]), int(m[3])), m.span()
        except ValueError:
            pass
    for word, off in (("day after tomorrow", 2), ("tomorrow", 1), ("tmrw", 1), ("tmr", 1), ("tonight", 0), ("today", 0), ("yesterday", -1)):
        m = re.search(rf"\b{word}\b", t)
        if m:
            return today + timedelta(days=off), m.span()
    m = re.search(r"\bin\s+(\d+|a|one|two|three|four|five)\s+(day|days|week|weeks)\b", t)
    if m:
        n = {"a": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}.get(m[1]) or int(m[1])
        return today + timedelta(days=n * (7 if m[2].startswith("week") else 1)), m.span()
    m = re.search(r"\bnext week\b", t)
    if m:
        return today + timedelta(days=7), m.span()
    m = re.search(r"\b(?:end of (?:the )?week)\b", t)
    if m:
        return today + timedelta(days=(4 - today.weekday()) % 7), m.span()
    m = re.search(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:of\s+)?{MONTH_RE}\b(?:\s*,?\s*(20\d\d))?", t) or None
    mm = re.search(rf"\b{MONTH_RE}\s+(\d{{1,2}})(?:st|nd|rd|th)?\b(?:\s*,?\s*(20\d\d))?", t)
    for match, order in ((m, "dm"), (mm, "md")):
        if match:
            day, mon = (int(match[1]), _month(match[2])) if order == "dm" else (int(match[2]), _month(match[1]))
            year = int(match[3]) if match[3] else today.year
            try:
                d = date(year, mon, day)
            except ValueError:
                continue
            if not match[3] and d < today:
                d = date(year + 1, mon, day)
            return d, match.span()
    m = re.search(r"\b(\d{1,2})/(\d{1,2})(?:/(20\d\d|\d\d))?\b", t)
    if m:
        a, b = int(m[1]), int(m[2])
        day, mon = (a, b) if b <= 12 else (b, a)
        year = int(m[3]) + (2000 if m[3] and len(m[3]) == 2 else 0) if m[3] else today.year
        try:
            d = date(year, mon, day)
            if not m[3] and d < today:
                d = date(year + 1, mon, day)
            return d, m.span()
        except ValueError:
            pass
    m = re.search(r"\b(?:(next|this|on)\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues?|wed|thu(?:rs?)?|fri|sat|sun)\b", t)
    if m:
        target = WEEKDAYS[m[2]]
        diff = (target - today.weekday()) % 7
        if m[1] == "next" and diff == 0:
            diff = 7
        elif m[1] == "next" and diff < 7 and target <= today.weekday():
            diff = diff
        return today + timedelta(days=diff), m.span()
    return None, None


def find_priority(text: str):
    t = text.lower()
    if re.search(r"\b(urgent|asap|high[- ]priority|important|top priority)\b", t):
        return 1
    if re.search(r"\b(low[- ]priority|whenever|not urgent|no rush)\b", t):
        return 3
    return None


# ---------------------------------------------------------------- fuzzy matching
STOP = {"a", "an", "the", "of", "and", "to", "in", "on", "for", "my", "about", "with", "is", "are", "at", "it", "me", "i", "or", "by"}
GENERIC = {"algorithms", "algorithm", "analysis", "strategies", "diagrams", "engineering", "systems", "basics", "introduction", "intro", "and", "design"}


def toks(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower().replace("'", ""))


def stem(w: str) -> str:
    for suf in ("ing", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _tok_match(a: str, b: str) -> bool:
    return a == b or (len(a) >= 4 and len(b) >= 4 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.84)


def aliases(name: str) -> set[str]:
    words = [w for w in toks(name) if w not in STOP]
    out = set()
    if len(words) >= 3:
        out.add("".join(w[0] for w in words))
    low = name.lower()
    if "database" in low:
        out |= {"db", "dbms"}
    if "software" in low:
        out.add("swe")
    return out


def best_match(text: str, items: list[dict], key: str = "name", min_score: float = 0.5):
    """Return the item whose name best overlaps the message, or None. Handles plurals, small typos and acronyms like 'dsa'."""
    mt = [stem(t) for t in toks(text)]
    raw = set(toks(text))
    best, best_key = None, (0.0, 0)
    for it in items:
        name = it[key]
        nt = [stem(t) for t in toks(name) if t not in STOP]
        if not nt:
            continue
        if aliases(name) & raw:
            score, hits = 1.0, len(nt)
        else:
            w = [0.4 if t in GENERIC else 1.0 for t in nt]
            hit_w = [wi for t, wi in zip(nt, w) if any(_tok_match(t, x) for x in mt)]
            hits = len(hit_w)
            score = sum(hit_w) / sum(w)
            if hits == 0 or (hits == 1 and max(hit_w) < 1.0):
                continue
            if hits == 1 and len(nt) > 1 and not any(len(t) >= 4 and any(_tok_match(t, x) for x in mt) for t, wi in zip(nt, w) if wi == 1.0):
                continue
        k = (round(score, 3), hits)
        if score >= min_score and k > best_key:
            best, best_key = it, k
    return best


def remove_span(text: str, span) -> str:
    return text if not span else (text[: span[0]] + " " + text[span[1]:])


def clean_spaces(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip(" ,.;:-")


LEAD = re.compile(
    r"^(?:please\s+|pls\s+|can you\s+|could you\s+)?(?:(?:add|create|make|put|schedule|set up|set|new|log|record)\s+)?(?:(?:a|an|the|my)\s+)?(?:new\s+)?"
    r"(?:(?:high|low)[- ]priority\s+|urgent\s+)?(?:task|todo|to-do|assignment|deadline|reminder|homework)?\s*(?:called|named|to|for|:|-)?\s*", re.I)


def task_title(text: str, spans: list) -> str | None:
    """Pull a task title out of a message after cutting dates, durations and priority words."""
    t = text
    for s in sorted([s for s in spans if s], reverse=True):
        t = t[: s[0]] + " " + t[s[1]:]
    t = re.sub(r"\bremind me to\b|\bi (?:need|have|must|should|got) to\b|\bdon't forget to\b", " ", t, flags=re.I)
    t = LEAD.sub("", t.strip(), count=1)
    t = re.sub(r"\b(?:high|low)[- ]priority\b|\burgent\b|\basap\b|\bnot urgent\b", " ", t, flags=re.I)
    t = re.sub(r"(?:^|\s)(?:due|by|on|before|until|for|at|in)\s*$", "", clean_spaces(t), flags=re.I)
    t = re.sub(r"\s+(?:due|by|on|before|until)\s+(?:due|by|on)?\s*$", "", t, flags=re.I)
    t = clean_spaces(t)
    return (t[0].upper() + t[1:]) if len(t) >= 3 else None


def split_card(text: str):
    """Parse 'flashcard: front = back', 'card front => back' or 'q: front a: back'. Returns (front, back) or None."""
    m = re.search(r"\bq(?:uestion)?\s*[:\-]\s*(.+?)\s+a(?:nswer)?\s*[:\-]\s*(.+)$", text, re.I | re.S)
    if m:
        return clean_spaces(m[1]), clean_spaces(m[2])
    m = re.search(r"(?:flash\s*cards?|cards?)\s*[:\-]?\s*(.+?)\s*(?:=>|->|::|\||=)\s*(.+)$", text, re.I | re.S)
    if not m:
        m = re.search(r"^(.+?)\s*(?:=>|::|\|)\s*(.+)$", text, re.S)
    if m:
        front, back = clean_spaces(m[1]), clean_spaces(m[2])
        front = re.sub(r"^(?:please\s+)?(?:add|make|create|new)?\s*(?:a|an)?\s*(?:new\s+)?(?:flash\s*cards?|cards?)\s*[:\-]?\s*", "", front, flags=re.I)
        if front and back:
            return front, back
    return None
