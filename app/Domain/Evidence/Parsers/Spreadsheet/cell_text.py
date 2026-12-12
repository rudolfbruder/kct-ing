"""CellText: what a cell shows in Excel, and its typed value for the JSON.

openpyxl gives the stored value (0.25, a datetime) and the number format ("0%", "dd.mm.yyyy");
Excel shows "25%" and "31.03.2026". The evidence must be quoted as shown, so the shown text is
made here for the common formats. For any other format the plain value is the text, and the
cell keeps its number format so a person can check (`known` is False).

    CellText().shown(0.25, "0%")                         ("25%", True)
    CellText().shown(datetime(2026, 3, 31), "dd.mm.yyyy") ("31.03.2026", True)
    CellText().typed(datetime(2026, 3, 31), "dd.mm.yyyy") "2026-03-31"
"""
from __future__ import annotations

import re
from datetime import date, datetime, time
from typing import Tuple

MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
          "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

# One token of a date format; quoted text and escaped characters are copied as they are.
DATE_TOKEN = re.compile(r'"[^"]*"|\\.|yyyy|yy|mmmm|mmm|mm|m|dddd|ddd|dd|d|hh|h|ss|s|am/pm|a/p|.', re.I)
# A number format: optional text in front, digits (#, 0, thousands comma, decimals), optional %, optional text after.
NUMBER_FORMAT = re.compile(r"^(?P<before>[^#0]*?)(?P<digits>[#,0]*0(?:\.0+)?)(?P<percent>%?)(?P<after>[^#0]*)$")


class CellText:
    def shown(self, value, number_format: str) -> Tuple[str, bool]:
        """The text Excel shows, and whether the format was understood."""
        if value is None:
            return "", True
        if isinstance(value, bool):
            return ("TRUE" if value else "FALSE"), True
        if isinstance(value, str):
            return value, True
        if isinstance(value, (datetime, date, time)):
            return self._date(value, number_format)
        if isinstance(value, (int, float)):
            return self._number(value, number_format)
        return str(value), False

    def typed(self, value, number_format: str):
        """The value for the JSON: numbers and booleans as they are, dates as ISO text."""
        if isinstance(value, datetime):
            if value.time() == time(0) and not _has_time(number_format):
                return value.date().isoformat()
            return value.isoformat()
        if isinstance(value, (date, time)):
            return value.isoformat()
        if isinstance(value, (bool, int, float, str)) or value is None:
            return value
        return str(value)

    # --- Dates and times ---

    def _date(self, value, number_format: str) -> Tuple[str, bool]:
        section = _first_section(number_format)
        if section.lower() in ("general", "") or not re.search(r"[ydhs]", _without_literals(section), re.I):
            return self.typed(value, number_format), section.lower() in ("general", "")

        moment = value if isinstance(value, datetime) else _as_datetime(value)
        tokens = DATE_TOKEN.findall(section)
        twelve_hours = any(token.lower() in ("am/pm", "a/p") for token in tokens)
        pieces = []
        for position, token in enumerate(tokens):
            pieces.append(self._date_token(token, tokens, position, moment, twelve_hours))
        return "".join(pieces), True

    @staticmethod
    def _date_token(token: str, tokens, position: int, moment: datetime, twelve_hours: bool) -> str:
        lower = token.lower()
        if token.startswith('"'):
            return token.strip('"')
        if token.startswith("\\"):
            return token[1:]
        if lower in ("m", "mm") and _is_minutes(tokens, position):
            return f"{moment.minute:02d}" if lower == "mm" else str(moment.minute)
        hour = moment.hour % 12 or 12 if twelve_hours else moment.hour
        parts = {
            "yyyy": f"{moment.year:04d}", "yy": f"{moment.year % 100:02d}",
            "mmmm": MONTHS[moment.month - 1], "mmm": MONTHS[moment.month - 1][:3],
            "mm": f"{moment.month:02d}", "m": str(moment.month),
            "dddd": DAYS[moment.weekday()], "ddd": DAYS[moment.weekday()][:3],
            "dd": f"{moment.day:02d}", "d": str(moment.day),
            "hh": f"{hour:02d}", "h": str(hour), "ss": f"{moment.second:02d}", "s": str(moment.second),
            "am/pm": "AM" if moment.hour < 12 else "PM", "a/p": "A" if moment.hour < 12 else "P",
        }
        return parts.get(lower, token)

    # --- Numbers ---

    def _number(self, value, number_format: str) -> Tuple[str, bool]:
        section = _first_section(number_format)
        if section.lower() in ("general", "", "@"):
            return _general(value), True

        match = NUMBER_FORMAT.match(_clean(section))
        if match is None:
            return _general(value), False

        number = value * 100 if match["percent"] else value
        decimals = len(match["digits"].split(".")[1]) if "." in match["digits"] else 0
        thousands = "," in match["digits"]
        digits = f"{abs(number):,.{decimals}f}" if thousands else f"{abs(number):.{decimals}f}"
        # "00000" shows at least five digits: 3 -> 00003 (ids, account numbers).
        least_digits = match["digits"].split(".")[0].replace(",", "").count("0")
        whole, _, fraction = digits.partition(".")
        if not thousands and len(whole) < least_digits:
            digits = whole.zfill(least_digits) + ("." + fraction if fraction else "")
        sign = "-" if number < 0 and float(digits.replace(",", "")) != 0 else ""
        return f"{sign}{match['before']}{digits}{match['percent']}{match['after']}", True


def _first_section(number_format: str) -> str:
    """The format for positive numbers: the part before the first ";" (outside quotes)."""
    sections = re.split(r';(?=(?:[^"]*"[^"]*")*[^"]*$)', number_format or "General")
    return re.sub(r"\[(?:Red|Black|Blue|Green|Cyan|Magenta|White|Yellow|Color\d+)\]", "", sections[0], flags=re.I)


def _clean(section: str) -> str:
    """Locale and currency codes made plain: [$€-407] -> €, quotes and escapes removed, _x and *x dropped."""
    section = re.sub(r"\[\$([^\]-]*)(?:-[^\]]*)?\]", r"\1", section)
    section = re.sub(r"\[[^\]]*\]", "", section)
    section = re.sub(r"_.|\*.", "", section)
    section = re.sub(r'"([^"]*)"', r"\1", section)
    return section.replace("\\", "")


def _without_literals(section: str) -> str:
    return re.sub(r'"[^"]*"|\\.|\[[^\]]*\]', "", section)


def _has_time(number_format: str) -> bool:
    return bool(re.search(r"[hs]", _without_literals(_first_section(number_format)), re.I))


def _is_minutes(tokens, position: int) -> bool:
    """"m" after an hour or before seconds means minutes, not month."""
    letters = [(i, t.lower()) for i, t in enumerate(tokens) if t.lower() in
               ("h", "hh", "s", "ss", "m", "mm", "d", "dd", "yy", "yyyy", "mmm", "mmmm")]
    index = [i for i, _ in letters].index(position)
    before = letters[index - 1][1] if index > 0 else ""
    after = letters[index + 1][1] if index + 1 < len(letters) else ""
    return before in ("h", "hh") or after in ("s", "ss")


def _general(value) -> str:
    """Excel's "General": whole numbers without decimals, others with up to 10 significant digits."""
    if isinstance(value, float) and value.is_integer() and abs(value) < 1e15:
        return str(int(value))
    if isinstance(value, float):
        return f"{value:.10g}"
    return str(value)


def _as_datetime(value) -> datetime:
    if isinstance(value, time):
        return datetime.combine(date(1899, 12, 31), value)
    return datetime.combine(value, time(0))
