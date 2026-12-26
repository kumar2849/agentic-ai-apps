"""What to do now. Fixed text, reviewed by people: a model never writes the advice."""
from __future__ import annotations

from .tactics import Level

REPORT = {
    "in": "Report it: call 1930 or go to cybercrime.gov.in. If money has gone, call 1930 at once.",
    "us": "Report it: reportfraud.ftc.gov. If money has gone, call your bank at once.",
    "": "If money has gone, call your bank at once and report it to the police.",
}


def advice(level: Level, tactics: set[str], country: str = "in") -> list[str]:
    if level is Level.OK:
        return []
    if level is Level.CAREFUL:
        return ["Slow down. You can hang up and call back on a number you find yourself."]
    lines = ["Hang up now. A real office will let you call back."]
    if tactics & {"accuses", "threatens", "isolates"} and "official" in tactics:
        lines.append("Police, courts and agencies do not arrest anyone over a phone or video call.")
    if "isolates" in tactics:
        lines.append("Tell someone you trust, right now. Secrecy only helps the caller.")
    if "wants_secret" in tactics:
        lines.append("Never read out an OTP or PIN. Your PIN is for paying, never for receiving money.")
    if "wants_control" in tactics:
        lines.append("Do not install the app or open the link. If you did, go offline and call your bank.")
    if tactics & {"wants_money", "you_won"}:
        lines.append("Send nothing. Call the office, bank or person back on a number you already have.")
    lines.append(REPORT.get(country, REPORT[""]))
    return lines
