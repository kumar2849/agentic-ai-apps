# Build Repo Check yourself

For anyone who can read basic Python. You need Python 3.10 or newer, and nothing else: no model and no key. Take a
weekend, or one step an evening.

```text
step  module        you will understand
1     facts.py      why the check works on saved facts, not on live pages
2     github.py     what GitHub tells anyone who asks, and how to keep a token safe
3     pages.py      how to read a hostile page without running it
4     signs.py      a warning sign that carries its own proof
5     rules.py      why one sign is not a verdict
6     cli.py        an answer a person can act on
7     server.py     the same check for coding agents
8     evaluate.py   how to find out whether it works, without fooling yourself
```

## Step 1: Facts first

**Why.** Fake projects get deleted. If your check talks to the internet while it decides, you can never repeat a test.

**Build.** One dataclass with everything the check may use: name, dates, stars, forks, releases, README, the text of the
page it sends you to, and the best-known project with the same name. Add `to_dict` and `from_dict`. Store `taken_at`,
and count the age of the account from that day, not from today.

**Check.** Save a project to JSON, load it, and compare: they must be equal.

## Step 2: Ask GitHub

**Why.** Everything here is public. The API gives it in five requests per project.

**Build.** `parse_name` turns a link or `owner/name` into two names and refuses anything else. `GitHub.facts` asks for
the project, its owner, the README, the releases, and a search by name for the "twin".

Use two web clients. Only the one that talks to `api.github.com` carries your token. The one that reads project pages
must never have it.

**Check.** Replace the network with `httpx.MockTransport` and assert that no request to another host has an
`Authorization` header. See `tests/test_github.py`.

## Step 3: Read the page, do not open it

**Why.** The project page on GitHub looks clean. The trap is one click away, on a free website that belongs to the same
account. A browser would run it. You only want to read it.

**Build.** Follow one link, only to the owner's own `github.io` site, only over https, without redirects, and stop at
1 MB. Take up to three scripts from the same host, because some pages keep their words inside a script. Strip the tags
and keep the words.

Some pages are one long coded block that unlocks itself in the browser. Do not try to unlock it. That it is locked is
already the finding.

**Check.** Feed it a page whose script would write a file if it ran. Assert that you got the words, and no file.

## Step 4: Signs with proof

**Why.** "This looks suspicious" helps nobody. "It has 419 stars and 0 forks" can be checked in ten seconds.

**Build.** Each sign is a small function: facts in, and out comes either nothing or a sentence with its proof.

```python
def stars_no_forks(f: Facts) -> Sign | None:
    if f.stars < STARS_WORTH_FAKING or f.forks:
        return None
    return Sign("stars_no_forks", "many stars, but nobody has ever made a copy to work on",
                f"{f.stars:,} stars, 0 forks")
```

**Check.** For every sign, write one project that has it and one honest project that nearly has it.

## Step 5: Rules, not feelings

**Why.** Every honest project has a sign now and then. New accounts are normal. A small app may have no forks. If one
sign means STOP, people will soon ignore you.

**Build.** Two groups. A *trap* is something the page does to you. A *doubt* is something that is missing. STOP needs a
combination; anything else is CAREFUL. There is no "safe", because you did not read the code.

**Check.** Run all 128 combinations of the seven signs. Assert that adding a sign never makes the answer milder, and
that no single sign gives STOP.

## Step 6: Say what to do

**Why.** A warning without a next step is noise.

**Build.** Print the signs, the proof, and fixed advice written by a person. Return exit code 0, 1 or 2, so a script can
stop an install. Use a different code when the check could not run: "not checked" must never look like "nothing found".

**Check.** `repo-check check langchain-ai/langchain; echo $?` prints 0.

## Step 7: Give it to your agent

**Why.** Coding agents install things for you. They read a README and follow it, and a fake README is written to be
followed.

**Build.** One MCP tool with a description that says *when* to call it: before cloning or installing, not after. Text
copied from the project goes back to the agent only as quoted evidence.

**Check.** Connect with a real MCP client and call it once with a good name and once with nonsense.

## Step 8: Try to prove yourself wrong

**Why.** We found the fakes by searching for "many stars, no forks". So of course a check with that sign finds them.
That is a circle, not a result.

**Build.** Freeze the rules in a commit. Then collect projects you have never looked at, run once, and switch off the
sign you searched with (`--without stars_no_forks`). Compare with something simpler, such as "trust 100 stars".

**Check.** Look at every honest project that got a warning, and write down why. That list is worth more than the score.

## Go further

- Read the install command and list what it would download, still without running it.
- Check a whole `requirements.txt` or `package.json`.
- Follow pages that are not on `github.io`.
- Watch the projects you already use, and warn when one changes its owner.
