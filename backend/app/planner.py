"""The reference campaign and a deterministic, brief-only planning option."""

from .models import Brief, Report

SAMPLE = Brief(
    company="Kovai Flowtech Pumps",
    website="kovaiflowtech.example",
    industry="Agricultural & domestic pump manufacturing",
    market="Tamil Nadu, Karnataka, Andhra Pradesh",
    goal="Grow dealer network and direct farmer enquiries. Online presence is weak compared to national brands.",
    products="Submersible, openwell and domestic monoblock pumps",
    channels=["LinkedIn", "Google Search", "SEO", "WhatsApp", "Email"],
)


def assemble(summary, audience, issues, contacts, weeks, metrics, budget, drafts, keywords):
    return Report(
        schema_version=2,
        summary=summary,
        audience=audience,
        research_findings=[],
        budget=budget,
        keywords=keywords,
        issues=[dict(title=t, impact=i, evidence=e, action=a, sources=[]) for t, i, e, a in issues],
        contacts=[
            dict(role=r, name=n, reason=w, reach=h, confidence=c, sources=[])
            for r, n, w, h, c in contacts
        ],
        weeks=[dict(title=t, tasks=items) for t, *items in weeks],
        metrics=[dict(label=l, baseline=b, target=t) for l, b, t in metrics],
        drafts=[dict(channel=c, title=t, body=b) for c, t, b in drafts],
    )


