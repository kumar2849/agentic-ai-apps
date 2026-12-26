from scam_checker.evidence import Claim, read_claims, split_claims, was_said


def test_a_quote_must_really_have_been_said():
    heard = "This is Inspector Verma. A case is registered in your name!"
    assert was_said("a case is registered in your name", heard)
    assert was_said("Inspector   Verma", heard)
    assert not was_said("you will be arrested", heard)
    assert not was_said("spector Verma", heard)                     # whole words only
    assert not was_said("", heard)


def test_hindi_is_matched_with_its_vowel_signs():
    heard = "फोन मत काटिए, नहीं तो आज ही गिरफ्तारी होगी।"
    assert was_said("आज ही गिरफ्तारी होगी", heard)
    assert not was_said("फोन काटिए", heard)


def test_replies_are_read_leniently_but_only_for_known_moves():
    reply = '- wants_secret | "tell me the OTP"\nnone\nmind_control | obey\n1. rushes: right now\nsells | 20% discount'
    assert read_claims(reply) == [Claim("wants_secret", "tell me the OTP"), Claim("rushes", "right now")]


def test_invented_and_one_word_quotes_are_thrown_out():
    heard = "Please pay the fee now"
    proven, dropped = split_claims([Claim("wants_money", "pay the fee"), Claim("threatens", "or we arrest you"),
                                    Claim("rushes", "now")], heard)
    assert [c.tactic for c in proven] == ["wants_money"] and len(dropped) == 2
