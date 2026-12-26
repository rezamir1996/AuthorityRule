# AuthorityRule

A signature counts only if the signer is on the list the policy names, in the capacity the
policy requires.

A settlement instruction, a release, a payment authorisation and a board approval all reach
the same place: a person has to decide whether the paper in front of them was signed by
someone the policy trusts, acting in the office the policy requires. The signature block is
one sentence of the document, the list of names is a policy, and today the two are compared
by eye.

So both halves of the policy are arguments of the write call, because they are the policy's
decision and not the document's:

```
check(case_id, text, allowed, capacity)
    allowed   comma separated names the policy authorises, one to eight
    capacity  the capacity those names must be signing in, e.g. managing director
```

One deployment polices a lease a director signs and a settlement a treasurer signs, with no
setup transaction in between.

## What the model does and what code does

The model answers two narrow questions about one numbered document:

1. which sentence holds the signer's name?
2. which sentence states the capacity the signer is signing in?

It never compares a name against the list, never decides whether a person is authorised and
never explains itself. Everything after the reading is contract code:

| step | code | what it does |
|---|---|---|
| 1 | `_units` | numbers the sentences; a document that cannot be numbered in full is refused, never trimmed |
| 2 | `_fold` | canonicalises a sentence to lowercase ascii words, so `Leeman, Jo`, `JO  LEEMAN` and `Jo Leeman.` fold to the same words |
| 3 | `_has_run` | tests whether a name appears as a contiguous run of whole words |
| 4 | `_names_the_signer` | runs that test in both word orders, because a signature block prints the name either way round |
| 5 | `check` | combines the name result with the capacity result into one verdict |

## The finding, in one table

Three comparisons are possible. Only one of them is safe.

| comparison | document | list | result | why |
|---|---|---|---|---|
| substring | `Jo Lee` | `Jo Leeman` | authorised | `jo lee` sits inside `jo leeman`, a false authorisation |
| bag of words | `Jo Silva and Lee Brown` | `Jo Lee` | authorised | two different people merged into one, a false authorisation |
| printed order only | `Leeman, Jo` | `Jo Leeman` | refused | a real, correctly signed block is denied, a false refusal |
| whole word run, both orders | `Leeman, Jo` | `Jo Leeman` | authorised | correct |
| whole word run, both orders | `Jo Lee` | `Jo Leeman` | refused | correct |

A signature block is not a string. It is a name, printed in whatever order the person's
country uses, embedded in a sentence that carries other words. The contract compares whole
words, contiguously, in both orders, and nothing else.

## Verdicts

| verdict | meaning |
|---|---|
| `AUTHORIZED` | exactly one authorised name signs, and the capacity matches |
| `NOT_LISTED` | no authorised name appears in the name sentence |
| `AMBIGUOUS` | more than one authorised name fits the name sentence, so the contract refuses to pick |
| `NO_NAME` | no sentence states a signer's name |
| `NO_CAPACITY` | no sentence states the capacity at all |
| `WRONG_CAPACITY` | a capacity is stated and it is not the one the policy requires |
| `UNUSABLE` | the reading could not be turned into sentence numbers, or a compared sentence carries letters the contract cannot canonicalise |

`is_authorized` is true only for `AUTHORIZED`. It is false for an unknown case and for every
other verdict, so a consumer that reads one boolean cannot certify a signature it could not
place on the policy.

## Why there is no arithmetic here at all

This contract reads no figures. It never parses a number, never divides, never rounds, never
compares two amounts. The only things it compares are words: the printed name and the printed
capacity.

That is a deliberate design choice, because the arithmetic is where an authorisation contract
usually breaks. A document may carry negative amounts, a zero denominator, a percentage of a
negative base, or every sign convention at once, and none of it can reach a verdict here. The
test suite proves it directly: a document stating a revenue of -600 against a cost of -800, a
balance of -25 percent and a divisor of 0 is still `AUTHORIZED` when the right person signs it
in the right capacity, because the amounts were never part of the question.

## What it refuses, on purpose

It compares whole words and never substrings, so a short name is never authorised by a longer
one. It never joins words that are apart, so `Jo` and `Lee` in different places in a sentence
do not make a name. Two matching names are `AMBIGUOUS` rather than a pick. A name or a
capacity carrying letters outside ascii is refused instead of being transliterated into
something that might be a different person. A duplicate entry in the policy list is refused at
write time, since a list that names the same person twice cannot be compared meaningfully.

## Deploy

```
contract file : contracts/authority_rule.py
class name    : AuthorityRule
constructor   : site_label, 3 to 64 characters
```

## Write method

```
check(case_id: str, text: str, allowed: str, capacity: str) -> str
```

`case_id` is 2 to 32 characters of letters, digits, `-`, `_` or `.`, and is written once.
`allowed` is one to eight comma separated names, each two to five whole words. `capacity` is
one to four whole words. `text` is 20 to 4000 characters and 60 sentences at most.

## Read methods

| method | returns |
|---|---|
| `is_authorized(case_id)` | the single boolean a downstream contract should read |
| `verdict_of(case_id)` | one of the seven verdicts, `""` for an unknown case |
| `signer_of(case_id)` | the authorised entry that matched, canonicalised, or `""` |
| `capacity_of(case_id)` | the capacity the policy required for this case |
| `allowed_of(case_id)` | the whole policy list as compared, pipe separated |
| `matched_of(case_id)` | the 1 based position of the matched entry, or `0` |
| `name_text_of(case_id)` | the name sentence exactly as the contract compared it |
| `capacity_text_of(case_id)` | the capacity sentence exactly as the contract compared it |
| `slots_of(case_id)` | `n=2|c=3`, the two sentences the reading named |
| `counts_of(case_id)` | `<entries>,<matches>,<capacity hits>`, so the finding can be re-derived |
| `unit_count_of(case_id)` / `unit_text(case_id, n)` | how many sentences, and one of them |
| `text_of(case_id)` | the document as stored |
| `case_count()` / `config()` / `site_name()` | deployment state |

## Honest limits

The contract compares words, not identities. `Jo Leeman` and `J. Leeman` are different
strings and the second is not authorised, which is the safe direction. A name carrying
letters outside ascii is refused rather than transliterated, so a policy policing a non Latin
script needs a different contract. The capacity must appear as a contiguous phrase, so a
document that states the office as `Director (Managing)` is not a match for
`managing director`. Only one signer is read per case; a document that requires two
signatures needs two cases.

## Why this is deterministic

Two validators can word their reading differently and still agree, because what crosses the
boundary is a canonical signal the contract builds itself, `OK:n=2|c=3`. Disagreement is a
reading that names a different sentence for either slot. The comparison then runs in contract
code over folded ascii words with no model involved, so the same two sentences and the same
policy give the same verdict on every machine.

## Test

```
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python scripts/prepare_test_sdk.py
.venv/bin/pytest tests/direct -q
```

48 direct mode tests: the folder, the whole word run, the two orders, the substring trap, the
separated words trap, every verdict, the ambiguity count, the policy list refusals, the
capacity refusals, the document limits, the figures that cannot change a verdict, and the
validator accepting an agreeing reading and rejecting four kinds of disagreeing one. No
network, no Studio, the GenVM runs in memory.

## License

MIT
