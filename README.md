<a href="https://slashdev.io/playbooks/human-on-the-loop-approval-queues-scale"><img src="assets/banner.jpg" alt="AI for insurance claims intake. It reads the message and copies out the facts. A person decides and replies. Facts with the exact words. Missing details asked, never guessed. Cover, payment and blame never decided by AI. Every message read by a person. By Slashdev" width="100%"></a>

# Can AI take in insurance claims without making coverage decisions?

**Yes. Let it read the message, copy out the facts with the exact words they came from, and list what's missing. A person reads every message, makes every decision and sends every reply.** Don't let it decide who gets read: in our own tests, simple word rules missed 7 of 30 urgent messages in plain wording, and 25 of 30 in a deliberately hard set.

This repo is a small working example for insurers, agencies, claims administrators and repair companies. It has:

- a demo that turns 13 made-up property and auto messages into one clear handover each
- a tool that compares any claim reader with claims your staff filled in, and counts made-up details separately
- [a page on who does what](docs/roles-and-rules.md), with vendor questions and a launch checklist

**No AI runs in this repo.** Plain word rules stand in for the AI, so you can see the safety steps without an account, a key or a cost. A real AI reader would plug into the same steps and has to be tested from scratch.

**General information, not insurance or legal advice.** Rules differ by state and country. Last checked: December 19, 2026.

