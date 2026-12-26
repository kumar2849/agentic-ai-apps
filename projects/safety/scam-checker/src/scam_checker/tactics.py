"""The nine moves scam calls are built from, and the plain rules that turn them into a verdict.

One move alone proves little: a real bank says "your card is blocked", a real driver asks for a delivery code. A scam
is a combination, so the rules look for combinations. They are code, not a model: the same moves always give the same
verdict, and every line can be read and argued with.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import IntEnum


@dataclass(frozen=True)
class Tactic:
    id: str
    label: str          # what the person is shown
    definition: str     # what the model is told to look for


TACTICS = {t.id: t for t in (
    Tactic("official", "claims to be an official",
           "the caller says they are police, CBI, customs, a court, a government or tax office, a telecom authority, "
           "or a bank's or company's security, KYC or support team"),
    Tactic("accuses", "says you are in trouble",
           "says the listener, or their ID, SIM, account or parcel, is linked to a crime, a police case or illegal or "
           "suspicious activity, or that their computer has a virus or was hacked"),
    Tactic("threatens", "threatens you with a loss",
           "threatens arrest, a police visit, or that an account, card, SIM, power supply, pension, benefit or prize "
           "will be blocked, cut or cancelled"),
    Tactic("isolates", "keeps you away from help",
           "tells the listener to keep it secret, not to talk to family, bank or police, not to hang up, or to stay on "
           "camera"),
    Tactic("rushes", "gives you no time to think",
           "demands action right now, within minutes or hours, or today, and leaves no time to check"),
    Tactic("wants_money", "wants money sent to them",
           "asks the listener to send money to an account, number, link, person or gift card that the caller gives, or "
           "to pay a fee, deposit or tax before receiving something. NOT the price of something for sale, and NOT "
           "paying in one's own bank app, at a branch, at a counter or with a receipt"),
    Tactic("wants_secret", "wants a secret code or number",
           "asks the listener to tell or type an OTP, PIN, password, CVV, full card or bank account number, or a "
           "national ID number such as Aadhaar or a social security number. NOT a delivery or taxi code given to a "
           "driver who is there, and NOT a warning to keep codes secret"),
    Tactic("wants_control", "wants control of your device",
           "asks the listener to install an app or tool, run a scan or open a system tool on their computer, share the "
           "screen, open a link the caller sends, or forward a message so the caller gains access. NOT a link to an "
           "online meeting"),
    Tactic("you_won", "offers you easy money",
           "tells the listener that money or a gift is waiting for them: a prize, lottery win, gift card, refund owed, "
           "guaranteed investment profit, or high pay for an easy job"),
)}

# Ordinary moves that look like scam moves. A small model skims over "a discount does not count", but it is glad to file
# a discount under its own name. These are thrown away before the rules see anything.
ORDINARY = {
    "sells": "offers something for sale: a price, discount, special deal, free consultation or money-back guarantee",
    "own_channel": "tells the listener to pay, change a password or check in their own app, at a branch, counter or "
                   "office, or by calling the number they already have, or warns them never to share codes",
}

DEMANDS = {"wants_money", "wants_secret", "wants_control"}
FEAR = {"accuses", "threatens"}


class Level(IntEnum):
    OK = 0
    CAREFUL = 1
    SCAM = 2


def judge(found: set[str]) -> tuple[Level, str]:
    """The verdict for the moves seen so far, and the rule that gave it."""
    demand, fear = found & DEMANDS, found & FEAR
    if "isolates" in found and fear:
        return Level.SCAM, "fear plus secrecy: the digital-arrest pattern"
    if demand and fear:
        return Level.SCAM, "a demand backed by fear"
    if demand and "you_won" in found:
        return Level.SCAM, "easy money, but you pay or share first"
    if "you_won" in found and "rushes" in found:
        return Level.SCAM, "easy money that runs out if you stop to think"
    if demand and "isolates" in found:
        return Level.SCAM, "a demand you are told to hide"
    if "official" in found and found & {"wants_secret", "wants_control"}:
        return Level.SCAM, "an official who wants your codes or your device"
    if demand and "rushes" in found:
        return Level.SCAM, "a demand with no time to check"
    if demand:
        return Level.CAREFUL, "asks for money, a secret or access"
    if "isolates" in found:
        return Level.CAREFUL, "keeps you away from help"
    if "you_won" in found:
        return Level.CAREFUL, "easy money from someone you did not contact"
    if "accuses" in found or len(found - {"official"}) >= 2:
        return Level.CAREFUL, "pressure, but no demand yet"
    return Level.OK, "no scam pattern"
