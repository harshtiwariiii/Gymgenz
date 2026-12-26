"""Quick typed logging: "bench 60x8x3" becomes three sets.

One exercise per line (";" also starts a new one). What a line can say:

    bench 60x8              one set: 60 kg x 8 reps
    bench 60x8x3            three sets of 60 x 8
    bench 60x8,8,7          three sets at 60 kg: 8, 8 and 7 reps
    bench 60x8 65x6 70x4    a set at each weight
    squat 100 5x5           5 sets of 5 at 100 kg (sets x reps, then the weight)
    bench 135lb x5          pounds are turned into kg
    pullup x8 / pullup 8    bodyweight moves: just the reps
    pullup 3x8              bodyweight: 3 sets of 8 (no "+", so not 3 kg)
    pullup +10x8            10 kg added on a belt
    bw 72.5 / weight 72.5   body weight for the day
    waist 81 / arm 35cm     tape measurements (inches with "in")
    yesterday / 12/12 / mon a date line: the lines below it are for that day

"#" starts a comment. Exercise names match the gym's list and the shared one,
then common short names (bp, ohp, rdl, dl, pulldown), then close spellings.
"""

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from difflib import get_close_matches

LB_TO_KG = Decimal("0.45359237")
INCH_TO_CM = Decimal("2.54")
MAX_LINES = 40
MAX_SETS_PER_LINE = 20
MAX_REPS = 50
MAX_WEIGHT = Decimal("500")

# Short names people type, mapped to the shared catalogue.
ALIASES = {
    "Barbell Bench Press": ["bench", "bp", "bench press", "flat bench", "barbell bench", "bb bench", "flat bench press"],
    "Incline Dumbbell Press": ["incline", "incline db", "incline press", "incline dumbbell", "incline db press", "incline bench"],
    "Chest Press Machine": ["chest press", "machine press", "machine chest press"],
    "Cable Fly": ["fly", "flye", "cable flye", "pec fly", "crossover", "cable crossover", "pec deck"],
    "Push-up": ["pushup", "push up", "pushups"],
    "Deadlift": ["dl", "deadlift", "dead", "deads", "conventional deadlift"],
    "Barbell Row": ["row", "bb row", "barbell row", "bent over row", "bent row", "bor"],
    "Lat Pulldown": ["pulldown", "lat pulldown", "lat pull", "lat pull down", "pull down"],
    "Seated Cable Row": ["cable row", "seated row", "seated cable row", "low row"],
    "Pull-up": ["pullup", "pull up", "pullups"],
    "Overhead Press": ["ohp", "overhead press", "military press", "military", "standing press", "press"],
    "Dumbbell Shoulder Press": ["db press", "shoulder press", "db shoulder press", "dumbbell press", "seated db press"],
    "Lateral Raise": ["lateral", "laterals", "lateral raise", "side raise", "lat raise", "side lateral"],
    "Barbell Curl": ["curl", "curls", "bicep curl", "biceps curl", "bb curl", "barbell curl"],
    "Hammer Curl": ["hammer", "hammers", "hammer curl"],
    "Tricep Pushdown": ["pushdown", "pushdowns", "tricep pushdown", "triceps pushdown", "rope pushdown", "push down"],
    "Close-Grip Bench Press": ["cgbp", "close grip", "close grip bench", "close grip bench press", "cg bench"],
    "Dips": ["dip", "dips", "parallel bar dip"],
    "Wrist Curl": ["wrist curl", "wrist curls"],
    "Back Squat": ["squat", "squats", "back squat", "bb squat"],
    "Leg Press": ["leg press", "lp"],
    "Leg Extension": ["leg extension", "extension", "extensions", "leg ext", "quad extension"],
    "Romanian Deadlift": ["rdl", "romanian deadlift", "romanian", "stiff leg deadlift", "sldl"],
    "Leg Curl": ["leg curl", "ham curl", "hamstring curl", "lying leg curl", "seated leg curl"],
    "Hip Thrust": ["hip thrust", "thrust", "glute bridge", "hip thrusts"],
    "Standing Calf Raise": ["calf", "calves", "calf raise", "standing calf raise", "calf raises"],
    "Cable Crunch": ["crunch", "crunches", "cable crunch"],
    "Hanging Leg Raise": ["leg raise", "hanging leg raise", "leg raises", "hlr"],
}

BODY_WORDS = {"bw": "weight_kg", "weight": "weight_kg", "wt": "weight_kg", "body weight": "weight_kg", "bodyweight": "weight_kg", "body": "weight_kg",
              "waist": "waist_cm", "chest": "chest_cm", "arm": "arm_cm", "arms": "arm_cm", "bicep": "arm_cm", "thigh": "thigh_cm", "thighs": "thigh_cm"}
