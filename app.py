import os
import pandas as pd
import streamlit as st
from dotenv import load_dotenv

from cities import US_STATE_CITIES, US_STATES
from github_client import GitHubClient, GitHubAPIError
from storage import (
    init_db, save_developer, list_developers, save_draft,
    list_drafts, mark_contacted, unmark_contacted
)
from messages import draft_message

load_dotenv()
st.set_page_config(page_title="GitHub Friendship Finder", page_icon="🤝", layout="wide")
init_db()

INTEREST_TERMS = ["bioinformatics", "data science", "artificial intelligence", "machine learning", "deep learning"]

st.title("🤝 GitHub Friendship Finder")
st.caption("Search public GitHub profiles, record voluntarily published contact channels, draft individual introductions, and track outreach.")

st.info(
    "This tool prepares drafts but does not send email. Use contact details responsibly, respect opt-outs, "
    "and contact people individually. GitHub Search cannot return a complete census: each individual query "
    "has a 1,000-result maximum and API rate limits apply."
)
token = os.getenv("GITHUB_TOKEN", "").strip()
if not token:
    st.warning("Add your GitHub token to the .env file to enable authenticated searches.")
    st.code("GITHUB_TOKEN=your_github_personal_access_token", language="text")

with st.sidebar:
    st.header("Search filters")
    selected_state = st.selectbox("Select a US state", US_STATES, index=US_STATES.index("California"))
    available_cities = US_STATE_CITIES[selected_state]
    selected_city = st.radio("Select one city", available_cities, index=0, key=f"city_choice_{selected_state}")
    selected_location = f"{selected_city}, {selected_state}"
    st.caption(f"Selected location: **{selected_location}**")
    selected_interests = st.multiselect("Interest keywords (optional)", INTEREST_TERMS)
    per_query_cap = st.selectbox(
        "Maximum profiles to inspect", [25, 50, 100, 300, 500, 1000], index=0,
        help="GitHub caps each user-search query at 1,000 results. Each candidate is checked against the profile README, repository list, and up to two recent public repository READMEs. Start with 25 to manage API usage."
    )
    search_button = st.button("Search GitHub", type="primary", use_container_width=True)