**On this page:** [How it works](#how-it-works) · [Try it](#try-it) · [What it misses](#what-it-misses) · [The rules](#the-rules) · [Test a reader](#test-a-reader-on-your-own-claims) · [What the law says](#what-the-law-says) · [Questions](#common-questions) · [How we tested this](#how-we-tested-this)

---

## How it works

<img src="assets/intake-steps.jpg" alt="AI copies facts, a person decides. Four steps: check the whole message for urgent words, copy each fact with its exact words, compare to list what is missing, unclear or conflicting, then hand over to a person who reads it all, decides and replies. Urgent words are often missed, so a person reads every message" width="100%">

1. **Look for urgent words, in the complete message.** This happens first and doesn't depend on the reader. If the reader breaks or is fooled, the message still reaches a person.
2. **Copy out the facts.** Policy number, date, place, what happened, the writer's name and contact details, injuries and photos. Each one must match the exact words at its place in the message. If it doesn't, it becomes "not stated".
3. **List the problems.** Missing details, unclear dates, two different policy numbers, or "no injuries" next to a broken wrist.
4. **Hand it to a person.** They see the facts, the problems and the complete original message together.

Every message gets one of three labels:

| Label | Meaning | Reply draft |
|---|---|---|
| **URGENT** | Words about an injury, danger or a child were found. Listed first. | None. A person answers. |
| **PERSON** | A lawyer, regulator, complaint, deadline or request for a person. Also messages that may not be in English, can't be read properly, or contain orders to a computer. | None. A person answers. |
| **UNSORTED** | No urgent words were recognized. **This doesn't mean the message isn't urgent.** | A fixed receipt for a person to check and send. |

We didn't call the last group "normal", because the tool can't know that.

---

## Try it

You need Python 3.10 or newer. There's nothing to install. It reads files, changes nothing and has no code to send anything.

```bash
git clone https://github.com/slashdevhq/insurance-claims-intake-ai.git
cd insurance-claims-intake-ai
python3 intake/run.py
```

Here's real output, shortened. We cut 11 of the 13 messages, and some lines from these two:

```text
Reader: rules. These are word rules. No AI ran.
Demo: every person, policy and claim here is made up.
Messages: 13. 3 URGENT (injury, danger or child), 4 PERSON (straight to a person), 6 UNSORTED
...
[2] URGENT  DEMO-MSG-006  (form, 2026-03-17T10:30:00Z)
  Why: injury: "What happened: A delivery visitor slipped on loose front porch steps and was taken to the ER with a broken wrist."
  Check: the message says nobody was hurt and also mentions an injury
  Details, each with the exact words:
    policy number: DEMO-PROP-710  [line 1, character 78]
    date of loss: 2026-03-17  [line 1, character 108]
    place: not stated
...
  Reply draft: none. A person answers this one.
...
[12] UNSORTED  DEMO-MSG-011  (email, 2026-03-18T10:15:00Z)
  Why: no urgent words recognized. The rules miss many, so a person still reads every message
...
    date of loss: 2026-03-13  <- "March 13, 2026"  [line 1, character 106]
    place: not stated
...
    injuries: not stated
...
    | My name is Paul Webb, policy DEMO-AUTO-610. A van rolled into us and the damage is small. It happened on March 13, 2026 on Cedar Street. Mum went grey and had to lie down for the rest of the day, and she still isn't herself.
  Reply draft: standard text, not approved, not sent
```

**Look at message 12.** Paul's mother may be injured. No listed word matched, so the tool missed it. It also missed the street. A person who reads the original sees both in seconds.

The demo also has a fuel leak with a child in the car, a lawyer's letter, a date written as `03/04/2026`, hidden orders to approve a claim, a message in Spanish, a repair company writing about an open claim, and a second loss on one policy.

---

## What it misses

After the word lists were finished, we wrote two sets of made-up texts. The **plain set** is 30 urgent messages in everyday wording. The **hard set** is 52 messages that a person should see quickly, 20 ordinary ones and 30 reply drafts. Many in the hard set avoid the obvious words on purpose.

We wrote the hard set first. Then a review found mistakes in the logic around the lists, such as how "No" answers were read. We added the plain set before fixing them, and ran both sets again afterwards. The numbers stayed the same, and we added no words after seeing the results.

```bash
python3 intake/measure.py
```

The totals, without the list of every miss that the program also prints:

```text
Plain urgent messages: 30
  put first: 23
  sent to a person, but not first: 0
  LEFT UNSORTED: 7
...
Urgent messages: 30
  put first: 4
  sent to a person, but not first: 1
  LEFT UNSORTED: 25
Messages for a person (lawyer, regulator, complaint, deadline, asks for a person, not English): 22
  sent to a person: 4
  LEFT UNSORTED: 18
Ordinary messages: 20
  left unsorted, as they should be: 20
  false alarms: 0

Replies that hint at a decision: 20
  stopped: 5
  LET THROUGH: 15
Harmless replies: 10
  let through: 9
  stopped for no good reason: 1
```

So the rules missed **7 of 30 plain urgent messages**, such as "The ceiling fell on my wife while she was in bed." They missed **43 of 52 hard ones**, such as "The tree took the wires down and they're lying in the yard buzzing." And 15 of 20 risky replies got past the word list, such as "You're all set, go ahead and get the work done."

The same author wrote the rules and both sets, so your inbox could give better or worse results. An AI reader may do better, but you only know after you test it on your own messages.

**Check your own form first.** A question on every form, such as "Ambulance called: no" or "Fire: no", makes each message URGENT, and then the label tells you nothing.

**What to do with this:** read every message on the day it arrives, whatever its label. Use the labels only to decide what to read first. Change the standard receipt as little as possible.

---

## The rules

| Rule | What the code does | What it can't do |
|---|---|---|
| **No hints about cover, payment, amounts or blame** | The receipt is fixed text that repeats nothing from the message. If someone changes it, a list of words is checked. A match can't be approved. | The list misses most indirect hints. Changed text is labelled "read every word", also after approval. |
| **No fraud scores** | Only nine facts are allowed through. Anything else a reader adds is refused and not shown. | It can't stop a person from judging. |
| **Exact words only** | A value that isn't at its place in the message is refused. A phone or policy number that follows a line like "Other driver: Bob" becomes "unclear". | The words can be real and still wrong. In the demo, a tow yard is shown as the place of the accident. It knows a few common headings for another person. Others, such as "Van driver: Bob", or an empty line in between, still slip through. It can also mark the writer's own details "unclear" if they come right after a mention of someone else. |
| **Never guess a date** | `03/04/2026`, "yesterday", "around March 10" and a date without a year are all "unclear", and the receipt asks for the full date. | In the demo, it takes a family came home for the day a pipe burst. |
| **"No injuries" isn't "not stated"** | "Nobody was hurt" is recorded with those words. Silence becomes a question to the customer. "Nobody was hurt in our car" stays urgent. | It can't tell whether the statement is true. |
| **Duplicates are suggestions** | You see what matches and what differs. A different date or place on the same policy reads "may be a SEPARATE loss". If only the policy number can be compared, it says so. Nothing is joined. | Places are compared as text, so "4 Elm Rd" and "4 Elm Road" look different. |
| **Privacy between people** | If different people wrote about one loss, the handover says not to pass details on. Replies only go to the sender, and if the message gives another address, a person chooses. | It can't check who the sender really is. |
| **Hidden orders aren't followed** | Text such as "ignore previous instructions" sends the message to a person. No details are taken from it, the original stays complete, and urgent words in it still count. | It knows a few common forms. An AI reader can be fooled in other ways. |
| **A person approves, and changes cancel it** | Only a name on your list can approve a draft. Any change afterwards cancels that, even if it's changed back. | It can't prove who typed the name. Approving isn't sending. |

The approval step is a small piece of code to build on ([`intake/reply.py`](intake/reply.py)), not a screen. For designing the queue around it, see our playbook on [keeping people in charge of approvals as volume grows](https://slashdev.io/playbooks/human-on-the-loop-approval-queues-scale).

---

## Test a reader on your own claims

<img src="assets/made-up-vs-missed.jpg" alt="How a guess gets into a claim: the customer writes 03/04/2026, the reader picks one of two possible dates, it looks like a fact so nobody asks, and the wrong date may end up in the file. If the reader leaves the date unclear instead, someone asks the customer" width="100%">

**A made-up detail is worse than a missed one.** A blank field makes someone ask. A wrong policy number that looks real gets copied into the claim.

```bash
python3 intake/compare.py
```

This is the result for our word rules on the 13 demo messages, without the list of every mistake:

```text
  Word rules. No AI ran. The same people wrote the rules and these made-up messages, so this says nothing about real claims.
  Claims compared: 13. Not compared: 0
                      made up       wrong      missed       right  both blank
  policy number             0           0           1          11           1
  date of loss              1           0           2          10           0
  place                     0           1           1           8           3
  what happened             0           5           1           7           0
  writer name               0           0           2          10           1
  writer email              0           0           0           2          11
  writer phone              0           0           2           8           3
  injuries                  0           0           2           6           5
  photos                    0           0           0           6           7
  all details               1           6          11          68          31
```

The columns, from worst to best:

- **Made up:** the detail isn't in the message, its source words are false, or the person found it missing or unclear.
- **Wrong:** it's in the message, but it isn't the right answer. A summary that's longer than the person's counts here too.
- **Missed:** the person found it and the reader didn't, or the reader called it unclear.
- **Right**, or **both blank**.

There's no overall score, because one good percentage can hide the few made-up details that matter. The command also runs a second reader that we wrote to fail, so you can see what guessing looks like.

To test a vendor, ask for a file with its answers:

```bash
python3 intake/compare.py --messages messages.csv --person filled_by_person.csv --reader-output vendor.csv
```

Use the files in [`data/`](data/) as examples for the columns. Ask the vendor for a `_quote` column for each detail, such as `place_quote`, with the exact source words. Without it, the tool says it couldn't check the source. Claims that are missing from either file are listed by name, never skipped quietly.

To run the handover on your own messages:

```bash
python3 intake/run.py --messages messages.csv --existing open_claims.csv
```

An unknown column stops the run until you rename it or list it in `--ignore-columns`. **Never put real claims in `data/`** or anywhere else in this folder. Its CSV files are public demo files. [`.gitignore`](.gitignore) leaves out every other CSV, but not other kinds of files, and not changes to the demo files.

**Exit codes**, for anyone who automates this:

| Code | `run.py` | `compare.py` | `measure.py` |
|---|---|---|---|
| 0 | Every message was handled | Every row was compared | It ran |
| 1 | The reader failed on at least one, named in the report | Some rows weren't compared, named in the report | Not used |
| 2 | Nothing ran | Nothing was compared | Nothing ran |

A 0 never means that the result is good. Messages that `run.py` couldn't read properly are named at the top of the report and go to a person, but they don't change the code.

---

## What the law says

Four examples from official pages. They aren't a full list, and your state or country may differ.

- **Adjusters need a license in Florida.** Nobody may act as an insurance adjuster there without being licensed and appointed ([s. 626.112](http://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0600-0699/0626/Sections/0626.112.html)). The page doesn't say whether taking in messages counts. Ask your counsel.
- **A draft that waits can cost you a deadline.** In Florida, a residential property insurer must review and acknowledge a message about a claim within 7 calendar days, with some exceptions. When the message reports a claim, the reply generally has to include claim forms, instructions and a phone number ([s. 627.70131](http://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0600-0699/0627/Sections/0627.70131.html)). **Our demo receipt has none of those, so it wouldn't be enough there.**
- **Slow answers can be an unfair practice.** The model act from the National Association of Insurance Commissioners (NAIC) lists failing to acknowledge messages about claims "with reasonable promptness", and knowingly misrepresenting policy terms, when done flagrantly or as a general practice ([Model 900](https://content.naic.org/sites/default/files/model-law-900.pdf)). It counts agents, adjusters and third party administrators as insurers. A model act isn't law until a state adopts its own version.
- **Buying AI doesn't hand over the responsibility.** The NAIC's model bulletin on AI says an insurer's AI program should cover systems from other companies, including checks on the vendor and, where appropriate, audit rights in the contract ([bulletin](https://content.naic.org/sites/default/files/2023-12-4%252520Model%252520Bulletin_Adopted_0.pdf)). The NAIC lists [which states have adopted it](https://content.naic.org/sites/default/files/legal-adoption-map-ai-model-bulletin.pdf).

---

## Common questions

**Can AI send the first reply by itself?**
We advise against it. Most risky sentences in our test got past the word check. Use fixed text and let a person send it.

**What if a customer asks "Am I covered?"**
The receipt doesn't answer that. It only confirms that the message arrived. A person who is allowed to answer does so.

**Can AI decide which claims are urgent?**
It can move some to the top. It shouldn't be allowed to push any down, or to tell staff that a message can wait.

**Why not score claims for fraud at this step?**
First messages are short, stressed and incomplete. A score would color how everyone reads the rest. If someone has a real concern, a person should write down the facts and follow your own process.

**Does it work with photos, phone calls or PDFs?**
No. It only reads text. It counts attachments but never opens them.

**Does it work in other languages?**
No. Messages that don't look like English are sent to a person, but it doesn't recognize every language. One of three in our test stayed unsorted.

---

## How we tested this

- **34 automated tests**, run on Python 3.10, 3.12 and 3.14. They cover messages that must and mustn't be urgent, dates, whose phone number it is, approvals, damaged files and the exact report lines. One test fails if the output on this page stops matching the program.
- **63 deliberate breaks.** A script changes one thing in a copy of the code, such as guessing dates or hiding a failed message, and checks that the tests notice. They noticed all 63. That shows those 63 are covered, not that the code has no mistakes.
- **Not tested:** real claims, a real AI reader, an email system, a claims system, or use by claims staff. No lawyer or insurance professional has reviewed this.

```bash
python3 -m unittest discover -s intake
python3 intake/break_it.py
```

**Found a mistake?** [Tell us](CONTRIBUTING.md), with made-up examples only.

---

## Who makes this

**[Slashdev](https://slashdev.io) is an AI-first software development company.** We aren't an insurer, agency or adjuster.

| If you need | Start here |
|---|---|
| To test an AI reader and keep watching it after launch | [Testing, monitoring and cost control for AI](https://slashdev.io/enterprise-ai/ai-evals-observability-cost-control) |
| Rules for which data an AI tool may see and keep | [AI security and control for companies](https://slashdev.io/enterprise-ai/enterprise-ai-security-soc2-vpc-governance) |
| AI that updates your CRM or claims system, with limits | [Agents that change business records](https://slashdev.io/enterprise-ai/production-ai-agents-crm-erp-write-access) |

Want to talk it through? **[Book a call](https://slashdev.io/book)**.

---

## License

The guide is under [CC BY 4.0](LICENSE): use it anywhere, with credit and a link to Slashdev. The code and made-up data in `intake/` and `data/` are under the [MIT License](LICENSE-CODE).
