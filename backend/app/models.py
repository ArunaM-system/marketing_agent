from typing import Annotated, Literal, get_args
import re
from collections import Counter
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

Channel = Literal["LinkedIn", "Google Search", "SEO", "WhatsApp", "Email", "Instagram", "YouTube"]
CHANNELS = list(get_args(Channel))
Mode = Literal["sample", "local", "live"]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=240)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
Copy = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
Impact = Literal["High", "Medium", "Low"]
Confidence = Literal["High", "Medium", "Low"]
Policy = Literal["DPDP", "GDPR", "CAN-SPAM"]
EVIDENCE_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "by", "for", "from", "has", "have",
    "in", "is", "its", "of", "on", "or", "the", "their", "this", "to", "with",
}


def evidence_supports(statement: str, excerpt: str) -> bool:
    """Conservatively require substantial informative-term overlap with cited evidence."""
    terms = lambda value: {
        token for token in re.findall(r"[a-z0-9]+", value.casefold())
        if len(token) > 2 and token not in EVIDENCE_STOP_WORDS
    }
    claim_terms = terms(statement)
    excerpt_terms = terms(excerpt)
    if not claim_terms or not excerpt_terms:
        return False
    overlap = claim_terms & excerpt_terms
    return len(overlap) >= min(2, len(claim_terms)) and len(overlap) / len(claim_terms) >= 0.5


def web_url(value: str) -> str:
    if not value.startswith(("https://", "http://")):
        value = "https://" + value
    parsed = urlsplit(value)
    host = parsed.hostname or ""
    if (
        parsed.username is not None
        or parsed.port is not None
        or "." not in host
        or re.search(r"[\s\\<>]", value)
        or not re.fullmatch(r"[a-z0-9.-]+\.[a-z]{2,63}", host)
        or host.endswith((".local", ".localhost", ".internal"))
    ):
        raise ValueError("Use a public website address without a port or login.")
    return value


def research_quality(report, sources: list["Source"], brief: "Brief | None" = None) -> list[dict[str, str]]:
    """Return deterministic review flags; term overlap cannot prove semantic support."""
    warnings = []

    def warn(code, detail):
        warnings.append({"code": code, "detail": detail})

    findings = report.research_findings
    categories = {finding.category for finding in findings}
    if not any(category == "company" for category in categories):
        warn("missing_company_research", "No company research finding is available.")
    if not any(category == "competitor" for category in categories):
        warn("missing_competitor_research", "No competitor finding is available; this may reflect unavailable public evidence.")
    customer_categories = {"customer_pain_point", "buying_trigger", "objection", "customer_language"}
    if not categories & customer_categories:
        warn("missing_customer_insights", "No customer insight findings are available.")
    if len(findings) > 24:
        warn("excessive_findings", "More than 24 findings are present; review relevance and remove repetition.")
    if brief:
        relevant_terms = {
            token for value in (brief.company, brief.industry, brief.market, brief.products, brief.goal)
            for token in re.findall(r"[a-z0-9]+", value.casefold()) if len(token) > 3
        }
        for finding in findings:
            subject_terms = {
                token for token in re.findall(r"[a-z0-9]+", finding.subject.casefold()) if len(token) > 3
            }
            if subject_terms and relevant_terms and not subject_terms & relevant_terms:
                warn("review_finding_relevance", f"Review whether the finding about '{finding.subject}' is relevant to the supplied brief.")
    for finding in findings:
        if finding.evidence_status != "sourced_fact":
            continue
        if not finding.sources:
            warn("sourced_fact_missing_source", f"Sourced finding '{finding.subject}' has no source reference.")
            continue
        for index in finding.sources:
            if index < 1 or index > len(sources):
                warn("invalid_source_reference", f"Finding '{finding.subject}' references unavailable source [{index}].")
            elif len(sources[index - 1].excerpt.strip()) < 25:
                warn("weak_source_excerpt", f"Source [{index}] cited by '{finding.subject}' has a very short excerpt.")
            elif not evidence_supports(finding.statement, sources[index - 1].excerpt):
                warn("lexical_support_check_failed", f"Source [{index}] does not have sufficient term overlap with '{finding.subject}'; human review required.")
    normalized = Counter(
        (finding.category, " ".join(finding.subject.casefold().split()),
         " ".join(finding.statement.casefold().split()))
        for finding in findings
    )
    if any(count > 1 for count in normalized.values()):
        warn("duplicate_findings", "Duplicate findings were detected by normalized text comparison.")
    for i, left in enumerate(findings):
        for right in findings[i + 1:]:
            if left.category != right.category or left.subject.casefold() != right.subject.casefold():
                continue
            if left.evidence_status != right.evidence_status and left.statement.casefold() != right.statement.casefold():
                warn("possible_contradiction", f"Review potentially conflicting findings about '{left.subject}'.")
                break
    for section, recommendations in report.marketing_strategy.model_dump().items():
        if not recommendations:
            warn("missing_strategy_section", f"Marketing strategy section '{section}' is empty.")
        for recommendation in recommendations:
            if not recommendation["rationale"].strip():
                warn("recommendation_without_rationale", f"A recommendation in '{section}' has no rationale.")
            if not recommendation["finding_refs"]:
                warn("recommendation_without_findings", f"A recommendation in '{section}' has no linked findings.")
            elif any(ref < 1 or ref > len(findings) for ref in recommendation["finding_refs"]):
                warn("invalid_recommendation_reference", f"A recommendation in '{section}' references an unavailable finding.")
    return warnings[:64]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Brief(Model):
    company: Short
    website: Short
    industry: Short
    market: Short
    goal: str = Field(default="", max_length=1400)
    products: str = Field(default="", max_length=600)
    channels: list[Channel] = Field(min_length=1, max_length=7)
    voice: Short = "Practical and trustworthy"
    policies: list[Policy] = Field(
        default_factory=lambda: ["DPDP", "GDPR", "CAN-SPAM"], min_length=1, max_length=3
    )

    @field_validator("website")
    @classmethod
    def website_format(cls, value):
        return web_url(value).rstrip("/")

    @field_validator("channels", "policies")
    @classmethod
    def unique(cls, items):
        return list(dict.fromkeys(items))