def example():
    return assemble(
        "A mid-sized manufacturer of submersible, openwell and domestic monoblock pumps, selling mainly through dealers in western Tamil Nadu.",
        "Dealers and hardware retailers, farmers with 3–10 acres, and plumbing contractors.",
        [
            (
                "Low visibility for high-intent Google searches",
                "High",
                "National brands and marketplaces lead results for “submersible pump dealer Erode” and “5 HP openwell pump price”.",
                "Create 12 product and location pages, update dealer profiles and test a ₹25,000 monthly search campaign.",
            ),
            (
                "Dealer growth depends on field visits",
                "High",
                "There is no dealer enquiry form or programme page. Sales reps handle every introduction.",
                "Build a dealer application page. Invite interested retailers through LinkedIn and follow up with opted-in WhatsApp contacts.",
            ),
            (
                "Limited proof in the farmer’s language",
                "Medium",
                "Few reviews are available in Tamil or Kannada. Farmers have little local evidence to compare energy use.",
                "Ask dealers for ten customer stories. Get permission before sharing clips in Tamil and Kannada.",
            ),
            (
                "Seasonal demand goes unplanned",
                "Medium",
                "Activity stays flat even as enquiries peak before summer irrigation and after the monsoon.",
                "Schedule dealer stock offers for February–March and September–October.",
            ),
            (
                "Leads go untracked after first contact",
                "Low",
                "Phone and WhatsApp enquiries reach different teams without a shared record.",
                "Log calls, forms and messages in one CRM. Assign each lead an owner and next contact date.",
            ),
        ],
        [
            (
                "Managing Director",
                "R. Senthil Kumar",
                "Owns growth targets and budget.",
                "Company website and LinkedIn",
                "Verified public",
            ),
            (
                "Head of Sales & Dealer Network",
                "K. Priya",
                "Leads dealer acquisition across districts.",
                "LinkedIn profile",
                "Likely",
            ),
            (
                "Marketing Manager",
                "Not found yet",
                "Runs the campaign day to day.",
                "Check an enrichment provider",
                "To verify",
            ),
            (
                "General enquiries",
                "Company desk",
                "Routes enquiries to the correct team.",
                "Contact page and Google Business Profile",
                "Verified public",
            ),
        ],
        [
            (
                "Fix the foundations",
                "Audit dealer business profiles.",
                "Set up lead tracking in the CRM.",
                "Prepare the dealer programme landing page.",
            ),
            (
                "Be found",
                "Test 30 high-intent search terms.",
                "Publish six approved local product pages.",
                "Start with 50 eligible retailers on LinkedIn.",
            ),
            (
                "Build trust",
                "Share three approved farmer stories in Tamil and Kannada.",
                "Offer referrals to opted-in dealers via WhatsApp.",
                "Post a pump efficiency guide on LinkedIn.",
            ),
            (
                "Convert and learn",
                "Follow up on eligible leads within 24 hours.",
                "Review spend by town and propose budget changes.",
                "Report day 30 results and decide next month’s tests.",
            ),
        ],
        [
            ("Qualified leads / month", "~15 (estimate)", "60"),
            ("New dealers signed", "1–2 / quarter", "5 in 60 days"),
            ("Google Business Profile calls", "Not tracked", "+40%"),
            ("Cost per qualified lead", "Not tracked", "Under ₹600"),
        ],
        "₹25,000 proposed for Google Search over 30 days",
        [
            (
                "LinkedIn",
                "LinkedIn post",
                "Hardware and electrical retailers in Erode, Tiruppur and Salem, are your customers asking for pumps that cut power bills before summer?\n\nKovai Flowtech is adding dealers in 2026. You get factory pricing, 48-hour replacement support and local marketing material in Tamil.\n\nComment ‘DEALER’ or message us for the dealer kit.",
            ),
            (
                "Email",
                "Outreach email",
                "Subject: Dealer partnership for your store in {{town}}\n\nHello {{first_name}},\n\nFarmers around {{town}} are replacing old pumps ahead of summer. Many ask retailers for energy-efficient options.\n\nKovai Flowtech is appointing dealers in your district. Dealers get factory pricing, 48-hour replacement support and promotional material in Tamil.\n\nCould we set up a 15-minute call this week to discuss the terms?\n\nRegards,\n{{sender_name}}",
            ),
            (
                "Google Search",
                "Search ad",
                "Openwell & Submersible Pumps | Save on Power Bills\nBuilt in Coimbatore. 48-hour service across Tamil Nadu. Find your nearest dealer today.",
            ),
            (
                "WhatsApp",
                "Dealer referral message",
                "Hi {{first_name}}, this is {{sender_name}} from Kovai Flowtech. Know a retailer in {{town}} looking for a pump supplier? Reply KIT for our dealer guide.",
            ),
            (
                "SEO",
                "Local landing page",
                "Submersible pump dealers in Erode\n\nChoosing a pump for your farm? Bring your bore depth, pipe length and irrigation needs to your nearest Kovai Flowtech dealer. Ask for a comparison of motor sizes and running costs.",
            ),
        ],
        [
            "submersible pump dealer near me",
            "5 hp openwell pump price",
            "energy efficient agriculture pump",
            "pump dealership Tamil Nadu",
            "monoblock pump for home",
        ],
    )


