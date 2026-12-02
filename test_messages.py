import unittest
from messages import draft_message


class MessageTests(unittest.TestCase):
    def test_draft_uses_name_and_interest(self):
        draft = draft_message(
            {"login": "devuser", "name": "Alex", "bio": "Python developer"},
            "I'm a bioinformatician from Japan.",
            "their Python package",
        )
        self.assertIn("Hi Alex", draft)
        self.assertIn("their Python package", draft)
        self.assertIn("bioinformatician from Japan", draft)
        self.assertIn("I hope your week is going well!", draft)

    def test_draft_falls_back_to_username(self):
        draft = draft_message({"login": "sample-user"}, "I work in data science.")
        self.assertIn("Hi sample-user", draft)


if __name__ == "__main__":
    unittest.main()
