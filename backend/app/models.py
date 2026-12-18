from typing import Annotated, Literal, get_args
import re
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
    category: Literal["company", "competitor"]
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


class Report(Model):
    schema_version: Literal[2]
    summary: Text
    audience: Text
    research_findings: list[ResearchFinding] = Field(max_length=18)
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
            if finding.evidence_status != "sourced_fact":
                continue
            if len(finding.sources) != len(set(finding.sources)):
                raise ValueError("Research findings must not repeat source references.")
            for index in finding.sources:
                if index < 1 or index > len(sources):
                    raise ValueError("Research finding references an unavailable source.")
                if not evidence_supports(finding.statement, sources[index - 1].excerpt):
                    raise ValueError(
                        "Cited source excerpt does not provide matching evidence for the research finding."
                    )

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
