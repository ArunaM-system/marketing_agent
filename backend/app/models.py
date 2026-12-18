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
Policy = Literal["DPDP", "GDPR", "CAN-SPAM"]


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


class Report(Model):
    summary: Text
    audience: Text
    issues: list[Issue] = Field(min_length=1, max_length=8)
    contacts: list[Contact] = Field(min_length=1, max_length=10)
    weeks: list[Week] = Field(min_length=4, max_length=4)
    metrics: list[Metric] = Field(min_length=3, max_length=6)
    budget: Short
    drafts: list[Draft] = Field(min_length=1, max_length=7)
    keywords: list[Short] = Field(min_length=3, max_length=15)

    def check_channels(self, brief: Brief):
        if sorted(d.channel for d in self.drafts) != sorted(brief.channels):
            raise ValueError("Provide one draft per selected channel.")
        self.issues.sort(key=lambda item: get_args(Impact).index(item.impact))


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