BODY_LIMITS = {"weight_kg": (Decimal("20.1"), Decimal("399.9")), "waist_cm": (Decimal("30"), Decimal("250")), "chest_cm": (Decimal("40"), Decimal("250")),
               "arm_cm": (Decimal("10"), Decimal("80")), "thigh_cm": (Decimal("20"), Decimal("120"))}
WEEKDAYS = {name: i for i, names in enumerate([("mon", "monday"), ("tue", "tues", "tuesday"), ("wed", "wednesday"), ("thu", "thur", "thurs", "thursday"),
                                                 ("fri", "friday"), ("sat", "saturday"), ("sun", "sunday")]) for name in names}

LINE = re.compile(r"^\s*(?P<name>[^\d+@#]*?)\s*(?P<rest>(?:[+@]?\d|(?:bw\s*)?[x×*]\s*\d|bw\b).*)?$", re.IGNORECASE)
PAIR = re.compile(r"^(?P<plus>\+)?(?P<a>\d+(?:\.\d+)?)(?P<unit>kg|lbs?)?x(?P<b>\d+)(?:x(?P<c>\d+))?$")
REPS_ONLY = re.compile(r"^(?:bw)?x(?P<b>\d+)(?:x(?P<c>\d+))?$")
NUMBER = re.compile(r"^(?P<plus>\+)?(?P<a>\d+(?:\.\d+)?)(?P<unit>kg|lbs?)?$")
BODY_LINE = re.compile(r"^\s*(?P<word>[a-z ]+?)\s*[:=]?\s*(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>kg|lbs?|cm|in|inch|inches|\")?\s*$", re.IGNORECASE)


@dataclass
class ParsedSet:
    weight_kg: Decimal
    reps: int


@dataclass
class ParsedLine:
    line_no: int
    text: str
    kind: str  # sets | body | date | error
    day: date
    exercise: object | None = None
    sets: list[ParsedSet] = field(default_factory=list)
    body: dict = field(default_factory=dict)
    note: str | None = None
    error: str | None = None


def norm(text: str) -> str:
    """Lower case, no punctuation, simple plurals dropped, no spaces: "Push-ups" -> "pushup"."""
    text = re.sub(r"[^a-z0-9ऀ-ॿ ]+", " ", text.lower().replace("-", " "))
    words = [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in text.split()]
    return "".join(words)


def _rank(ex) -> int:
    """0 shared, 1 the gym's, 2 the member's own."""
    if ex.gym_id is None:
        return 0
    return 2 if getattr(ex, "member_id", None) else 1


class ExerciseMatcher:
    """Finds an exercise by what someone typed. On the same name the member's own wins,
    then the gym's, then the shared catalogue's."""

    def __init__(self, exercises: list):
        self.by_key: dict[str, object] = {}
        ranked = sorted(exercises, key=_rank)  # shared first; the gym's, then the member's own, overwrite
        for ex in ranked:
            self.by_key[norm(ex.name)] = ex
            if getattr(ex, "name_hi", None):
                self.by_key.setdefault(norm(ex.name_hi), ex)
        shared = {ex.name: ex for ex in exercises if ex.gym_id is None}
        self.alias: dict[str, object] = {}
        for name, words in ALIASES.items():
            if name in shared:
                for w in words:
                    self.alias.setdefault(norm(w), shared[name])
        self.names = {norm(ex.name): ex for ex in ranked}

    def find(self, typed: str) -> tuple[object | None, str | None]:
        key = norm(typed)
        if not key:
            return None, "Start the line with an exercise, e.g. bench 60x8"
        if key in self.by_key:
            return self.by_key[key], None
        if key in self.alias:
            return self.alias[key], None
        # Every typed word starts a word of exactly one exercise: "lat pull" -> Lat Pulldown.
        words = [w for w in re.split(r"[\s\-]+", typed.lower()) if w]
        hits = {id(ex): ex for ex in self.names.values()
                if all(any(n.startswith(w) for n in re.split(r"[\s\-]+", ex.name.lower())) for w in words)}
        if len(hits) == 1:
            return next(iter(hits.values())), None
        close = get_close_matches(key, list(self.by_key) + list(self.alias), n=1, cutoff=0.8)
        if close:
            return self.by_key.get(close[0]) or self.alias[close[0]], None
        if len(hits) > 1:
            options = sorted(ex.name for ex in hits.values())
            return None, f"“{typed}” could be {', '.join(options[:4])}. Type more of the name."
        return None, f"No exercise called “{typed}”. Check the spelling, or add it as a new exercise."


