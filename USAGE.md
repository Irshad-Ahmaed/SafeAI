# Running the policy checker

Use Python 3.10 or newer. The checker uses the standard library.

```sh
python cli.py examples/policy.txt examples/mixed.txt
```

This prints two verdicts for the mixed answer. The return window is supported, with the original policy sentence as evidence. The free shipping claim is unsupported. Pass your own UTF-8 text files in the same order, with the policy first and the answer second.

Run the test suite with `python -m unittest -v`. The tests run the three examples and cover changes to amounts, units, negation, and eligibility. They also exercise compound sentences, conflicting policy lines, and restrictions that appear after abbreviations, in lists, or under headings.

## How it works

`check(reference, answer)` in `checker.py` returns an ordered list of verdicts with the original claim text and an evidence excerpt for each match. It splits plain text into sentences, bullets, and some independent clauses. It treats recognized follow-up restrictions, nested bullets, and scoped headings as part of their surrounding rule. Comparisons ignore capitalization in prose, whitespace differences, and a final period. Data quantities retain the case of bit and byte symbols, so 8 MB and 8 Mb produce different matches. When two policy statements differ only by a recognized explicit `not`, the checker withholds support for both. `unsupported` means the rules could not establish support in the supplied policy.

The CLI handles file reading and errors. The claim parser keeps each assertion with its original passage. The checker indexes those passages and decides which excerpt, if any, supports each answer claim.

## What I would improve

I would evaluate a semantic matcher for paraphrases. For example, “You have 30 days after delivery to send back unopened items” is supported by the example policy, but this checker flags it because the wording differs. I would measure that improvement alongside cases where an answer subtly changes a restriction. The splitter uses a small set of cues for abbreviations and scope. It can still miss unfamiliar or distant exceptions and conflicts phrased in different words. Keeping ambiguous groups intact can also hide which clause gave rise to a verdict.
