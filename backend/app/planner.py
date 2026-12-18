"""The reference campaign and a deterministic, brief-only planning option."""

from .models import Brief, MarketingStrategy, Report, StrategyRecommendation

SAMPLE = Brief(
    company="Kovai Flowtech Pumps",
    website="kovaiflowtech.example",
    industry="Agricultural & domestic pump manufacturing",
    market="Tamil Nadu, Karnataka, Andhra Pradesh",
    goal="Grow dealer network and direct farmer enquiries. Online presence is weak compared to national brands.",
    products="Submersible, openwell and domestic monoblock pumps",
    channels=["LinkedIn", "Google Search", "SEO", "WhatsApp", "Email"],
)


def assemble(summary, audience, issues, contacts, weeks, metrics, budget, drafts, keywords,
             research_findings=None, marketing_strategy=None):
    return Report(
        schema_version=2,
        summary=summary,
        audience=audience,
        research_findings=research_findings or [],
        marketing_strategy=marketing_strategy or MarketingStrategy(),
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
    # This fictional example is instructional, not a result of company, competitor, or customer research.
    research_findings = [
        {"category": "company", "subject": "Kovai Flowtech Pumps (fictional sample)", "statement": "Assumption for this illustrative sample, not researched: the fictional company offers submersible, openwell and domestic monoblock pumps in Tamil Nadu.", "evidence_status": "assumption", "sources": [], "confidence": "Low"},
        {"category": "competitor", "subject": "Kovai Flowtech national pump-brand alternatives", "statement": "Unresearched assumption: larger pump brands may be considered for product choice or brand familiarity; no brand or competitor has been identified or verified.", "evidence_status": "assumption", "sources": [], "confidence": "Low"},
        {"category": "competitor", "subject": "Kovai Flowtech regional pump-supplier alternatives", "statement": "Unresearched assumption: regional suppliers may compete through dealer relationships or local service access; no supplier has been identified or verified.", "evidence_status": "assumption", "sources": [], "confidence": "Low"},
        {"category": "customer_pain_point", "subject": "Kovai Flowtech pump buyers in Tamil Nadu", "statement": "Illustrative assumption, not customer research: farmers and household buyers may find pump sizing, installation fit, operating costs and local service difficult to compare.", "evidence_status": "assumption", "sources": [], "confidence": "Low"},
        {"category": "buying_trigger", "subject": "Kovai Flowtech pump buyers in Tamil Nadu", "statement": "Illustrative assumption, not researched: an irrigation need, equipment replacement or changed water requirements may prompt pump evaluation; timing and motivations are unverified.", "evidence_status": "assumption", "sources": [], "confidence": "Low"},
        {"category": "objection", "subject": "Kovai Flowtech pump buyers in Tamil Nadu", "statement": "Illustrative assumption, not customer research: buyers may seek clarity about total cost, installation suitability and available service before choosing a pump.", "evidence_status": "assumption", "sources": [], "confidence": "Low"},
        {"category": "customer_language", "subject": "Kovai Flowtech pump buyers in Tamil Nadu", "statement": "Illustrative messaging hypothesis, not collected customer language: explain sizing, operating-cost factors, installation needs and service availability plainly. No customer quotation or interview is represented.", "evidence_status": "assumption", "sources": [], "confidence": "Low"},
        {"category": "marketing_strategy", "subject": "Kovai Flowtech Pumps (fictional sample)", "statement": "Illustrative strategy assumption, not researched: test educational pump-selection content and a dealer enquiry journey before broader promotion.", "evidence_status": "assumption", "sources": [], "confidence": "Low"},
    ]
    sections = {
        "segment_priorities": ("Test Tamil Nadu dealers and pump buyers as initial audiences, not validated priority segments.", "The fictional brief names these audiences and market; validate demand and fit before scaling.", [1, 4, 5]),
        "positioning": ("Explore positioning around practical pump-selection guidance and finding a local dealer.", "A service-oriented hypothesis; verify the company offer and dealer coverage before making claims.", [1, 2, 3, 4]),
        "value_propositions": ("Explain product-fit questions buyers can discuss with a dealer before enquiring.", "Addresses possible evaluation uncertainty without promising unverified performance or service.", [4, 6]),
        "messaging_themes": ("Test clear content about pump sizing, installation, operating costs and service questions.", "These are message hypotheses, not observed customer language or verified differentiators.", [4, 6, 7]),
        "pain_point_mapping": ("If buyers struggle to compare options, offer a neutral checklist for a dealer conversation.", "A practical response to unverified comparison and fit concerns, to be tested.", [4, 6]),
        "competitive_positioning": ("Compare named alternatives only after researching them and checking claims against sources.", "The sample uses competitor archetypes only; it identifies no real competitor.", [2, 3]),
        "content_pillars": ("Test educational themes on pump selection, dealer conversations and service questions.", "Validate these illustrative buyer hypotheses with actual customers.", [4, 6, 7]),
        "campaign_angles": ("Pilot a pump-selection guide and measure qualified dealer enquiries before expanding.", "A test proposal based on a possible trigger, not evidence of seasonal demand.", [5, 8]),
        "calls_to_action": ("Invite buyers to ask a local dealer about suitability or request dealer-program details.", "Confirm availability and terms before publishing this informational next step.", [4, 6, 8]),
        "priorities": ("Verify product, service and dealer details; then test one educational message and review enquiry quality.", "Validate the sample assumptions before relying on budget or performance claims.", [1, 4, 6, 8]),
    }
    marketing_strategy = MarketingStrategy(**{
        key: [StrategyRecommendation(statement=statement, rationale=rationale, finding_refs=refs)]
        for key, (statement, rationale, refs) in sections.items()
    })
    report = assemble(
        "Illustrative, non-researched sample (assumptions only). A fictional pump manufacturer selling mainly through dealers in western Tamil Nadu.",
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
                "Not found yet",
                "Owns growth targets and budget.",
                "Company website and LinkedIn",
                "To verify",
            ),
            (
                "Head of Sales & Dealer Network",
                "Not found yet",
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
                "To verify",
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
                "Illustrative sample for retailers: consider whether local customers need help comparing pump options.\n\nKovai Flowtech is fictional. Verify company, dealer, product, price, service and programme details before publishing or making an offer.\n\nInvite interested retailers to request confirmed programme information.",
            ),
            (
                "Email",
                "Outreach email",
                "Subject: A possible pump supplier discussion in {{town}}\n\nHello {{first_name}},\n\nIf customers in {{town}} are considering pump options, a comparison guide may help them prepare questions.\n\nKovai Flowtech is a fictional sample. Confirm dealer availability, product details, pricing and service terms before making an offer.\n\nWould you be open to discussing whether a dealer partnership could fit your store?\n\nRegards,\n{{sender_name}}",
            ),
            (
                "Google Search",
                "Search ad",
                "Openwell & Submersible Pumps | Compare Your Options\nIllustrative sample only. Ask a local dealer about product fit, availability and service terms.",
            ),
            (
                "WhatsApp",
                "Dealer referral message",
                "Hi {{first_name}}, this is {{sender_name}} from Kovai Flowtech. Know a retailer in {{town}} looking for a pump supplier? Reply KIT for our dealer guide.",
            ),
            (
                "SEO",
                "Local landing page",
                "Submersible pump selection | Illustrative sample\n\nChoosing a pump? Discuss bore depth, pipe length, irrigation needs, motor options and running costs with a dealer. Verify local dealer availability and all product details before publishing.",
            ),
        ],
        [
            "submersible pump dealer near me",
            "5 hp openwell pump price",
            "energy efficient agriculture pump",
            "pump dealership Tamil Nadu",
            "monoblock pump for home",
        ],
        research_findings=research_findings,
        marketing_strategy=marketing_strategy,
    )
    for issue in report.issues:
        issue.evidence = "Illustrative assumption, not researched: " + issue.evidence
    for contact in report.contacts:
        contact.name = "Not found yet"
        contact.confidence = "To verify"
    for metric in report.metrics:
        if metric.baseline != "Not tracked":
            metric.baseline = "Illustrative assumption: " + metric.baseline
        metric.target = "Illustrative target: " + metric.target
    report.budget = "Illustrative proposal, not researched: " + report.budget
    for draft in report.drafts:
        draft.body = "Illustrative sample (assumptions to verify before use).\n\n" + draft.body
    return report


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
    research_findings = [
        {
            "category": category,
            "subject": subject,
            "statement": statement,
            "evidence_status": "assumption",
            "sources": [],
            "confidence": "Low",
        }
        for category, subject, statement in [
            ("customer_pain_point", audience, f"Potential customers in {place} may need clearer guidance when comparing {topic}; this is an unverified hypothesis from the brief."),
            ("buying_trigger", audience, f"A current need related to {topic} may prompt evaluation in {place}; timing and motivations are not verified."),
            ("objection", audience, f"Prospective buyers may ask about price, fit and support for {topic}; these objections have not been researched."),
        ("customer_language", audience, f"Use plain language about {topic}, cost and support as a message hypothesis; no customer quotes were collected."),
            ("marketing_strategy", b.company, f"Prioritize a small, measurable {path} test for {topic} in {place}; this proposal is based only on the supplied brief."),
        ]
    ]
    def rec(statement, rationale, refs):
        return StrategyRecommendation(
            statement=statement,
            rationale=rationale,
            finding_refs=refs,
        )

    marketing_strategy = MarketingStrategy(
        segment_priorities=[rec(f"Test {audience} in {place} first.", "The supplied brief identifies this market and campaign objective; validate demand before scaling.", [1, 2])],
        positioning=[rec(f"Position {b.company} around clear guidance on {topic}.", "The brief identifies the offer but provides no verified differentiators; substantiate before making comparative claims.", [1, 5])],
        value_propositions=[rec(f"Explain how {b.company} helps buyers assess {topic} and the next step.", "A service-oriented proposition avoids unsupported performance promises.", [1, 3])],
        messaging_themes=[rec(f"Cover fit, price considerations and available support for {topic}.", "These are hypotheses to validate with customer interviews, not observed customer language.", [3, 4])],
        pain_point_mapping=[rec(f"If buyers need help comparing {topic}, provide a concise comparison guide and a route to ask questions.", "Maps the unverified comparison need to a low-risk educational response.", [1])],
        competitive_positioning=[rec(f"Compare {b.company} with named alternatives only after collecting verifiable competitor evidence.", "No competitor research is available in brief-only mode.", [5])],
        content_pillars=[rec(f"Create educational content about {topic}, evaluation questions and support options.", "The themes follow the brief and inferred needs; test relevance with the intended audience.", [1, 3])],
        campaign_angles=[rec(f"Test a practical 'how to evaluate {topic}' campaign angle in {place}.", "A test proposal grounded in the supplied product and market, not proven demand.", [1, 2])],
        calls_to_action=[rec(f"Invite interested buyers to request a short consultation about {topic}.", "A low-commitment CTA fits the objective; validate conversion with a pilot.", [2, 5])],
        priorities=[rec(f"First validate the audience and objections, then pilot one message in {place}.", "Brief-only mode has no independent customer, conversion or competitor evidence.", [1, 2, 3])],
    )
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
        research_findings=research_findings,
        marketing_strategy=marketing_strategy,
    )