def local_plan(b: Brief):
    topic = (b.products or b.industry).split(",")[0].strip()[:95] or b.industry[:95]
    place = b.market.split(",")[0].strip()[:80]
    objective = b.goal or "Generate qualified enquiries"
    partner = any(word in objective.lower() for word in ("dealer", "partner", "distributor"))
    audience = "Potential dealers and channel partners" if partner else "Prospective customers"
    ask = "Ask for our partnership guide" if partner else "Request a short consultation"
    style = b.voice.lower()
    if "friendly" in style:
        hook = f"Hi {place}! Looking for help with {topic}?"
    elif "bold" in style:
        hook = f"Ready to rethink {topic} in {place}?"
    elif "expert" in style or "professional" in style:
        hook = f"Evaluating {topic} in {place}? Start by defining the requirements."
    else:
        hook = f"Comparing options for {topic} in {place}?"
    value = f"Tell {b.company} what you need, your timing and your budget. We’ll help you identify the next step."
    cta = f"{ask} at {b.website}."
    content = {
        "LinkedIn": ("LinkedIn post", f"{hook}\n\n{value}\n\n{cta}"),
        "Email": (
            "Outreach email",
            "Subject: "
            + topic
            + " in "
            + place
            + "\n\nHello {{first_name}},\n\n"
            + hook
            + "\n\n"
            + value
            + "\n\n"
            + cta
            + "\n\n{{sender_name}}",
        ),
        "WhatsApp": (
            "WhatsApp message",
            "Hello {{first_name}}, this is {{sender_name}} from "
            + b.company
            + ". "
            + hook
            + " "
            + cta,
        ),
        "Google Search": (
            "Search ad",
            f"{topic[:30]} | {b.company[:30]}\n{ask} in {place}. Contact {b.company} today.",
        ),
        "SEO": (
            "Landing page",
            f"{topic} in {place} | {b.company}\n\n{hook} Compare cost, availability and support before you decide. {value}\n\n{cta}",
        ),
        "Instagram": (
            "Instagram caption",
            f"{hook}\n\nSave these three questions for your shortlist.\n1. What’s included?\n2. When can I start?\n3. Who provides support?\n\n{cta}",
        ),
        "YouTube": (
            "Video script",
            f"Opening shot · {hook}\n\nShow the team at {b.company} comparing two real options. Explain who each suits and how to check the price.\n\nClosing line · {cta}",
        ),
    }
    channels = ", ".join(b.channels)
    path = "dealer application" if partner else "enquiry form"
    return assemble(
        f"{b.company} serves {b.market} in {b.industry}. Campaign focus — {objective}"[:2000],
        f"{audience} in {b.market} interested in {topic}. Validate this audience in week one.",
        [
            (
                f"Check the {path} journey",
                "High",
                f"The brief prioritises “{objective}”. Conversion data is missing.",
                f"Test the {path} on mobile at {b.website} and record completion rates for {place}.",
            ),
            (
                "Test local demand by channel",
                "High",
                f"The target market is {b.market}. The brief has no channel-level results.",
                f"Compare qualified interest from {channels} using a distinct tracking link for each placement.",
            ),
            (
                "Validate buyer trust",
                "Medium",
                f"The brief includes no customer evidence for {topic}.",
                f"Interview three customers in {place} and request permission to publish one detailed story.",
            ),
            (
                "Check follow-up coverage",
                "Low",
                "No response-time baseline was supplied.",
                "Assign one owner per enquiry and measure time to first response.",
            ),
        ],
        [
            (r, "Not found yet", reason, "Check the official company directory", "To verify")
            for r, reason in [
                ("Managing Director", "Approves the budget and growth goals."),
                ("Sales lead", f"Qualifies {path} submissions."),
                ("Marketing lead", f"Coordinates {channels}."),
            ]
        ],
        [
            (
                "Define the baseline",
                f"Agree on a measurable outcome for “{objective}”.",
                f"Test the {path} and record current volume.",
                "Review consent records and tracking links.",
            ),
            (
                "Pilot the message",
                f"Review {b.voice.lower()} copy for {topic}.",
                f"After approval, pilot in {place} via {channels}.",
                "Tag each response by channel.",
            ),
            (
                "Learn from responses",
                "Interview three interested buyers.",
                f"Test a second headline on {b.channels[0]}.",
                "Check lead quality with sales.",
            ),
            (
                "Review and improve",
                "Follow up with consenting prospects.",
                f"Compare results across {b.market}.",
                "On day 30, report outcomes and propose the next test.",
            ),
        ],
        [
            ("Qualified leads", "Not tracked", "10"),
            ("Lead conversion", "Not tracked", "5%"),
            ("First response", "Not tracked", "Under 1 day"),
            ("Buyer interviews", "Not tracked", "6"),
        ],
        "No spend proposed. Request a separate budget before paid placements.",
        [(c, *content[c]) for c in b.channels],
        [
            f"{topic} {place}",
            f"{topic} cost",
            f"compare {topic}",
            f"{topic} near me",
            f"{topic} support",
        ],
    )
