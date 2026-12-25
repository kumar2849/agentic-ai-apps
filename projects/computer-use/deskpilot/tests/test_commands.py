import pytest

from deskpilot.commands import Command, CommandError, is_command_line, parse, stream_lines


@pytest.mark.parametrize("line, expected", [
    ("click 12", Command("click", target=12)),
    ("double_click 3", Command("double_click", target=3)),
    ("right_click 4", Command("right_click", target=4)),
    ("click_xy 640 380", Command("click_xy", x=640, y=380)),
    ('type 7 "hello world"', Command("type", target=7, text="hello world")),
    ('type "no target"', Command("type", text="no target")),
    ("key Ctrl+L", Command("key", text="ctrl+l")),
    ("scroll down", Command("scroll", text="down", amount=3.0)),
    ("scroll up 50", Command("scroll", text="up", amount=20.0)),
    ("wait 0.01", Command("wait", amount=0.1)),
    ('open "notepad"', Command("open", text="notepad")),
    ('ask "Which file?"', Command("ask", text="Which file?")),
    ('done "Saved it"', Command("done", text="Saved it")),
    ("- click 2", Command("click", target=2)),
])
def test_parse_valid(line, expected):
    assert parse(line) == expected


@pytest.mark.parametrize("line, fragment", [
    ("", "empty"),
    ("tap 3", "unknown command"),
    ("click", "one element id"),
    ("click save", "whole number"),
    ('type 7 "unclosed', "unbalanced"),
    ("key ctrl l", "one combo"),
    ("scroll sideways", "up or down"),
    ("wait soon", "seconds"),
    ("open notepad now", "one quoted string"),
])
def test_parse_errors_explain_themselves(line, fragment):
    with pytest.raises(CommandError, match=fragment):
        parse(line)


def test_long_text_is_refused():
    with pytest.raises(CommandError, match="longer"):
        parse('type "' + "a" * 2001 + '"')


def test_terminal_commands():
    assert parse('done "x"').terminal and parse('ask "y"').terminal and not parse("click 1").terminal


def test_is_command_line_filters_prose():
    assert is_command_line("click 3") and is_command_line("- key enter")
    assert not is_command_line("Sure, here is the plan:") and not is_command_line("```")


def test_looks_like_command_catches_attempts_but_not_prose():
    from deskpilot.commands import looks_like_command

    assert looks_like_command("tap 3") and looks_like_command('press "enter"') and looks_like_command("click 2")
    assert not looks_like_command("Sure! Here is my plan:") and not looks_like_command("I will click Save now.")


def test_stream_lines_joins_chunks_and_yields_each_line_on_its_newline():
    chunks = ["cli", "ck 1\nty", 'pe "a', '"\n\n', "key enter"]
    assert list(stream_lines(chunks)) == ["click 1", 'type "a"', "key enter"]


def test_stream_lines_is_lazy():
    seen = []

    def chunks():
        for c in ["click 1\n", "click 2\n"]:
            seen.append(c)
            yield c

    it = stream_lines(chunks())
    assert next(it) == "click 1" and seen == ["click 1\n"]     # the first line is out before the second arrives
