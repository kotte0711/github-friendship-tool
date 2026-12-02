def draft_message(person, your_background, shared_interest="", tone="Friendly and natural"):
    name = (person.get("name") or person.get("login") or "there").strip()
    bio = (person.get("bio") or "").strip()
    language = ""
    # Keep claims grounded in information the user supplied or the profile exposes.
    greeting = f"Hi {name},"
    if tone == "Curious and technical":
        opening = f"I came across your GitHub profile while exploring developers working with open-source software."
    elif tone == "Casual and concise":
        opening = "I found your GitHub profile while exploring projects in the developer community."
    else:
        opening = "I came across your GitHub profile and wanted to say hello."
    if shared_interest.strip():
        interest = f"I was especially interested in {shared_interest.strip()}, and I'd enjoy learning more about what you built."
    elif bio:
        interest = f"Your profile caught my attention because your bio mentions: {bio[:180]}."
    else:
        interest = "I'd be interested to hear what kinds of projects or technical topics you're enjoying lately."
    sentences = [
        greeting,
        opening,
        interest,
        your_background.strip().rstrip(".") + ".",
        "I'm hoping to get to know more developers in the US and exchange ideas about technology and open-source projects.",
        "If you're open to it, I'd be glad to hear about what you're working on these days.",
        "No pressure to reply, and I hope your week is going well!",
    ]
    # Greeting is a fragment, so this is seven message lines/sentences by design.
    return "\n\n".join([sentences[0], " ".join(sentences[1:])])
