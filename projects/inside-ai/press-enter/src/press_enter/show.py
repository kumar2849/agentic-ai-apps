"""The run as plain data, and the same run as text in the terminal."""
from __future__ import annotations

from dataclasses import dataclass

from .chat import HIDDEN, Choice, Prompt
from .pieces import Pieces


@dataclass
class Run:
    question: str
    model: str
    model_size: int
    layers: int
    vocabulary: int
    yours: list[tuple[str, int]]      # your text in pieces, with their numbers
    total: int                        # all pieces the model read, with the ones the app added
    hidden: str                       # what the app added in front
    looked_at: list[float]            # first answer piece: how its look at your text was shared out
    answer: str
    steps: list[dict]                 # one per answer piece
    finished: bool                    # the model said stop (False: we cut it off)
    first_seconds: float
    later_seconds: float              # average for each piece after the first


def label(pieces: Pieces, number: int) -> str:
    """One piece as a person can read it. Half an emoji has no letter of its own, so it is shown as a box."""
    if number in pieces.special.values():
        return "[stop]" if number in (pieces.special["<|im_end|>"], pieces.special["<|endoftext|>"]) else "[mark]"
    return pieces.raw(number).decode("utf-8", errors="replace").replace("\ufffd", "▯").replace("\n", "↵")


def record(question: str, model_name: str, model, pieces: Pieces, prompt: Prompt, choices: list[Choice]) -> Run:
    numbers = [c.number for c in choices]
    finished = bool(numbers) and label(pieces, numbers[-1]) == "[stop]"
    looks = choices[0].looked_at[prompt.yours]
    later = [c.seconds for c in choices[1:]]
    return Run(
        question=question, model=model_name, model_size=model.size, layers=model.layers,
        vocabulary=len(pieces.names), total=len(prompt.numbers), hidden=HIDDEN,
        yours=[(label(pieces, n), n) for n in prompt.numbers[prompt.yours]],
        looked_at=[float(v) for v in looks / looks.sum()] if len(looks) else [],
        answer=pieces.text(numbers[:-1] if finished else numbers),
        steps=[{"piece": label(pieces, c.number), "share": c.share,
                "options": [(label(pieces, n), s) for n, s in c.options]} for c in choices],
        finished=finished, first_seconds=choices[0].seconds,
        later_seconds=sum(later) / len(later) if later else 0.0)


def percent(share: float) -> str:
    return "<1%" if share < 0.01 else ">99%" if share > 0.99 else f"{share:.0%}"


def unsure(run: Run) -> int:
    """The step where the model was least sure: the most interesting one to look at."""
    return min(range(len(run.steps)), key=lambda i: run.steps[i]["options"][0][1])


def options_text(step: dict) -> list[str]:
    return [f"     {'>' if name == step['piece'] else ' '} {name!r:<16}{percent(share):>5}  {'█' * round(share * 30)}"
            for name, share in step["options"]]


def as_text(run: Run) -> str:
    look = sorted(zip(run.looked_at, (name for name, _ in run.yours), strict=True), reverse=True)[:3]
    hard = run.steps[unsure(run)]
    lines = [
        "", "1  CUT      your text becomes pieces, and every piece has a number",
        "     " + "  ".join(f"{name.strip() or '␣'}={number}" for name, number in run.yours), "",
        "2  WRAP     the app adds words you never see",
        f"     you typed {len(run.yours)} pieces, the model reads {run.total}",
        f"     added in front: “{run.hidden}”", "",
        f"3  READ     {run.layers} layers, {run.model_size / 1e6:.0f} million learned numbers",
        "     in your text, it looked most at: " + ", ".join(f"{name.strip()!r} {percent(s)}" for s, name in look), "",
        f"4  SCORE    every one of {run.vocabulary:,} known pieces gets a chance to be next",
        "     for the first piece of the answer:", *options_text(run.steps[0])]
    if hard is not run.steps[0]:
        before = "".join(s["piece"] for s in run.steps[:unsure(run)])[-40:]
        lines += [f"     where it was least sure, after “…{before}”:", *options_text(hard)]
    lines += [
        "", "5  REPEAT   the chosen piece is added to the text, and steps 3 and 4 run again",
        f"     {len(run.steps)} rounds: {run.first_seconds:.2f} s for the first piece, "
        f"{run.later_seconds * 1000:.0f} ms for each one after",
        "     it ended because " + ("the model chose the [stop] piece" if run.finished else "we cut it off at --limit"),
        ""]
    return "\n".join(lines)
