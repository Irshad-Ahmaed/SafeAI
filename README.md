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

## Run the tests

```sh
python -m unittest -v
```

A successful run ends with `OK`. Tests cover the three example answers, changed policy details, conflicting statements, and command-line output.

For the matching rules and what I would improve, see [USAGE.md](USAGE.md). The original assignment is in [BRIEF.md](BRIEF.md).