def parse_day(text: str, today: date) -> date | None:
    """A line that is only a date: today, yesterday, a weekday (the latest one), 2026-12-12 or 12/12 (day/month)."""
    t = text.strip().lower().rstrip(":")
    if t in ("today", "aaj"):
        return today
    if t in ("yesterday", "kal"):
        return today - timedelta(days=1)
    if t in WEEKDAYS:
        return today - timedelta(days=(today.weekday() - WEEKDAYS[t]) % 7)
    guess_year = False
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", t)
    if m:
        y, mo, d = (int(g) for g in m.groups())
    else:
        m = re.fullmatch(r"(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?", t)  # Indian order: day/month
        if not m:
            return None
        d, mo = int(m.group(1)), int(m.group(2))
        if m.group(3):
            y = int(m.group(3))
            y = y + 2000 if y < 100 else y
        else:
            y, guess_year = today.year, True
    try:
        day = date(y, mo, d)
        if guess_year and day > today:  # "28/12" typed in January means last December
            day = date(y - 1, mo, d)
    except ValueError:
        return None
    return day


def _to_kg(value: Decimal, unit: str | None) -> Decimal:
    if unit and unit.startswith("lb"):
        return (value * LB_TO_KG).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return value


def _body_line(text: str) -> tuple[str, Decimal, str | None] | None:
    m = BODY_LINE.match(text)
    if not m or m.group("word").strip().lower() not in BODY_WORDS:
        return None
    key = BODY_WORDS[m.group("word").strip().lower()]
    value, unit = Decimal(m.group("value")), (m.group("unit") or "").lower()
    note = None
    if key == "weight_kg":
        if unit in ("cm", "in", "inch", "inches", '"'):
            return None
        if unit.startswith("lb"):
            note = f"{value} lb = {_to_kg(value, unit).quantize(Decimal('0.1'))} kg"
        value = _to_kg(value, unit)
    else:
        if unit in ("kg", "lb", "lbs"):
            return None
        if unit in ("in", "inch", "inches", '"'):
            note = f"{value} in = {(value * INCH_TO_CM).quantize(Decimal('0.1'))} cm"
            value = value * INCH_TO_CM
    return key, value.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP), note


def parse_sets(rest: str, bodyweight: bool) -> tuple[list[ParsedSet], str | None, str | None]:
    """(sets, note, error) from the part after the exercise name."""
    rest = rest.lower().replace("×", "x").replace("*", "x")
    rest = re.sub(r"\breps?\b|\bsets?\b", " ", rest)
    rest = re.sub(r"(\d)\s+(kg|lbs?)\b", r"\1\2", rest)
    rest = re.sub(r"\s*x\s*", "x", rest)
    groups: list[dict] = []  # {"weight": Decimal | None, "reps": [int], "times": int, "sets_first": bool}
    weights: list[Decimal] = []
    notes: list[str] = []
    for m in re.finditer(r"(\s*,\s*|\s+)?([^\s,]+)", rest):
        comma, atom = bool(m.group(1) and "," in m.group(1)), m.group(2).lstrip("@")
        if atom == "bw":
            continue
        pair, reps_only, number = PAIR.match(atom), REPS_ONLY.match(atom), NUMBER.match(atom)
        if pair:
            a, unit, plus = Decimal(pair.group("a")), pair.group("unit"), bool(pair.group("plus"))
            b, c = int(pair.group("b")), int(pair.group("c")) if pair.group("c") else None
            if unit and unit.startswith("lb"):
                notes.append(f"{a} lb = {_to_kg(a, unit)} kg")
            # "3x8" on a bodyweight move means sets x reps; added weight needs a "+".
            sets_first = not unit and not plus and c is None and a == a.to_integral_value() and 0 < a <= 10 and bodyweight
            if sets_first:
                groups.append({"weight": None, "reps": [b], "times": int(a), "sets_first": True})
            else:
                groups.append({"weight": _to_kg(a, unit), "reps": [b], "times": c or 1, "sets_first": False, "plain": not unit and not plus and c is None})
        elif reps_only:
            c = reps_only.group("c")
            groups.append({"weight": Decimal(0), "reps": [int(reps_only.group("b"))], "times": int(c) if c else 1, "sets_first": False})
        elif number:
            a, unit, plus = Decimal(number.group("a")), number.group("unit"), bool(number.group("plus"))
            whole = a == a.to_integral_value() and not unit and not plus
            if comma and whole and groups and groups[-1]["times"] == 1:
                groups[-1]["reps"].append(int(a))  # 60x8,8,7
            elif bodyweight and whole and not groups and not weights:
                groups.append({"weight": Decimal(0), "reps": [int(a)], "times": 1, "sets_first": False})  # pushups 20
            elif comma and whole and groups and groups[-1]["times"] != 1:
                return [], None, "Write either 60x8x3 or 60x8,8,8, not both"
            else:
                if unit and unit.startswith("lb"):
                    notes.append(f"{a} lb = {_to_kg(a, unit)} kg")
                weights.append(_to_kg(a, unit))
        else:
            return [], None, f"Can't read “{atom}”. Write weight x reps, e.g. 60x8 or 60x8x3"

    if weights:
        if len(weights) > 1:
            return [], None, "Two weights on one line. Write each set as weight x reps: 60x8 65x6"
        # "squat 100 5x5": the lone number is the weight, and AxB is sets x reps.
        plain = [g for g in groups if g.get("plain") or g["sets_first"]]
        if len(groups) != 1 or not plain or len(groups[0]["reps"]) != 1:
            return [], None, "Add the reps: 60x8, or sets x reps then the weight: 5x5 100"
        g = groups[0]
        if not g["sets_first"] and g["weight"] != g["weight"].to_integral_value():
            return [], None, "Write sets x reps then the weight: 5x5 100"
        times = int(g["weight"]) if not g["sets_first"] else g["times"]
        if not 1 <= times <= 10:
            return [], None, "Sets must be 1 to 10. Write sets x reps then the weight: 5x5 100"
        groups = [{"weight": weights[0], "reps": g["reps"], "times": times, "sets_first": False}]
    if not groups:
        return [], None, "Add the reps: 60x8" if not bodyweight else "Add the reps: x8"

    out: list[ParsedSet] = []
    for g in groups:
        weight = g["weight"] if g["weight"] is not None else Decimal(0)
        if weight > MAX_WEIGHT:
            return [], None, f"{weight} kg is more than {MAX_WEIGHT} kg. Check the weight."
        if g["times"] > 10:
            return [], None, "At most 10 sets at a time: 60x8x10"
        for reps in g["reps"]:
            if not 1 <= reps <= MAX_REPS:
                return [], None, f"Reps must be 1 to {MAX_REPS}"
            out.extend(ParsedSet(weight.quantize(Decimal("0.01")), reps) for _ in range(g["times"]))
    if len(out) > MAX_SETS_PER_LINE:
        return [], None, f"At most {MAX_SETS_PER_LINE} sets on one line"
    return out, "; ".join(notes) or None, None


