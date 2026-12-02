import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from checker import Verdict, check


EXAMPLES = Path(__file__).with_name("examples")
RETURN_RULE = "Unopened items may be returned within 30 days of delivery."


class CheckerTests(unittest.TestCase):
    def test_three_examples(self) -> None:
        reference = (EXAMPLES / "policy.txt").read_text(encoding="utf-8")
        expected = {
            "supported": [
                Verdict(RETURN_RULE.replace("Unopened", "UNOPENED"), "supported", RETURN_RULE),
            ],
            "unsupported": [Verdict("Return shipping is free.", "unsupported")],
            "mixed": [
                Verdict(RETURN_RULE.removesuffix("."), "supported", RETURN_RULE),
                Verdict("return shipping is free.", "unsupported"),
            ],
        }
        for name, verdicts in expected.items():
            with self.subTest(example=name):
                answer = (EXAMPLES / f"{name}.txt").read_text(encoding="utf-8")
                self.assertEqual(check(reference, answer), verdicts)

    def test_policy_restrictions(self) -> None:
        shipping_rule = "Return shipping is free."
        paid_shipping = "Return shipping is not free."
        exception_rule = shipping_rule + " This does not apply to international orders."
        location_rule = "Orders can be returned in the U.S."
        refund_rule = "Refunds go to the original payment method."
        cases = [
            (RETURN_RULE, RETURN_RULE.replace("30", "60"), "unsupported"),
            (RETURN_RULE, RETURN_RULE.replace("days", "business days"), "unsupported"),
            (RETURN_RULE, RETURN_RULE.replace("may be", "may not be"), "unsupported"),
            (RETURN_RULE, RETURN_RULE.replace("Unopened items", "Items"), "unsupported"),
            (exception_rule, shipping_rule, "unsupported"),
            (exception_rule, exception_rule, "supported"),
            (shipping_rule + " International orders are excluded.", shipping_rule, "unsupported"),
            ("Return shipping is free, but international orders incur a fee.", shipping_rule, "unsupported"),
            ("For domestic orders only:\n- " + shipping_rule, shipping_rule, "unsupported"),
            (location_rule + " only.", location_rule, "unsupported"),
            (location_rule + " only.", location_rule + " only.", "supported"),
            (shipping_rule + " Only domestic orders qualify.", shipping_rule, "unsupported"),
            (shipping_rule + " Applies only to domestic orders.", shipping_rule, "unsupported"),
            (shipping_rule + "\nIf the order total exceeds $50.", shipping_rule, "unsupported"),
            (shipping_rule + " This doesn’t apply to international orders.", shipping_rule, "unsupported"),
            (f"{refund_rule} {shipping_rule} These rules apply only to domestic orders.", refund_rule, "unsupported"),
            (f"- {refund_rule}\n- {shipping_rule}\nThese rules apply only to domestic orders.", refund_rule, "unsupported"),
            (f"- {shipping_rule}\n  - For domestic orders.", shipping_rule, "unsupported"),
            (f"## Domestic orders\n\n### Shipping\n\n{shipping_rule}", shipping_rule, "unsupported"),
            (f"## Shipping\n\n{shipping_rule}\n\n### Exceptions\n\nDomestic orders incur a fee.", shipping_rule, "unsupported"),
            (f"## Shipping\n\n{shipping_rule}", shipping_rule, "supported"),
            (f"For domestic orders only:\n\n{shipping_rule}", shipping_rule, "unsupported"),
            (f"**Domestic orders:**\n\n{shipping_rule}", shipping_rule, "unsupported"),
            (f"## Gold members\n\n{shipping_rule}", shipping_rule, "unsupported"),
            (f"## Gold members ##\n\n{shipping_rule}", shipping_rule, "unsupported"),
            (f"{shipping_rule} Domestic orders only.", shipping_rule, "unsupported"),
            (f"{shipping_rule}\n**Only domestic orders qualify.**", shipping_rule, "unsupported"),
            (f"{shipping_rule} {paid_shipping}", shipping_rule, "unsupported"),
            (f"{shipping_rule} {paid_shipping}", paid_shipping, "unsupported"),
            (paid_shipping, paid_shipping, "supported"),
            ("- " + shipping_rule, shipping_rule, "supported"),
            ("- \n  - " + shipping_rule, shipping_rule, "supported"),
        ]
        for reference, answer, status in cases:
            with self.subTest(reference=reference, answer=answer):
                evidence = answer if status == "supported" else None
                self.assertEqual(check(reference, answer), [Verdict(answer, status, evidence)])

    def test_independent_and_shared_clauses(self) -> None:
        shipping_rule = "Return shipping is free."
        supported_shipping = Verdict(shipping_rule.removesuffix("."), "supported", shipping_rule)
        with self.subTest(case="independent claims without a comma"):
            self.assertEqual(
                check(shipping_rule, "Return shipping is free and exchanges cost $5."),
                [supported_shipping, Verdict("exchanges cost $5.", "unsupported")],
            )
        with self.subTest(case="conjunction inside a subject"):
            joint_claim = "Returns and exchanges are free."
            self.assertEqual(check(joint_claim, joint_claim), [Verdict(joint_claim, "supported", joint_claim)])
        with self.subTest(case="short independent clause"):
            self.assertEqual(
                check(shipping_rule, "Return shipping is free; fees apply."),
                [supported_shipping, Verdict("fees apply.", "unsupported")],
            )
        with self.subTest(case="neutral label before bullets"):
            answer = f"**Answer:**\n- {shipping_rule}\n- Exchanges cost $5."
            self.assertEqual(
                check(shipping_rule, answer),
                [Verdict(shipping_rule, "supported", shipping_rule), Verdict("Exchanges cost $5.", "unsupported")],
            )
        with self.subTest(case="shared qualifier"):
            answer = "Return shipping is free and exchanges are free only for domestic orders."
            self.assertEqual(check(shipping_rule, answer), [Verdict(answer, "unsupported")])

    def test_question_and_punctuation(self) -> None:
        self.assertEqual(check("Return shipping is free.", "Is return shipping free?!\n\n..."), [])

    def test_case_sensitive_data_quantities(self) -> None:
        for unit, other in [("MB", "Mb"), ("GiB", "Gib"), ("MB/s", "Mb/s")]:
            for space in ("", " "):
                with self.subTest(unit=unit, space=space):
                    reference = f"The limit is 8{space}{unit}."
                    answer = reference.replace(unit, other)
                    self.assertEqual(check(reference, answer), [Verdict(answer, "unsupported")])
                    self.assertEqual(check(reference, reference), [Verdict(reference, "supported", reference)])

    def test_conflict_in_a_sentence_with_multiple_negations(self) -> None:
        allowed = "Members who are not employees are eligible."
        denied = "Members who are not employees are not eligible."
        for claim in (allowed, denied):
            self.assertEqual(check(f"{allowed} {denied}", claim), [Verdict(claim, "unsupported")])
            self.assertEqual(check(claim, claim), [Verdict(claim, "supported", claim)])

    def test_labels_alternatives_and_quoted_conditions(self) -> None:
        rule = "Delivery is free."
        self.assertEqual(check(rule, f"Answer:\n{rule}"), [Verdict(rule, "supported", rule)])
        self.assertEqual(check(rule, f"Summary:\n**Answer:**\n{rule}"), [Verdict(rule, "supported", rule)])
        alternative = "Either delivery is free and fees apply, or delivery costs $5."
        self.assertEqual(check(rule, alternative), [Verdict(alternative, "unsupported")])
        self.assertEqual(check(rule + " 'First use only.'", rule), [Verdict(rule, "unsupported")])

    def test_abbreviation_inside_a_mixed_answer(self) -> None:
        policy = "Shipping is free in the U.S."
        answer = policy + " and exchanges cost $5."
        self.assertEqual(check(policy, answer), [
            Verdict(policy, "supported", policy),
            Verdict("exchanges cost $5.", "unsupported"),
        ])

    def test_scope_ends_at_the_next_sibling_bullet(self) -> None:
        shipping = "Shipping is free."
        exchange = "Exchanges cost $5."
        policy = f"- Orders over $50:\n  - {shipping}\n- {exchange}"
        self.assertEqual(check(policy, shipping), [Verdict(shipping, "unsupported")])
        self.assertEqual(check(policy, exchange), [Verdict(exchange, "supported", exchange)])

    def test_redirected_cli_preserves_unicode(self) -> None:
        rule = "The fee is ₹100."
        env = {**os.environ, "PYTHONUTF8": "0"}
        env.pop("PYTHONIOENCODING", None)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "policy.txt"
            path.write_text(rule, encoding="utf-8")
            cli = Path(__file__).with_name("cli.py")
            run = subprocess.run(
                [sys.executable, str(cli), str(path), str(path)],
                capture_output=True, check=True, env=env,
            )
        self.assertEqual(run.stdout.decode("utf-8").splitlines(), [f"[supported] {rule}", f"  Policy: {rule}"])


if __name__ == "__main__":
    unittest.main()
