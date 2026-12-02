import base64
import unittest

from profile_investigator import (
    decode_readme,
    extract_profile_contacts,
    extract_repository_link_findings,
)


class ProfileInvestigatorTests(unittest.TestCase):
    def test_decode_readme_payload(self):
        content = "# Hello\nhttps://linkedin.com/in/example"
        payload = {"content": base64.b64encode(content.encode()).decode()}
        self.assertEqual(decode_readme(payload), content)

    def test_profile_readme_contact_extraction(self):
        text = """
        Contact: hello@example.org
        LinkedIn: https://www.linkedin.com/in/example-person/
        Website: https://example.org
        Phone: +1 (555) 123-4567
        Telegram: https://t.me/example
        """
        found = extract_profile_contacts(text, {"blog": "https://blog.example.org", "twitter_username": "example"})
        self.assertEqual(found["email_from_readme"], "hello@example.org")
        self.assertIn("linkedin.com/in/example-person", found["linkedin_url"])
        self.assertEqual(found["personal_website"], "https://blog.example.org")
        self.assertEqual(found["phone"], "+1 (555) 123-4567")
        self.assertEqual(found["discord_telegram"], "https://t.me/example")
        self.assertIn("x.com/example", found["other_social_url"])

    def test_labeled_website_link_is_used_when_blog_field_is_empty(self):
        found = extract_profile_contacts("[Portfolio](https://portfolio.example.org)")
        self.assertEqual(found["personal_website"], "https://portfolio.example.org")

    def test_repository_links_are_review_only_findings(self):
        findings = extract_repository_link_findings(
            "Project: https://project.example.org\nMaintainer: maintainer@example.org",
            "sample-repo",
        )
        self.assertEqual(len(findings), 2)
        self.assertIn("ownership not verified", findings[1]["source"])

    def test_phone_is_not_guessed_from_unlabeled_number(self):
        found = extract_profile_contacts("Call me at 15551234567")
        self.assertEqual(found["phone"], "")


if __name__ == "__main__":
    unittest.main()