class RequestRun(Model):
    mode: Literal["local", "live"]
    brief: Brief


class Source(Model):
    title: Short
    url: str = Field(max_length=2000)
    excerpt: str = Field(max_length=800)
    _safe = field_validator("url")(web_url)


class Issue(Model):
    title: Short
    impact: Impact
    evidence: Text
    action: Text
    sources: list[int]


class Contact(Model):
    role: Short
    name: Short
    reason: Text
    reach: Text
    confidence: Literal["Verified public", "Likely", "To verify"]
    sources: list[int]


class Week(Model):
    title: Short
    tasks: list[Text] = Field(min_length=1, max_length=8)


class Metric(Model):
    label: Short
    baseline: Short
    target: Short


class Draft(Model):
    channel: Channel
    title: Short
    body: Copy


class ResearchFinding(Model):
    category: Literal[
        "company",
        "competitor",
        "customer_pain_point",
        "buying_trigger",
        "objection",
        "customer_language",
        "marketing_strategy",
    ]
    subject: Short
    statement: Text
    evidence_status: Literal["sourced_fact", "assumption", "unknown"]
    sources: list[int] = Field(default_factory=list, max_length=5)
    confidence: Confidence | None = None

    @model_validator(mode="after")
    def sourced_facts_have_sources(self):
        if self.evidence_status == "sourced_fact" and not self.sources:
            raise ValueError("Sourced facts must include at least one source reference.")
        return self


class StrategyRecommendation(Model):
    statement: Text
    rationale: Text
    evidence_status: Literal["assumption"] = "assumption"
    finding_refs: list[int] = Field(default_factory=list, max_length=8)


class MarketingStrategy(Model):
    segment_priorities: list[StrategyRecommendation] = Field(default_factory=list, max_length=5)
    positioning: list[StrategyRecommendation] = Field(default_factory=list, max_length=5)
    value_propositions: list[StrategyRecommendation] = Field(default_factory=list, max_length=5)
    messaging_themes: list[StrategyRecommendation] = Field(default_factory=list, max_length=5)
    pain_point_mapping: list[StrategyRecommendation] = Field(default_factory=list, max_length=8)
    competitive_positioning: list[StrategyRecommendation] = Field(default_factory=list, max_length=5)
    content_pillars: list[StrategyRecommendation] = Field(default_factory=list, max_length=5)
    campaign_angles: list[StrategyRecommendation] = Field(default_factory=list, max_length=5)
    calls_to_action: list[StrategyRecommendation] = Field(default_factory=list, max_length=5)
    priorities: list[StrategyRecommendation] = Field(default_factory=list, max_length=5)


