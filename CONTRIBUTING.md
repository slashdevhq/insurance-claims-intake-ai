# Suggest a change

Corrections are welcome, especially made-up messages or replies that the word rules get wrong.

## What we need

Open an issue with:

1. The sentence, rule, or file that needs a fix
2. What it should say or do
3. For any legal or regulatory point, a link to an **official** government or regulator page

**Never post real claims, policy numbers, names, phone numbers, medical details, or photos in an issue.** Use made-up examples with `DEMO-` IDs, `example.com` emails, and `555-01xx` phone numbers.

## Changing the code

1. Keep it free of third-party dependencies: Python 3.10+ standard library only.
2. Keep the tool offline and read-only on user files. Never add code that edits user inputs or sends emails automatically.
3. Add a test that fails without your fix, with expected counts worked out by hand in a comment.
4. If you change a word rule, the texts in `data/new_texts.csv` and `data/plain_texts.csv` are no longer new. Write fresh ones and publish the new result, even if it's worse.
5. Run the tests and the deliberate breaks before you open a pull request:

```bash
python3 -m unittest discover -s intake
python3 intake/break_it.py
```