if search_button:
    if not token:
        st.error("A GitHub token is required. Add it to .env and restart the app.")
    elif not selected_city:
        st.error("Select one city before searching.")
    else:
        client = GitHubClient(token)
        progress = st.progress(0, text=f"Searching {selected_location}…")
        try:
            users, reported_total, query = client.search_users(
                location=selected_location, language=None, keywords=selected_interests,
                max_per_query=per_query_cap
            )
            rate_resources = client.get_rate_limits()
            core_remaining = int(rate_resources.get("core", {}).get("remaining", 0))
            # Budget for profile API + profile README + repo list + up to two repo READMEs,
            # while leaving one request in reserve.
            safe_profile_count = max(0, (core_remaining - 1) // 5)
            if len(users) > safe_profile_count:
                st.warning(
                    f"Your current GitHub core API quota can safely investigate about {safe_profile_count} "
                    f"of the {len(users)} search results in this run. The app will stop at that limit "
                    f"instead of repeatedly retrying and exhausting the quota."
                )
            users = users[:safe_profile_count]
            if not users:
                st.error(
                    "There is not enough GitHub core API quota to inspect any profiles right now. "
                    "Check that your GitHub token is loaded correctly or wait until the quota resets."
                )
            email_profiles = []
            existing_profiles = {p.get("login", "").lower(): p for p in list_developers(email_only=True)}
            for idx, user in enumerate(users):
                detail = client.get_user(user["login"])
                profile = {**user, **detail}
                investigation = client.investigate_profile(user["login"], profile)
                profile.update({
                    "personal_website": investigation.get("personal_website") or "",
                    "phone": investigation.get("phone") or "",
                    "linkedin_url": investigation.get("linkedin_url") or "",
                    "other_social_url": investigation.get("other_social_url") or "",
                    "discord_telegram": investigation.get("discord_telegram") or "",
                    "contact_sources": investigation.get("contact_sources") or {},
                    "repository_findings": investigation.get("repository_findings") or [],
                    "repositories_checked": investigation.get("repositories_checked", 0),
                    "profile_readme_found": investigation.get("profile_readme_found", False),
                })
                # Profile API email takes priority. A profile README email is also
                # public, but is recorded with its source for the user to verify.
                if not (profile.get("email") or "").strip():
                    profile["email"] = investigation.get("email_from_readme") or ""
                    if profile["email"]:
                        profile.setdefault("contact_sources", {})["email"] = "Owner's GitHub profile README; verify before outreach"
                if (profile.get("email") or "").strip():
                    profile.setdefault("contact_sources", {}).setdefault(
                        "email", "GitHub profile API public email field"
                    )
                    existing = existing_profiles.get(profile.get("login", "").lower(), {})
                    for field in ("phone", "personal_website", "linkedin_url", "other_social_url", "discord_telegram",
                                  "linkedin", "other_contact", "discord", "telegram"):
                        if existing.get(field) not in (None, ""):
                            profile[field] = existing[field]
                            old_source = (existing.get("contact_sources") or {}).get(field)
                            if old_source:
                                profile.setdefault("contact_sources", {})[field] = old_source
                    save_developer(profile)
                    email_profiles.append(profile)
                progress.progress((idx + 1) / max(len(users), 1),
                                  text=f"Investigated {idx + 1}/{len(users)} profiles · {len(email_profiles)} with public email")
            st.session_state["search_results"] = email_profiles
            st.session_state["query_summaries"] = [{
                "State": selected_state, "City": selected_city,
                "GitHub reported matches": reported_total, "Candidates checked": len(users), "Query": query
            }]
            st.session_state["search_page"] = 0
            if users:
                st.success(f"Investigated {len(users)} profiles in {selected_location}; found {len(email_profiles)} with a publicly listed email.")
        except GitHubAPIError as exc:
            st.error(str(exc))
            st.warning("If a GitHub API quota was reached, wait until its reset time before searching again.")

results = st.session_state.get("search_results", [])
st.subheader("Search results — public email available only")
if results:
    page_size = 10
    page_count = max(1, (len(results) + page_size - 1) // page_size)
    page = min(max(st.session_state.get("search_page", 0), 0), page_count - 1)
    c1, c2, c3 = st.columns([1, 2, 1])
    with c1:
        if st.button("← Previous", disabled=page == 0, key="results_prev"):
            st.session_state["search_page"] = page - 1
            st.rerun()
    with c2:
        st.markdown(f"<div style='text-align:center'>Page <b>{page + 1}</b> of <b>{page_count}</b> · {len(results)} email contacts</div>", unsafe_allow_html=True)
    with c3:
        if st.button("Next →", disabled=page >= page_count - 1, key="results_next"):
            st.session_state["search_page"] = page + 1
            st.rerun()
    visible = results[page * page_size:(page + 1) * page_size]
    saved_status = {p.get("login", "").lower(): p for p in list_developers(email_only=True)}
    contact_columns = [
        "username", "name", "Location", "Email", "Contact Status",
        "Github profile", "Bio", "public phone number",
        "Personal Website / Blog URL", "Linkedin profile url", "other social profile url", "discord or telegram id",
    ]
    def contact_row(p):
        saved = saved_status.get(p.get("login", "").lower(), {})
        return {
            "username": p.get("login", ""),
            "name": p.get("name") or "",
            "Location": p.get("location") or "",
            "Email": p.get("email") or "",
            "Contact Status": "Contacted" if saved.get("contacted_at") else "Not Contacted",
            "Github profile": p.get("html_url", ""),
            "Bio": p.get("bio") or "",
            "public phone number": saved.get("phone") or p.get("phone") or "",
            "Personal Website / Blog URL": saved.get("personal_website") or p.get("personal_website") or p.get("blog") or "",
            "Linkedin profile url": saved.get("linkedin_url") or saved.get("linkedin") or p.get("linkedin_url") or "",
            "other social profile url": saved.get("other_social_url") or p.get("other_social_url") or "",
            "discord or telegram id": (saved.get("discord_telegram") or saved.get("discord") or saved.get("telegram") or p.get("discord_telegram") or ""),
        }
    st.dataframe(pd.DataFrame([contact_row(p) for p in visible], columns=contact_columns),
                 use_container_width=True, hide_index=True,
                 column_config={
                     "Github profile": st.column_config.LinkColumn("Github profile"),
                     "Personal Website / Blog URL": st.column_config.LinkColumn("Personal Website / Blog URL"),
                     "Linkedin profile url": st.column_config.LinkColumn("Linkedin profile url"),
                     "other social profile url": st.column_config.LinkColumn("other social profile url"),
                 })
    csv = pd.DataFrame([contact_row(p) for p in results], columns=contact_columns).to_csv(index=False).encode("utf-8-sig")
    st.download_button("Download contact list as CSV", csv, "github_contact_list.csv", "text/csv")
    with st.expander("Search query summary"):
        st.dataframe(pd.DataFrame(st.session_state.get("query_summaries", [])), use_container_width=True, hide_index=True)
else:
    st.write("No email contacts in the current search yet. Select one state and one city in the sidebar, then click **Search GitHub**.")

st.divider()
st.subheader("Create a personalized first-contact draft")
status_filter = st.radio("Developer status", ["Not contacted", "Contacted", "All saved email contacts"], horizontal=True, key="draft_status")
if status_filter == "Not contacted":
    saved = list_developers(email_only=True, contacted=False)
elif status_filter == "Contacted":
    saved = list_developers(email_only=True, contacted=True)
else:
    saved = list_developers(email_only=True)

if not saved:
    st.caption("No saved email contacts in this status group. Run a search first.")
else:
    page_size = 10
    draft_page_key = f"draft_page_{status_filter}"
    page_count = max(1, (len(saved) + page_size - 1) // page_size)
    page = min(max(st.session_state.get(draft_page_key, 0), 0), page_count - 1)
    left, mid, right = st.columns([1, 2, 1])
    with left:
        if st.button("← Previous", disabled=page == 0, key="draft_prev"):
            st.session_state[draft_page_key] = page - 1
            st.rerun()
    with mid:
        st.markdown(f"<div style='text-align:center'>Page <b>{page + 1}</b> of <b>{page_count}</b> · {len(saved)} developers</div>", unsafe_allow_html=True)
    with right:
        if st.button("Next →", disabled=page >= page_count - 1, key="draft_next"):
            st.session_state[draft_page_key] = page + 1
            st.rerun()

    visible_saved = saved[page * page_size:(page + 1) * page_size]
    labels = {
        f'{p.get("login")} — {p.get("name") or "No public name"} · {p.get("email")} · {p.get("location") or "location not listed"}': p
        for p in visible_saved
    }
    chosen_label = st.selectbox("Choose a saved developer (current page)", list(labels.keys()))
    person = labels[chosen_label]
    st.markdown(f"**GitHub:** [{person.get('login')}]({person.get('html_url')})  ·  **Email:** `{person.get('email')}`")
    sources = person.get("contact_sources") or {}
    if sources:
        with st.expander("Where the profile contact details came from"):
            for field, source in sources.items():
                st.write(f"- **{field.replace('_', ' ').title()}:** {source}")
    findings = person.get("repository_findings") or []
    if findings:
        with st.expander(f"Additional links found in repository READMEs ({len(findings)}) — review before using"):
            st.caption("These links may belong to a project, collaborator, or another person. They are not automatically copied into the developer's contact fields.")
            for finding in findings:
                if finding.get("url"):
                    st.markdown(f"- [{finding['url']}]({finding['url']}) — {finding['source']}")
                elif finding.get("email"):
                    st.write(f"- {finding['email']} — {finding['source']}")
    st.caption(f"Investigation: profile README {'found' if person.get('profile_readme_found') else 'not found'}; {person.get('repositories_checked', 0)} recent public repositories checked.")

    with st.expander("Edit optional contact information", expanded=True):
        st.caption(
            "Fields found in the GitHub profile API or the developer's own profile README may be prefilled. "
            "Repository README links are shown separately for manual review because they may belong to a project or collaborator. "
            "Verify contact details before using them."
        )
        with st.form(f"contact_form_{person.get('login')}"):
            contact_phone = st.text_input("Public phone number", value=person.get("phone") or "")
            contact_website = st.text_input("Personal Website / Blog URL", value=person.get("personal_website") or person.get("blog") or "")
            contact_linkedin = st.text_input("LinkedIn profile URL", value=person.get("linkedin_url") or person.get("linkedin") or "")
            contact_other_social = st.text_input("Other social profile URL", value=person.get("other_social_url") or "")
            contact_discord_telegram = st.text_input(
                "Discord or Telegram ID",
                value=person.get("discord_telegram") or person.get("discord") or person.get("telegram") or ""
            )
            if st.form_submit_button("Save contact information"):
                updated_person = dict(person)
                updated_person.update({
                    "phone": contact_phone.strip(),
                    "personal_website": contact_website.strip(),
                    "linkedin_url": contact_linkedin.strip(),
                    "other_social_url": contact_other_social.strip(),
                    "discord_telegram": contact_discord_telegram.strip(),
                })
                updated_person.setdefault("contact_sources", {})
                for field, value in {
                    "phone": contact_phone.strip(),
                    "personal_website": contact_website.strip(),
                    "linkedin_url": contact_linkedin.strip(),
                    "other_social_url": contact_other_social.strip(),
                    "discord_telegram": contact_discord_telegram.strip(),
                }.items():
                    if value:
                        updated_person["contact_sources"][field] = "Manually entered by the user"
                save_developer(updated_person)
                st.success("Contact information saved.")
                st.rerun()
    if person.get("contacted_at"):
        st.warning(f"Marked contacted on {person['contacted_at']}. Unmark only if this status was recorded by mistake.")
        if st.button("Undo contacted status", key="undo_contact"):
            unmark_contacted(person["login"])
            st.rerun()

    your_background = st.text_area(
        "Your background",
        value="I'm a bioinformatician from Japan with experience in software engineering, data science, and AI engineering.",
        height=90,
        key="background"
    )
    shared_interest = st.text_input(
        "Specific project, repository, or interest you genuinely found",
        placeholder="e.g., their Python package for single-cell analysis",
        key="shared_interest"
    )
    tone = st.selectbox("Tone", ["Friendly and natural", "Curious and technical", "Casual and concise"])
    if st.button("Generate draft", key="generate_draft"):
        st.session_state["current_draft"] = draft_message(person, your_background, shared_interest, tone)
        st.session_state["draft_login"] = person.get("login", "")
        st.session_state["draft_email"] = person.get("email", "")
    if st.session_state.get("draft_login") == person.get("login") and "current_draft" in st.session_state:
        edited = st.text_area("Review and edit the message before sending manually", value=st.session_state["current_draft"], height=230, key=f"edited_{person.get('login')}")
        st.caption("Copy this draft into your email client and send it yourself. This app does not send email.")
        st.code(f"To: {person.get('email')}\nSubject: Hello from a fellow developer\n\n{edited}", language="text")
        if st.button("Save draft", key="save_draft"):
            save_draft(person.get("login", ""), edited)
            st.success("Draft saved locally.")
        st.markdown("**After you actually send the email:**")
        confirm = st.checkbox("I have sent this email to this developer", key=f"confirm_sent_{person.get('login')}")
        note = st.text_input("Optional note (e.g., sent by Gmail)", key=f"contact_note_{person.get('login')}")
        if st.button("Mark as contacted", disabled=not confirm, key="mark_contacted"):
            mark_contacted(person.get("login", ""), note)
            st.success("Contact status saved. This developer will be excluded from the default Not contacted list.")
            st.rerun()

st.divider()
st.subheader("Saved drafts")
drafts = list_drafts()
if drafts:
    st.dataframe(pd.DataFrame(drafts), use_container_width=True, hide_index=True)
else:
    st.caption("No saved drafts yet.")
