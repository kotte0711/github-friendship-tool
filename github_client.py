import requests

from profile_investigator import decode_readme, extract_profile_contacts, extract_repository_link_findings

API_BASE = "https://api.github.com"
SEARCH_PAGE_SIZE = 100
MAX_SEARCH_RESULTS_PER_QUERY = 1000
MAX_REPOSITORY_READMES = 2


class GitHubAPIError(Exception):
    pass


class GitHubClient:
    def __init__(self, token: str):
        self.session = requests.Session()
        self.session.headers.update({
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "Authorization": f"Bearer {token}",
            "User-Agent": "GitHub-Friendship-Finder",
        })

    def _get(self, path, params=None, allow_not_found=False):
        try:
            response = self.session.get(f"{API_BASE}{path}", params=params, timeout=30)
        except requests.RequestException as exc:
            raise GitHubAPIError(
                f"Could not reach the GitHub API ({type(exc).__name__}). Check your internet connection."
            ) from exc
        if allow_not_found and response.status_code == 404:
            return None
        if response.status_code in (403, 429):
            reset = response.headers.get("X-RateLimit-Reset")
            retry_after = response.headers.get("Retry-After")
            hint = f" Retry-After: {retry_after}." if retry_after else ""
            raise GitHubAPIError(
                f"GitHub rate limit or access restriction reached (HTTP {response.status_code}).{hint} "
                f"Reset: {reset or 'not provided'}. Stop and retry later; do not retry in a tight loop."
            )
        if response.status_code >= 400:
            raise GitHubAPIError(f"GitHub API returned HTTP {response.status_code}: {response.text[:250]}")
        return response.json()

    @staticmethod
    def _query(location=None, language=None, keywords=None):
        parts = ["type:user"]
        if location and location != "All US":
            parts.append(f'location:"{location}"')
        if language and language != "Any language":
            parts.append(f"language:{language}")
        if keywords:
            parts.extend(f'"{word.strip()}"' for word in keywords if word.strip())
        return " ".join(parts)

    def search_users(self, location=None, language=None, keywords=None, max_per_query=1000):
        """Fetch sequential pages for one query, up to GitHub's 1,000-result search cap."""
        query = self._query(location, language, keywords)
        limit = min(max(int(max_per_query), 1), MAX_SEARCH_RESULTS_PER_QUERY)
        users, seen = [], set()
        total_count = None
        for page in range(1, (limit + SEARCH_PAGE_SIZE - 1) // SEARCH_PAGE_SIZE + 1):
            payload = self._get("/search/users", {
                "q": query, "per_page": min(SEARCH_PAGE_SIZE, limit - len(users)), "page": page
            })
            total_count = payload.get("total_count", total_count)
            items = payload.get("items", [])
            if not items:
                break
            for u in items:
                login = u.get("login")
                if login and login.lower() not in seen:
                    seen.add(login.lower())
                    users.append({
                        "login": login,
                        "html_url": u.get("html_url"),
                        "avatar_url": u.get("avatar_url"),
                        "score": u.get("score"),
                    })
            if len(users) >= limit or len(items) < SEARCH_PAGE_SIZE:
                break
        return users, (total_count or 0), query

    def get_rate_limits(self):
        """Return GitHub's current REST API rate-limit resources."""
        return self._get("/rate_limit").get("resources", {})

    def get_user(self, username):
        u = self._get(f"/users/{username}")
        return {
            "login": u.get("login"),
            "name": u.get("name"),
            "bio": u.get("bio"),
            "location": u.get("location"),
            "email": u.get("email"),
            "blog": u.get("blog"),
            "twitter_username": u.get("twitter_username"),
            "company": u.get("company"),
            "followers": u.get("followers"),
            "following": u.get("following"),
            "public_repos": u.get("public_repos"),
            "created_at": u.get("created_at"),
            "html_url": u.get("html_url"),
        }

    def get_readme(self, owner, repo):
        payload = self._get(f"/repos/{owner}/{repo}/readme", allow_not_found=True)
        return decode_readme(payload) if payload else ""

    def get_recent_public_repositories(self, username, limit=MAX_REPOSITORY_READMES):
        repos = self._get(f"/users/{username}/repos", {
            "type": "owner", "sort": "updated", "direction": "desc", "per_page": limit
        })
        return [r for r in repos if not r.get("fork")][:limit]

    def investigate_profile(self, username, profile):
        """Inspect profile README and a few recent public repo READMEs.

        Profile README findings can prefill contact fields. Repository README findings
        remain review-only because those links may belong to collaborators or projects.
        """
        profile_readme = self.get_readme(username, username)
        extracted = extract_profile_contacts(profile_readme, profile)
        findings = []
        repositories_checked = 0
        repositories = self.get_recent_public_repositories(username, MAX_REPOSITORY_READMES)
        for repo in repositories:
            repo_name = repo.get("name")
            if not repo_name:
                continue
            repositories_checked += 1
            homepage = (repo.get("homepage") or "").strip()
            if homepage:
                findings.append({
                    "url": homepage,
                    "source": f"Homepage listed for public repository: {repo_name}; review ownership and relevance"
                })
            readme = self.get_readme(username, repo_name)
            findings.extend(extract_repository_link_findings(readme, repo_name))

        # GitHub's structured Twitter/X username is a public profile field.
        if profile.get("twitter_username") and not extracted.get("other_social_url"):
            extracted["other_social_url"] = f"https://x.com/{profile['twitter_username'].lstrip('@')}"
            extracted.setdefault("contact_sources", {})["other_social_url"] = "GitHub profile API: twitter_username"
        extracted["repository_findings"] = findings
        extracted["repositories_checked"] = repositories_checked
        extracted["profile_readme_found"] = bool(profile_readme.strip())
        return extracted
