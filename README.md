# SafeAI · Grounded or not

SafeAI checks whether a support team's AI answer is backed by its policy. Give it the policy and the answer as two text files. It prints a verdict for each claim it detects and quotes the policy passage for every supported claim.

## Run it locally

1. Install **Python 3.10 or newer**. Run `python --version` in a terminal to check. If your system uses `python3` (macOS or Linux) or `py -3` (Windows), use that command in place of `python` below. The checker uses the Python standard library and runs offline without an API key.

2. Get the project. With Git installed, run the following commands. You can also download the ZIP from GitHub, extract it, and open a terminal in the folder containing `cli.py`.

   ```sh
   git clone https://github.com/Irshad-Ahmaed/SafeAI.git
   cd SafeAI
   ```

3. Run the mixed example from the project folder.

   ```sh
   python cli.py examples/policy.txt examples/mixed.txt
   ```

   Expected output:

   ```text
   [supported] Unopened items may be returned within 30 days of delivery
     Policy: Unopened items may be returned within 30 days of delivery.
   [unsupported] return shipping is free.
   ```

The example answer makes two promises in one sentence. The policy gives a return window for unopened items. It says nothing about who pays for shipping.

## Check your own answer

Save the policy as `my-policy.txt` and the answer as `my-answer.txt`. Use nonempty UTF-8 plain text files. Pass the policy first and the answer second. Quote paths that contain spaces.

```sh
python cli.py "my-policy.txt" "my-answer.txt"
```

- **Supported** means the checker found matching policy wording and can show the source passage.
- **Unsupported** means the checker could not establish support. A genuine paraphrase can receive this verdict. For example, “Returns are free” and “There is no charge for returns” express the same idea in different words.

The checker uses deterministic rules for short English texts. It recognizes common conditions and exceptions. Complex sentences can receive one combined verdict, and a distant exception can be missed.

## How it works

1. **Find claims and preserve their context.** The same parser reads the policy and the answer. It splits sentences, bullets, and some independent clauses. It keeps recognized conditions attached so that a rule under “For domestic orders only” cannot, by itself, support a promise about every order.
2. **Build an index of policy evidence.** The checker pairs each normalized policy claim with its first original passage. It ignores differences such as prose capitalization and extra spaces, but preserves details such as `30` versus `60` days and `8 MB` versus `8 Mb`. If it detects directly opposing statements such as “Shipping is free” and “Shipping is not free,” it removes both from the index.
3. **Judge each answer claim.** The checker looks up its normalized wording in the index. A match gives a supported verdict with the original excerpt. A miss gives an unsupported verdict. Results stay in answer order, so the reader can see exactly where an answer introduces an extra promise.

## Architecture

```mermaid
sequenceDiagram
    participant CLI as cli.py
    participant Checker as checker.py
    participant Parser as claim_parser.py
    CLI->>Checker: check(reference, answer)
    Checker->>Parser: iter_claims(reference)
    Parser-->>Checker: Policy claims with original passages
    Checker->>Checker: Index evidence and remove direct conflicts
    Checker->>Parser: iter_claims(answer)
    loop For each detected answer claim
        Parser-->>Checker: Next claim
        Checker->>Checker: Look up evidence and record verdict
    end
    Checker-->>CLI: Verdicts in answer order
    CLI->>CLI: Print each claim, status, and available evidence
```

The [CLI](cli.py) owns file input and terminal output. Python callers can pass strings directly to [`check`](checker.py) and receive a list of `Verdict` objects with `claim`, `status`, and `evidence` fields. The [claim parser](claim_parser.py) handles text boundaries and policy conditions for both entry points.

## Run the tests

```sh
python -m unittest -v
```

A successful run ends with `OK`. Tests cover the three example answers, changed policy details, conflicting statements, and command-line output.

For the matching rules and what I would improve, see [USAGE.md](USAGE.md). The original assignment is in [BRIEF.md](BRIEF.md).
