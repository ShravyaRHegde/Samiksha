"""Parse a claim into (amount, period, direction, condition) using a closed vocabulary.

Any word or number the parser cannot account for makes the claim unparsed, and an
unparsed claim is never supported. Coverage is deliberately narrow.
"""
import re
from dataclasses import dataclass, field

# tag -> English, Hinglish, Hindi and Tamil forms. Longest form wins.
_LEXICON = {
    "KISAN": "pm-kisan|pm kisan|pradhan mantri kisan samman nidhi|पीएम-किसान|பிஎம்-கிசான்",
    "JAY": "ab pm-jay|pm-jay|pmjay|ayushman bharat pm-jay|ayushman bharat|आयुष्मान भारत",
    "P4M": "every four months|every 4 months|हर चार महीने|har char mahine",
    "YEAR": "per year|a year|every year|each year|per annum|annually|annual|yearly|प्रति वर्ष|हर साल|सालाना|"
            "वार्षिक|har saal|saalana|ஆண்டுக்கு|ஆண்டுதோறும்",
    "MONTH": "per month|a month|every month|monthly|हर महीने|प्रति माह|मासिक|har mahine|mahine|மாதம்|மாதந்தோறும்",
    "GIVE": "gives|give|pays|pay|provides|provide|transfers|transfer|sends|send|देता|देती|देते|deta|deti|dete",
    "TAKE": "collects|collect|charges|charge|deducts|takes",
    "GET": "receives|receive|received|gets|get|मिलते|मिलता|मिलती|milte|milta|milti|கிடைக்கும்",
    "PAID": "paid|transferred|sent",
    "TO": "to", "BY": "by", "FROM": "from|से|se",
    "DAT": "को|ko",
    "INSTALLMENT": "installments|installment|instalments|instalment",
    "THREE": "three|तीन",
    "BENEFIT": "benefit|benefits|income support|support|amount|health cover|cover|coverage",
    "FARMER": "farmers|farmer|किसान|kisan|விவசாய|விவசாயி",
    "FAMILY": "families|family|परिवारों|परिवार|parivaron|parivar|குடும்பங்கள்",
    "FARMER DAT": "விவசாயிகளுக்கு",
    "FAMILY DAT": "குடும்பங்களுக்கு",
    "LAND": "landholding|land-holding|land-owning",
    "MEN": "men", "WOMEN": "women",
    "SENIOR": "senior citizens|senior citizen|seniors|वरिष्ठ नागरिक",
    "CITIZEN": "citizens|citizen|people|persons",
    "AGED": "aged|age",
    "ABOVE": "and above|years and above|or older|plus|से अधिक|से ऊपर|se upar",
    "ELIGIBLE": "eligible|qualify|qualifies|पात्र",
    "NOT": "not|नहीं|nahi",
    "EXCLUDED": "excluded",
    "NOINCOME": "no income limit|irrespective of income|regardless of income",
    "ALL": "all|every",
    "DOCTOR": "doctors|doctor", "ENGINEER": "engineers|engineer", "LAWYER": "lawyers|lawyer",
    "NRI": "nris|nri", "TAXPAYER": "income tax payers|income tax payer|income taxpayers",
}
_FILLER = set(
    "the a an of is are be it this that under through in for and each equal scheme yojana per can must there "
    "me mein ke tahat hai hain saal years rupees rupaye के तहत में है हैं योजना साल திட்டத்தில்".split()
)
_FORMS = {form: tag for tag, forms in _LEXICON.items() for form in forms.split("|")}
_FORM_RE = re.compile(
    r"(?<![\w\u0900-\u0bff])(?:" + "|".join(map(re.escape, sorted(_FORMS, key=len, reverse=True)))
    + r")(?![\w\u0900-\u0bff])"
)
_BENEFICIARY = {"FARMER", "FAMILY", "SENIOR", "CITIZEN"}
EXCLUDED_GROUPS = {"DOCTOR", "ENGINEER", "LAWYER", "NRI", "TAXPAYER"}


@dataclass
class Frame:
    scheme: str | None = None
    amounts: list = field(default_factory=list)  # (value, period or None, is_installment)
    direction: str = "unstated"  # outbound | reversed | unclear | unstated
    tags: set = field(default_factory=set)
    age: int | None = None
    parsed: bool = False


