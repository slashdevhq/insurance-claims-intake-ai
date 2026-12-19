[Back to the guide](../README.md)

# What AI may do and what a person must do in claims intake

**General information, not insurance or legal advice. Rules on licensing, claims, privacy and AI differ by state and country. Have your compliance team or counsel review your setup before you go live. Last checked: December 19, 2026.**

---

## Who does what

Keep a clear line between **taking in facts** and **deciding a claim**. Who needs a license differs by place. As one example, Florida defines an independent adjuster as a licensed person who, for an insurer, determines the amount of a claim, loss or damage payable, or undertakes to settle it ([s. 626.855](http://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0600-0699/0626/Sections/0626.855.html)). Check your own state or country before you decide who does what.

The table is our advice on how to divide the work. It isn't a statement of law.

| Task | AI intake | A person, licensed where your rules require it |
|---|---|---|
| **Read incoming emails and forms** | Pulls out stated facts (policy number, date, place, summary, contacts, injuries, photos mentioned) with exact source quotes | Reviews the extracted summary next to the full original message |
| **Flag missing or conflicting details** | Lists blank fields, conflicting dates or policy numbers, missing attachments and unclear dates like `03/04` | Decides which follow-up questions to ask the customer |
| **Route urgent and sensitive messages** | Moves messages up when it recognizes an injury, danger, a child, a lawyer, a regulator, a complaint, a deadline or a request for a person. Never moves one down | Reads **every** message, because many urgent ones aren't recognized |
| **Spot possible duplicates** | Suggests a claim or message with the same policy number, or one where at least two of policy number, date, place and email match and the date and place don't differ. Says what differs and what can't be compared | Checks both records and decides whether to link or keep them separate |
| **Write an acknowledgement draft** | Prepares a plain receipt draft that asks for missing or unclear facts | Reads, edits if needed, approves, and sends the reply |
| **Decide coverage or exclusions** | **Never.** Must not state or hint that a loss is covered, denied, excluded, or eligible | Reviews the policy and the facts, then makes and records the decision |
| **Estimate payouts or value a loss** | **Never.** Must not quote dollar values, repair estimates, deductibles, or likely payouts | Looks at the evidence and the policy, and sets the value |
| **Assign fault or liability** | **Never.** Must not blame the customer, another driver, a contractor, or any third party | Looks into it under the law and policy that apply |
| **Score people for fraud** | **Never.** Must not assign fraud scores, suspicion ratings, or red-flag labels | Writes down the facts behind a concern and follows your own process |
| **Handle medical, legal, or regulator messages** | **Never.** It only passes them to a person | Answers within the time limits that apply to you |

### Why "almost a decision" is still a problem

A reply doesn't have to say "claim denied" to cause trouble. "That's usually wear and tear", "it sounds like the other driver caused this" and "you're all set" all read like an answer. A customer may act on them, for example by paying for a repair. Treat a hint like a decision, and keep it out of first replies.

A word list won't do this for you. In our deliberately hard test, 15 of 20 risky replies got past ours. Fixed text and a person who reads every word are the real protection.

---

## Questions to ask an AI intake vendor

Before buying or piloting an intake tool, ask every vendor these twelve questions in writing.

1. **Does every extracted field point to the exact words it came from?**
   Look for verbatim quotes tied to the original message. Watch out for tools that rewrite facts without showing the exact source text.
2. **What happens when a detail is missing or unclear, such as `03/04/2026`?**
   Look for `"not stated"` or `"unclear"` with a question for the customer. Watch out for tools that silently pick US or European date order or fill in blanks from memory.
3. **How do you stop outgoing text from saying or hinting coverage, denial, payout, value, or blame?**
   Look for a separate check on outgoing text, clear limits on what that check can catch, and a requirement that a person reads every reply. Watch out for vendors who claim their prompt alone guarantees safe replies.
4. **If a person approves a draft and something changes afterwards, is the approval cancelled?**
   Look for approval tied to the exact recipient, subject, and body, automatically cleared on any edit. Watch out for systems where a background step can rewrite text after approval.
5. **Do you produce any fraud score, suspicion rating, or customer risk label?**
   Look for a clear "no" in intake, plus technical controls that keep unapproved scoring fields out of the handover. Watch out for hidden "triage risk scores" bundled into intake.
6. **How do you handle injuries, safety hazards, minors, lawyers, regulators, complaints, deadlines, and requests for a human?**
   Ask for the number missed on messages the vendor had never seen, not a promise. Look for labels that never say a message can wait. Watch out for tools that only check the first message.
7. **What happens when two messages arrive about the same loss?**
   Look for a possible-duplicate suggestion that keeps both messages separate until a person reviews them. Watch out for auto-merging, which can hide new injuries or merge two separate losses on the same policy.
8. **How do you defend against hidden instructions inside a customer email (prompt injection)?**
   Look for strict separation between untrusted message text and system rules, plus tests where an email tries to force approval or lower priority. Watch out for demos that only test polite, well-formatted emails.
9. **Can we test your reader on 100 of our own already-completed claims and count right, wrong, missed, and made up per field?**
   Look for field-by-field scoring that separates made-up details from missed ones. Watch out for a single blended accuracy percentage.
10. **What happens when a file has an unexpected column, a bad row, or a partial failure?**
    Look for strict reading that stops on unrecognized important columns, keeps what it already found, and names every skipped item. Watch out for silent skips or "0 issues found" on partial runs.
11. **Do you keep or train models on our policyholders' claim messages, medical details, or photos?**
    Look for a written promise not to train on it, and clear limits on what is kept, where and for how long. The [NAIC model bulletin on AI](https://content.naic.org/sites/default/files/2023-12-4%252520Model%252520Bulletin_Adopted_0.pdf) says an insurer's AI program should cover checks on vendors and, where appropriate and available, contract terms for audit rights and for help with regulators' questions. Check [whether your state has adopted it](https://content.naic.org/sites/default/files/legal-adoption-map-ai-model-bulletin.pdf).
12. **Can we export every original message, extracted handover, edit, approval, and rejection in a plain format we control?**
    Look for complete audit logs you can hand to a regulator or internal auditor without relying on the vendor's interface.

---

## Launch checklist

Roll out intake AI in four stages. Do not skip a stage.

### Stage 1: Before any live data

- [ ] Written legal and compliance sign-off on what AI may read, what it may draft, and which lines of business are in scope for your state or country.
- [ ] Written list of escalation triggers (injuries, danger, minors, lawyers, regulators, complaints, deadlines, human requests) and the exact human queue and response target for each.
- [ ] Written rule that intake produces zero fraud scores, coverage hints, payout estimates, or fault statements.
- [ ] Privacy and security review completed for any model host, including zero training on claim data, access controls, and retention schedule.

### Stage 2: Shadow test on historical claims (no customer contact)

- [ ] Pull 100 to 200 past claims that experienced adjusters already completed (spanning auto, property, emails, web forms, and messy follow-ups).
- [ ] Run the reader offline and score every field as **right**, **both blank**, **wrong**, **missed**, or **made up** (using a tool like `intake/compare.py`).
- [ ] Review every single **made-up** detail first. Decide beforehand how many made-up policy numbers, dates and injury statements would stop the project.
- [ ] Test hard cases: ambiguous dates (`03/04`), contradictory form vs body injury notes, hidden instructions in an email, follow-up messages from repair shops or attorneys, and two separate losses on one policy.
- [ ] Write down how many urgent messages weren't recognized. Plan for them, and don't expect the number to be zero.
- [ ] Confirm that a wrong answer from the reader can't move an urgent message down.

### Stage 3: Assisted drafts with mandatory human review

- [ ] Start with one low-complexity line or one team, keeping every original message visible next to the extracted fields and quotes.
- [ ] Require a named person to review, approve, and click send on every customer reply. Confirm any edit after approval cancels approval.
- [ ] Keep possible duplicates as suggestions only; a person decides whether to link records.
- [ ] Track how often staff fix extracted fields, reject draft wording, or catch a phrase the wording check missed.

### Stage 4: Ongoing checks after launch

- [ ] Re-run the comparison test on a fresh sample of human-completed claims every month and after any prompt, rule, or model change.
- [ ] Review every blocked outgoing draft and every missed wording case to tighten rules and staff guidance.
- [ ] Check every week that all messages were read by a person on the day they arrived, including the ones without an urgent label.
- [ ] Check that replies went out within the time limits that apply to you. A draft that waits isn't an answer.
- [ ] Keep an off switch that sends all emails and forms straight back to your team if the tool fails.

---

*General information, not insurance or legal advice. Rules differ by state and country.*
