"""The whole loop, end to end, with a scripted model and a fake desktop."""
from deskpilot.act.executor import DryRunExecutor
from deskpilot.act.override import NoOverride
from deskpilot.agent import Agent
from deskpilot.brain.model import ModelError, ScriptedModel
from deskpilot.perception import Perceiver
from deskpilot.testing import FakeElements, FakeScreen
from deskpilot.types import Element


def make(replies, executor=None, screen=None, **kw):
    screen = screen or FakeScreen()
    model = ScriptedModel(replies)
    agent = Agent(model, Perceiver(screen, FakeElements(), vision=False), executor or DryRunExecutor(),
                  vision=False, post_action_s=0, settle_s=0.05, **kw)
    return agent, model


def last_prompt(model) -> str:
    return model.calls[-1][1]["content"]


def test_plan_runs_then_done_is_accepted_on_a_fresh_look():
    agent, model = make(["click 1\ntype 3 \"hi\"\nkey ctrl+s", 'done "saved"'])
    result = agent.run("save a note")
    assert result.ok and result.summary == "saved" and result.turns == 2
    assert [s.command for s in result.steps] == ["click 1", 'type 3 "hi"', "key ctrl+s"]
    assert "key ctrl+s  ->  ok" in last_prompt(model)          # the model saw what it did


def test_done_in_the_same_reply_as_actions_is_verified_first():
    agent, model = make(['click 1\ndone "finished"', 'done "finished"'])
    result = agent.run("t")
    assert result.ok and result.turns == 2 and len(model.calls) == 2
    assert "Look at the screen now" in last_prompt(model)


def test_commands_run_while_the_model_is_still_writing():
    executor = DryRunExecutor()
    progress = []

    class Slow(ScriptedModel):
        def stream(self, messages):
            self.calls.append(messages)
            if len(self.calls) > 1:
                yield 'done "ok"'
                return
            yield "click 1\n"
            yield "cli"
            progress.append(len(executor.done))                 # by now the first click already happened
            yield "ck 2\n"

    agent = Agent(Slow([]), Perceiver(FakeScreen(), FakeElements(), vision=False), executor, vision=False,
                  post_action_s=0)
    assert agent.run("t").ok and progress == [1]


def test_stale_element_ids_are_not_used_after_the_screen_changes():
    screen, elements = FakeScreen(), FakeElements()

    class MenuOpens(DryRunExecutor):
        def run(self, cmd, obs):
            screen.bump()                                        # a menu opened and renumbered the list
            elements.elements[1] = Element(2, "MenuItem", "Open recent", 56, 70, 200, 94)
            return super().run(cmd, obs)

    agent = Agent(ScriptedModel(["click 1\nclick 2\nclick 4", 'done "ok"']), Perceiver(screen, elements, vision=False),
                  MenuOpens(), vision=False, post_action_s=0, settle_s=0.05)
    result = agent.run("t")
    assert result.ok and [s.command for s in result.steps] == ["click 1"]


def test_a_changed_screen_keeps_the_plan_when_the_ids_still_mean_the_same():
    screen = FakeScreen()

    class DisplayUpdates(DryRunExecutor):
        def run(self, cmd, obs):
            screen.bump()                                        # a Calculator digit: pixels change, buttons do not
            return super().run(cmd, obs)

    agent, _ = make(["click 1\nclick 2\nclick 4", 'done "ok"'], executor=DisplayUpdates(), screen=screen)
    result = agent.run("t")
    assert result.ok and [s.command for s in result.steps] == ["click 1", "click 2", "click 4"]


def test_pixel_commands_always_replan_after_a_change():
    screen = FakeScreen()

    class Changes(DryRunExecutor):
        def run(self, cmd, obs):
            screen.bump()
            return super().run(cmd, obs)

    agent, _ = make(["click 1\nclick_xy 10 10", 'done "ok"'], executor=Changes(), screen=screen)
    assert [s.command for s in agent.run("t").steps] == ["click 1"]