def parse(text: str, exercises: list, start_day: date, today: date) -> list[ParsedLine]:
    matcher = ExerciseMatcher(exercises)
    day = start_day
    lines: list[ParsedLine] = []
    raw = [part for chunk in text.splitlines() for part in chunk.split(";")]
    for no, original in enumerate(raw, start=1):
        line = original.split("#")[0].split("//")[0].strip()
        if not line:
            continue
        if len(lines) >= MAX_LINES:
            lines.append(ParsedLine(no, line, "error", day, error=f"At most {MAX_LINES} lines at a time"))
            break
        when = parse_day(line, today)
        if when is not None:
            if when > today:
                lines.append(ParsedLine(no, line, "error", day, error="Date can't be in the future"))
            else:
                day = when
                lines.append(ParsedLine(no, line, "date", day))
            continue
        body = _body_line(line)
        if body:
            key, value, note = body
            low, high = BODY_LIMITS[key]
            if not low <= value <= high:
                lines.append(ParsedLine(no, line, "error", day, error=f"{value} looks wrong for {key.split('_')[0]}"))
            else:
                lines.append(ParsedLine(no, line, "body", day, body={key: value}, note=note))
            continue
        m = LINE.match(line)
        name, rest = (m.group("name"), m.group("rest")) if m else (line, None)
        exercise, problem = matcher.find(name or "")
        if exercise is None:
            lines.append(ParsedLine(no, line, "error", day, error=problem))
            continue
        if not rest:
            lines.append(ParsedLine(no, line, "error", day, exercise=exercise, error="Add the reps: 60x8" if exercise.equipment != "bodyweight" else "Add the reps: x8"))
            continue
        try:
            sets, note, problem = parse_sets(rest, exercise.equipment == "bodyweight")
        except (InvalidOperation, ValueError):
            sets, note, problem = [], None, "Can't read the numbers. Write weight x reps, e.g. 60x8"
        if problem:
            lines.append(ParsedLine(no, line, "error", day, exercise=exercise, error=problem))
        else:
            lines.append(ParsedLine(no, line, "sets", day, exercise=exercise, sets=sets, note=note))
    return lines


def format_sets(sets: list[tuple[Decimal, int]], bodyweight: bool) -> str:
    """[(60, 8), (60, 8), (65, 6)] -> "60x8,8 65x6"; bodyweight with nothing added -> "x12,10"."""
    parts: list[str] = []
    last_weight: Decimal | None = None
    for weight, reps in sets:
        if weight == last_weight:
            parts[-1] += f",{reps}"
            continue
        w = Decimal(weight).normalize()
        w_text = format(w, "f")
        if bodyweight:
            parts.append(f"x{reps}" if w == 0 else f"+{w_text}x{reps}")
        else:
            parts.append(f"{w_text}x{reps}")
        last_weight = weight
    return " ".join(parts)
