# Contributing to Agent Betty

Thank you for helping. Small, clear changes are the easiest to accept.

## Before you start

- For a new idea, open an issue first and say who it helps.
- For a security problem, don't open an issue. Follow [SECURITY.md](SECURITY.md).
- Only made-up names, companies, and amounts go into code, tests, and pictures. Never add a key, a password, or a real person's details.

## Make a change

1. Copy the repository and set it up as the README describes.
2. Fix the cause in one general place. Don't add a rule for one single case.
3. Write page text in plain words that a person who isn't technical understands.
4. Add a test that fails without your change.
5. Run the tests: `python -m pytest`. A test that needs a browser is skipped when none is there.
6. Open a pull request. Say what changed, how you tested it, and what you didn't test.

## Rules that stay

- Betty never pays without a person's approval and PIN.
- A company's records stay encrypted, and the server can't read them.
- Nothing inside a file a person adds is ever run.

Your contribution is shared under the same license as the project. See [LICENSE](LICENSE).