def _tokens(text: str) -> list:
    low = text.lower().replace("instalment", "installment")
    low = re.sub(r"(?<=\d),(?=\d)", "", low)
    low = re.sub(r"(\d+(?:\.\d+)?)\s*lakh", lambda m: str(int(float(m[1]) * 100000)), low)
    low = re.sub(r"(\d+)\s*\+", r"\1 plus", low)
    low = re.sub(r"₹|\brs\.?(?=\s*\d)|\binr\b", " rupees ", low)
    low = _FORM_RE.sub(lambda m: " " + " ".join("§" + t for t in _FORMS[m[0]].split()) + " ", low)
    return [t for t in re.split(r"[\s.,;:!?()\"'।]+", low) if t]


def parse(text: str) -> Frame:
    frame = Frame()
    tags, numbers, unknown = [], {}, False
    for token in _tokens(text):
        if token.startswith("§"):
            tags.append(token[1:])
        elif token.isdigit():
            numbers[len(tags)] = int(token)
            tags.append("NUM")
        elif token not in _FILLER:
            unknown = True
    frame.tags = set(tags)
    schemes = frame.tags & {"KISAN", "JAY"}
    frame.scheme = schemes.pop() if len(schemes) == 1 else None

    money = []
    for pos, value in numbers.items():
        near = tags[max(0, pos - 2): pos + 3]
        if value < 120 and ("AGED" in near or "ABOVE" in near):
            unknown |= frame.age is not None
            frame.age = value
        elif value == 3 and "INSTALLMENT" in near:
            frame.tags.add("THREE")
        else:
            money.append(pos)
    taken = set()
    for i, pos in enumerate(money):
        start = money[i - 1] + 1 if i else 0
        end = money[i + 1] if i + 1 < len(money) else len(tags)
        spots = [*range(pos + 1, end), *range(pos - 1, start - 1, -1)]
        spot = next((s for s in spots if tags[s] in ("YEAR", "MONTH", "P4M") and s not in taken), None)
        taken.add(spot)
        installment = "INSTALLMENT" in tags[max(0, pos - 2): pos]
        frame.amounts.append((numbers[pos], tags[spot] if spot is not None else None, installment))

    frame.direction = _direction(tags)
    frame.parsed = not unknown and frame.scheme is not None
    return frame


def _direction(tags: list) -> str:
    people = [i for i, t in enumerate(tags) if t in _BENEFICIARY]
    if any(tags[i] == "FAMILY" and i + 1 < len(tags) and tags[i + 1] == "FARMER" for i in people):
        return "unclear"

    def marked(i: int, marker: str) -> bool:  # marker right before the noun phrase, e.g. "to farmer families"
        j = i
        while j and tags[j - 1] in _BENEFICIARY | {"LAND", "ELIGIBLE", "ALL"}:
            j -= 1
        return bool(j) and tags[j - 1] == marker

    dative = any(t == "DAT" and i and tags[i - 1] in _BENEFICIARY for i, t in enumerate(tags))
    if "TAKE" in tags or any(marked(i, "BY") for i in people):
        return "reversed"
    if any(tags[i] == "TO" and tags[i + 1] in ("KISAN", "JAY") for i in range(len(tags) - 1)):
        return "reversed"
    for verb in ("GIVE", "GET", "PAID"):
        if verb not in tags:
            continue
        v = tags.index(verb)
        before = any(i < v and not marked(i, "TO") for i in people)
        to_people = any(marked(i, "TO") for i in people)
        if verb == "GIVE":
            if before and not dative:
                return "reversed"
            if dative or to_people or (people and set(tags[:v]) & {"KISAN", "JAY"}):
                return "outbound"
        elif verb == "GET":
            if dative or before:
                return "outbound"
            if set(tags[:v]) & {"KISAN", "JAY"} and not people:
                return "reversed"
        elif before or to_people or "BENEFIT" in tags:
            return "outbound"
        return "unclear"
    return "outbound" if "BENEFIT" in tags or "INSTALLMENT" in tags else "unstated"