def test_keys_still_run_after_a_change_because_they_need_no_element():
    screen = FakeScreen()

    class Typing(DryRunExecutor):
        def run(self, cmd, obs):
            screen.bump()
            return super().run(cmd, obs)

    agent, _ = make(['type 3 "hello"\nkey enter', 'done "ok"'], executor=Typing(), screen=screen)
    assert [s.command for s in agent.run("t").steps] == ['type 3 "hello"', "key enter"]


def test_risky_click_asks_and_a_no_is_reported_back():
    asked = []
    agent, model = make(["click 5", 'done "gave up"'], confirm=lambda c, d, o: asked.append(c.raw) or False)
    result = agent.run("clear the list")
    assert asked == ["click 5"] and result.steps[0].verdict == "declined" and not result.steps[0].ok
    assert "declined" in last_prompt(model)


def test_risky_click_runs_when_allowed():
    agent, _ = make(["click 5", 'done "cleared"'], confirm=lambda c, d, o: True)
    assert agent.run("t").steps[0].ok


def test_blocked_command_never_reaches_the_executor():
    executor = DryRunExecutor()
    agent, model = make(['type 6 "hunter2"', 'done "stopped"'], executor=executor)
    agent.run("log in")
    assert executor.done == [] and "blocked" in last_prompt(model)


def test_parse_errors_go_back_to_the_model():
    agent, model = make(["tap 3", 'done "ok"'])
    assert agent.run("t").ok and "unknown command 'tap'" in last_prompt(model)


def test_prose_is_ignored_and_commands_still_run():
    agent, _ = make(["Sure! Here is my plan:\nclick 1\nThat should work.", 'done "ok"'])
    assert [s.command for s in agent.run("t").steps] == ["click 1"]


def test_stuck_after_four_turns_without_progress():
    agent, _ = make(["I cannot see the screen."] * 6)
    result = agent.run("t")
    assert result.status == "stuck" and result.turns == 4


def test_ask_uses_the_answer_and_continues():
    agent, model = make(['ask "Which file?"', 'done "opened"'], ask=lambda q: "notes.txt")
    result = agent.run("open my file")
    assert result.ok and "the user answered: notes.txt" in last_prompt(model)


def test_ask_without_a_listener_ends_the_run():
    agent, _ = make(['ask "Which file?"'])
    result = agent.run("t")
    assert result.status == "asked" and result.summary == "Which file?"


def test_double_escape_stops_the_run():
    override = NoOverride()
    override.stopped.set()
    agent, _ = make(["click 1"], override=override)
    assert agent.run("t").status == "stopped"


def test_max_steps():
    agent, _ = make(["click 1\nclick 1\nclick 1"], max_steps=2)
    result = agent.run("t")
    assert result.status == "max_steps" and len(result.steps) == 2


def test_model_errors_end_the_run_cleanly():
    class Down(ScriptedModel):
        def stream(self, messages):
            raise ModelError("HTTP 503")
            yield ""  # pragma: no cover

    agent = Agent(Down([]), Perceiver(FakeScreen(), FakeElements(), vision=False), DryRunExecutor(), vision=False)
    result = agent.run("t")
    assert result.status == "error" and "503" in result.summary


def test_timings_are_recorded_per_stage():
    agent, _ = make(["click 1", 'done "ok"'])
    agent.run("t")
    assert {"observe", "gate", "act.click", "model.first_line", "model.stream"} <= set(agent.trace.spans)


def test_typing_into_a_button_is_refused_with_the_right_way_to_write_it():
    executor = DryRunExecutor()
    agent, model = make(['type 4 "12"', "click 4", 'done "ok"'], executor=executor)
    result = agent.run("press save")
    assert result.ok
    assert result.steps[0].ok is False and "does not take text" in result.steps[0].note
    assert 'write type "text" with no id' in model.calls[1][1]["content"]
    assert executor.done == ["dry run: click 4 at 1745,1025"]          # the refused type never ran