class Report(Model):
    schema_version: Literal[2]
    summary: Text
    audience: Text
    research_findings: list[ResearchFinding] = Field(default_factory=list, max_length=36)
    marketing_strategy: MarketingStrategy = Field(default_factory=MarketingStrategy)
    quality_warnings: list[dict[str, str]] = Field(default_factory=list, max_length=64)
    issues: list[Issue] = Field(min_length=1, max_length=8)
    contacts: list[Contact] = Field(min_length=1, max_length=10)
    weeks: list[Week] = Field(min_length=4, max_length=4)
    metrics: list[Metric] = Field(min_length=3, max_length=6)
    budget: Short
    drafts: list[Draft] = Field(min_length=1, max_length=7)
    keywords: list[Short] = Field(min_length=3, max_length=15)

    @model_validator(mode="after")
    def bounded_competitors(self):
        competitors = {
            " ".join(finding.subject.casefold().split())
            for finding in self.research_findings
            if finding.category == "competitor"
        }
        if len(competitors) > 3:
            raise ValueError("Research may include findings for at most three competitors.")
        return self

    def check_channels(self, brief: Brief):
        if sorted(d.channel for d in self.drafts) != sorted(brief.channels):
            raise ValueError("Provide one draft per selected channel.")
        self.issues.sort(key=lambda item: get_args(Impact).index(item.impact))

    def check_research_evidence(self, sources: list[Source]):
        for finding in self.research_findings:
            if len(finding.sources) != len(set(finding.sources)):
                raise ValueError("Research findings must not repeat source references.")
            for index in finding.sources:
                if index < 1 or index > len(sources):
                    raise ValueError("Research finding references an unavailable source.")
                if finding.evidence_status != "sourced_fact":
                    continue
                excerpt = sources[index - 1].excerpt.strip()
                if len(excerpt) < 25:
                    raise ValueError("Research finding source excerpt is too short to review.")
                if not evidence_supports(finding.statement, sources[index - 1].excerpt):
                    raise ValueError(
                        "Cited source excerpt does not provide matching evidence for the research finding."
                    )
        for section in self.marketing_strategy.model_dump().values():
            for recommendation in section:
                if any(
                    reference < 1 or reference > len(self.research_findings)
                    for reference in recommendation["finding_refs"]
                ):
                    raise ValueError("Strategy recommendation references an unavailable research finding.")

    def check_strategy_completeness(self):
        missing = [
            name
            for name, items in self.marketing_strategy.model_dump().items()
            if not items
        ]
        if missing:
            raise ValueError("Marketing strategy is incomplete: " + ", ".join(missing) + ".")

    def check_report_quality(self, sources: list[Source]):
        self.check_all_evidence(sources)
        self.check_strategy_completeness()

    def quality_report(self, sources: list[Source], brief: Brief | None = None):
        return research_quality(self, sources, brief)

    def check_all_evidence(self, sources: list[Source]):
        self.check_research_evidence(sources)
        for item in [*self.issues, *self.contacts]:
            if len(item.sources) != len(set(item.sources)):
                raise ValueError("Campaign findings must not repeat source references.")
            if any(index < 1 or index > len(sources) for index in item.sources):
                raise ValueError("Campaign finding references an unavailable source.")
        for issue in self.issues:
            if issue.sources and not all(sources[index - 1].excerpt.strip() for index in issue.sources):
                raise ValueError("Sourced campaign issues require source excerpt evidence.")
        for contact in self.contacts:
            if contact.sources and not all(sources[index - 1].excerpt.strip() for index in contact.sources):
                raise ValueError("Sourced contacts require source excerpt evidence.")


class Version(Model):
    version: int = Field(ge=1)


class Edit(Version):
    body: Copy


class Review(Version):
    decision: Literal["approved", "changes", "pending"]
    reviewer: Short
    note: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def reason(self):
        if self.decision == "changes" and not self.note:
            raise ValueError("Enter a reason for the requested changes.")
        return self
