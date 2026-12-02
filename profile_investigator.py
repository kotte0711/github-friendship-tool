"""Extract contact details explicitly published in public GitHub profile content."""
import base64
import re
from urllib.parse import urlparse

EMAIL_RE = re.compile(r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w.-])", re.I)
URL_RE = re.compile(r"https?://[^\s<>\]\[()\"']+", re.I)
MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://[^)]+)\)", re.I)
PHONE_RE = re.compile(
    r"(?:phone|telephone|mobile|tel)\s*[:：-]?\s*(\+?\d[\d\s().-]{6,}\d)", re.I
)

SOCIAL_DOMAINS = {
    "linkedin.com": "linkedin_url",
    "www.linkedin.com": "linkedin_url",
    "twitter.com": "other_social_url",
    "x.com": "other_social_url",
    "instagram.com": "other_social_url",
    "mastodon.social": "other_social_url",
    "threads.net": "other_social_url",
    "facebook.com": "other_social_url",
    "bsky.app": "other_social_url",
}


def decode_readme(payload):
    """Decode GitHub's base64 README response; return an empty string if invalid."""
    if not isinstance(payload, dict) or not payload.get("content"):
        return ""
    try:
        return base64.b64decode(payload["content"]).decode("utf-8", errors="replace")
    except (ValueError, TypeError):
        return ""


def _clean_url(url):
    return url.rstrip(".,;:!?}")


def extract_profile_contacts(text, profile=None):
    """Extract owner-facing contact details from the user's own profile README."""
    profile = profile or {}
    result = {
        "personal_website": (profile.get("blog") or "").strip(),
        "linkedin_url": "",
        "other_social_url": "",
        "discord_telegram": "",
        "phone": "",
        "email_from_readme": "",
        "contact_sources": {},
    }
    if result["personal_website"]:
        result["contact_sources"]["personal_website"] = "GitHub profile API: blog field"
    if profile.get("twitter_username"):
        result["other_social_url"] = f"https://x.com/{profile['twitter_username'].lstrip('@')}"
        result["contact_sources"]["other_social_url"] = "GitHub profile API: twitter_username"

    # Only treat a README link as a personal site when its label says so.
    for label, raw_url in MARKDOWN_LINK_RE.findall(text or ""):
        if re.search(r"\b(website|personal site|homepage|portfolio|blog)\b", label, re.I) and not result["personal_website"]:
            result["personal_website"] = _clean_url(raw_url)
            result["contact_sources"]["personal_website"] = "Owner's GitHub profile README; link labeled as a website/portfolio"

    for raw_url in URL_RE.findall(text or ""):
        url = _clean_url(raw_url)
        parsed = urlparse(url)
        host = (parsed.netloc or "").lower().split(":")[0]
        path = parsed.path or ""
        if "linkedin.com" in host and "/in/" in path and not result["linkedin_url"]:
            result["linkedin_url"] = url
            result["contact_sources"]["linkedin_url"] = "Owner's GitHub profile README"
        elif ("t.me" in host or "telegram.me" in host) and not result["discord_telegram"]:
            result["discord_telegram"] = url
            result["contact_sources"]["discord_telegram"] = "Owner's GitHub profile README"
        elif "discord.gg" in host or "discord.com" in host:
            if not result["discord_telegram"]:
                result["discord_telegram"] = url
                result["contact_sources"]["discord_telegram"] = "Owner's GitHub profile README"
        elif host in SOCIAL_DOMAINS and not result[SOCIAL_DOMAINS[host]]:
            key = SOCIAL_DOMAINS[host]
            result[key] = url
            result["contact_sources"][key] = "Owner's GitHub profile README"

    emails = EMAIL_RE.findall(text or "")
    if emails:
        result["email_from_readme"] = emails[0]
        result["contact_sources"]["email_from_readme"] = "Owner's GitHub profile README"

    if not result["discord_telegram"]:
        handle_match = re.search(r"\b(discord|telegram)\s*[:：@]\s*([A-Za-z0-9_.-]{3,})", text or "", re.I)
        if handle_match:
            result["discord_telegram"] = f"{handle_match.group(1).lower()}: {handle_match.group(2)}"
            result["contact_sources"]["discord_telegram"] = "Labeled handle in owner's GitHub profile README"

    phone_match = PHONE_RE.search(text or "")
    if phone_match:
        result["phone"] = re.sub(r"\s+", " ", phone_match.group(1)).strip()
        result["contact_sources"]["phone"] = "Labeled phone number in owner's GitHub profile README"

    return result


def extract_repository_link_findings(text, repository_name):
    """Return link candidates for manual review; do not auto-assign them to the owner."""
    findings = []
    seen = set()
    for raw_url in URL_RE.findall(text or ""):
        url = _clean_url(raw_url)
        host = (urlparse(url).netloc or "").lower()
        if not host or host.endswith("github.com") or url in seen:
            continue
        seen.add(url)
        findings.append({"url": url, "source": f"README in public repository: {repository_name}"})
    emails = EMAIL_RE.findall(text or "")
    for email in dict.fromkeys(emails):
        findings.append({"email": email, "source": f"README in public repository: {repository_name}; ownership not verified"})
    return findings
