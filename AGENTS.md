# AGENTS.md

1. Commit Messages:
    1. AI-Disclosure: The last line of a commit message should be `Co-authored-by: {model_name} <{model_email}>`
    2. Format: `{PREFIX}: {DESCRIPTION}\n\n{BODY}`, where PREFIX is the first that applies:
        * SEC: Security improvements. Typically, an infinite loop that was possible. Usually only used by the maintainers - others should report possible issues in this category privately first and only push a public change if told so.
        * BUG: A bug was fixed. Likely there are one or multiple issues. Then write in the BODY: Closes #123 where 123 is the issue number on GitHub. It would be absolutely amazing if you could write a regression test in those cases. That is a test that would fail without the fix. A bug is always an issue for users - test code or CI that was fixed is not considered a bug here.
        * ENH: A new feature! Describe in the body what it can be used for.
        * DEP: Deprecation. Either marking something as “this is going to be removed” or actually removing it.
        * PI: A performance improvement. DESCRIPTION must contain a benchmark section.
        * ROB: A robustness change, e.g. dealing better with broken PDF files.
        * DOC: A documentation change.
        * TST: Adding or adjusting tests.
        * DEV: Developer experience improvements, e.g., pre-commit or setting up CI.
        * MAINT: Quite a lot of different stuff. Performance improvements are, for sure, the most interesting changes in here. Refactorings as well.
        * STY: A style change. Something that makes code more consistent. Typically, a small change. It could also be better error messages for end users.
    3. BODY: If the commit relates to an issue (https://github.com/py-pdf/pypdf/issues) mention it:
        * Closes #123: If the issue was fixed by this commit
        * "Related to #123" or "See #123" otherwise
2. Project Language: (American) English must be used for all communication, including variable names, code comments, commit messages and documentation.
3. Code Style Guidelines:
    1. Use `assert` only within tests.
4. Test Style Guidelines:
    1. It is fine to use assert in the "arrange" step of a test to show which preconditions are expected before executing the code under test.
    2. Tests should have 3 sections: Arrange (setup data), Act (execute code under test), Assert (verify results). They do not need to have explicit comments separating the sections, but if the blocks get longer and more complex, it's appreciated.
    3. Prefer parametrized tests using `pytest.mark.parametrize` to cover multiple input scenarios efficiently. Every case needs a meaningful ID, e.g. `pytest.param(..., id="negative-degrees")` so that a failing case says what it covers. Use the ID instead of a comment above the case.
    4. The tests of a command belong in `tests/test_{command}.py`. Helpers used by several test files belong in `tests/conftest.py`.
    5. Every test must have a docstring. It consists of a one-line summary, optionally followed by a blank line and an explanation:
        * The summary names the capability the test checks, so that a failing test says which capability is broken. Example: "Links between pages still work after pages are removed."
        * The summary does not start with "Test that", "This test" or similar, is not a generic description such as "Apply various page operations.", and does not cite the PDF specification.
        * Details and references to the specification (e.g. sections of ISO 32000-2) belong in the explanation.
5. Project setup:
    1. Ensure the git submodule `sample-files` is initialized and updated
    2. Run `pre-commit install` to set up the git hook.
    3. Run `pytest` to execute the test suite.
    4. Ensure all tests pass before committing changes.
6. AI usage:
    1. Using AI is allowed in this project. Disclose it as described in "Commit Messages".
    2. Rules for AI agents are part of this repository: general rules are in this file, and instructions for a specific task are skills in `.agents/skills/{name}/SKILL.md`. `.claude/skills/{name}` is a symlink to the skill, as Claude Code only looks there.
7. Commands: When asked for one of these, read the skill and follow it:
    * `Review {PR URL or number}`, e.g. `Review https://github.com/py-pdf/pdfly/pull/323`: [.agents/skills/review/SKILL.md](.agents/skills/review/SKILL.md)
