# AuthorityRule evidence

Everything below was read back from the deployed contract on GenLayer Studio, not copied from
a local run.

## Deployment

```
contract address : 0xe9BFa1303Ccb5BE7430bBE56F885d1Cf0e914afa
owner            : 0x74b60694EfBBCF6B5F78240Ed61139282b4C17A9
class name       : AuthorityRule
constructor arg  : site_label = settlement
deploy tx        : 0x01f43b6db6f89de2ef06ae9a67d14e6f47669e219d34b7b1ea5835a116360d6e
status           : FINALIZED
```

The calldata decodes to `args -> ["settlement"]`. The contract code stored with the
transaction is 24343 bytes with CRLF line endings, which is the repository file at 23715 bytes
plus one carriage return per line and minus the final newline. Content is the same code the
direct mode tests run against.

## State right after deployment

```
site_name()  -> settlement
config()     -> settlement|0 cases
case_count() -> 0
```

## Three checks, three verdicts

Each check was a separate write transaction from the owner account and each one is FINALIZED.
The first two read the same document against two different capacities; the third reads a
document signed by a different person.

| case | tx | policy list | capacity | verdict | `is_authorized` | signer | counts |
|---|---|---|---|---|---|---|---|
| `a1` | `0x0195bae98bf09261ce2c509f58dba0dd07e56a0315473f0b11506f76f996092e` | `Jo Leeman, Ana Silva` | `managing director` | `AUTHORIZED` | `true` | `jo leeman` | `2,1,1` |
| `a2` | `0x20fc65b5edbf17659d5aca6d9d17f2c13085762a0439fa454c82decd8331898c` | `Jo Leeman, Ana Silva` | `witness` | `WRONG_CAPACITY` | `false` | `jo leeman` | `2,1,0` |
| `a3` | `0x7a1ad9d67114ef301edd25cadbd8ad50e96af343e4f43795c83ebd0033992428` | `Jo Leeman, Ana Silva` | `managing director` | `NOT_LISTED` | `false` | `""` | `2,0,0` |

### `a1`: a surname first signature block is the same person

```
This settlement instruction is issued by Acme Trading Ltd. Signed by Leeman, Jo. The
signatory signs as managing director. The parties accept the terms above.
```

```
verdict_of(a1)        -> AUTHORIZED
is_authorized(a1)     -> True
signer_of(a1)         -> jo leeman
matched_of(a1)        -> 1
name_text_of(a1)      -> signed by leeman jo
slots_of(a1)          -> n=2|c=3
counts_of(a1)         -> 2,1,1
allowed_of(a1)        -> jo leeman|ana silva
capacity_of(a1)       -> managing director
unit_count_of(a1)     -> 4
```

The document prints the surname first. A comparison that only read the printed order would
deny this signature, which is the false refusal the both orders rule exists to prevent. The
counts line reads as two entries in the list, one match, one capacity hit.

### `a2`: the right person, the wrong office

Same document and same policy list, with the required capacity changed to `witness`:

```
verdict_of(a2)         -> WRONG_CAPACITY
is_authorized(a2)      -> False
signer_of(a2)          -> jo leeman
capacity_of(a2)        -> witness
capacity_text_of(a2)   -> the signatory signs as managing director
counts_of(a2)          -> 2,1,0
```

The person is on the list, so the name test passes and the stored signer is `jo leeman`. The
document says the signature is given as managing director and the policy asked for a witness,
so the case fails. The two failures are distinguishable on chain: `NOT_LISTED` names a person
problem, `WRONG_CAPACITY` names an office problem, and `counts_of` shows which test failed.

### `a3`: a name that only looks like the listed name

```
This settlement instruction is issued by Acme Trading Ltd. Signed by Jo Lee. The
signatory signs as managing director. The parties accept the terms above.
```

```
verdict_of(a3)     -> NOT_LISTED
is_authorized(a3)  -> False
signer_of(a3)      -> ""
name_text_of(a3)   -> signed by jo lee
counts_of(a3)      -> 2,0,0
```

The policy authorises `Jo Leeman`. The document is signed by `Jo Lee`. A substring test would
find `jo lee` inside `jo leeman` and authorise this signature. The contract compares whole
words, so it does not.

### Deployment state after the three checks

```
case_count() -> 3
config()     -> settlement|3 cases
```

Each case keeps its own policy list, required capacity, matched signer, both compared
sentences and the counts, so a later reader can re-derive every verdict from the contract
alone.

## Why an arithmetic bug cannot reach a verdict here

The contract reads no figures. It never parses a number, never divides, never rounds and never
compares two amounts; the only values compared are folded words. A document may state negative
amounts, a zero denominator or a percentage of a negative base, and none of it is an input to
this contract.

That is verified rather than asserted. The direct mode test
`test_figures_in_the_document_cannot_change_a_verdict` submits a document stating a revenue of
-600, a cost of -800, a balance of -25 percent and a divisor of 0, and the verdict is still
`AUTHORIZED` when the listed person signs in the required capacity, because the amounts were
never part of the question.

## How to reproduce

Reads, no transaction:

```
python scripts/read_state.py 0xe9BFa1303Ccb5BE7430bBE56F885d1Cf0e914afa verdict_of a2
python scripts/read_state.py 0xe9BFa1303Ccb5BE7430bBE56F885d1Cf0e914afa signer_of a2
python scripts/read_state.py 0xe9BFa1303Ccb5BE7430bBE56F885d1Cf0e914afa capacity_of a2
python scripts/read_state.py 0xe9BFa1303Ccb5BE7430bBE56F885d1Cf0e914afa counts_of a2
python scripts/read_state.py 0xe9BFa1303Ccb5BE7430bBE56F885d1Cf0e914afa name_text_of a3
```

The contract is also readable in the explorer with no script, at
`https://explorer-studio.genlayer.com/address/0xe9BFa1303Ccb5BE7430bBE56F885d1Cf0e914afa`.

Any of the three transactions can be verified independently at
`https://explorer-studio.genlayer.com/tx/<hash>`.

## Deterministic boundary

The model reading is not the compared value. Both leader and validators run the same prompt,
each builds its own canonical signal from what it located, `OK:n=2|c=3`, and only that string
crosses the boundary. A validator that names a different sentence for either slot, or a
reading that should be `UNUSABLE`, rejects.

The comparison never involves a model. `_fold` maps a sentence to lowercase ascii words, and
`_has_run` tests membership as a contiguous run of whole words, forward and reversed. Same two
sentences, same policy list, same verdict, on every machine.

## Local checks on the same files

```
48 passed in 0.99s            pytest tests/direct -q
Lint passed (3 checks)        genvm-lint check contracts/authority_rule.py
No type errors found          genvm-lint typecheck contracts/authority_rule.py
Methods: 17 (16 view, 1 write)
```

Repository files at the time of the run: `contracts/authority_rule.py` 23715 bytes,
`tests/direct/test_authority_rule.py` 19428 bytes, both ASCII only.
