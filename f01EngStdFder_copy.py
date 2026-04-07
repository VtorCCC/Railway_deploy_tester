import importlib
import os
from dotenv import load_dotenv

from pydantic_ai import Agent
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.providers.github import GitHubProvider

from typing import Literal
from pydantic import BaseModel, Field


class StandardReference(BaseModel):
    """A single reference to a section within an engineering standard."""

    standard_title: str = Field(
        description="Standard identifier, e.g. 'BS EN 1993-1-8', 'ASME BPVC Section VIII', 'AWS D1.1'"
    )
    section: str = Field(
        description="Specific section, clause, or table number, e.g. 'Section 6.2.2.1', 'Table 4.1'"
    )
    section_description: str = Field(
        description="Brief description of what this section covers"
    )
    relevance: str = Field(
        description="Why this section is relevant to the user's specific problem"
    )
    content_type: Literal["equation", "table", "procedure", "requirement", "definition"] = Field(
        description="The type of content found in this section"
    )


class UsageSuggestion(BaseModel):
    """A step-by-step suggestion for how to apply the referenced standards."""

    step_number: int = Field(gt=0)
    description: str = Field(
        description="What the engineer should do in this step"
    )
    related_standards: list[str] = Field(
        description="Standard titles + sections referenced in this step, e.g. ['BS EN 1993-1-8, Section 6.2.2.1']"
    )


class StandardsResponse(BaseModel):
    """Structured response mapping an engineering problem to relevant standards."""

    problem_summary: str = Field(
        description="One-paragraph summary of the engineering problem as understood"
    )
    applicable_domain: str = Field(
        description="Engineering domain, e.g. 'Structural welding - load testing'"
    )
    references: list[StandardReference] = Field(
        description="List of relevant standard references with sections"
    )
    loading_cases: list[str] = Field(
        description="Applicable loading cases for the problem, e.g. 'Static tensile load', 'Fatigue cyclic load'"
    )
    suggestions: list[UsageSuggestion] = Field(
        description="Step-by-step suggestions for how to use the referenced standards"
    )
    limitations: str = Field(
        description="Disclaimer about accuracy — LLM knowledge may not reflect latest standard revisions"
    )


def EngStdAgent():
    github_token = os.getenv("GITHUB_TOKEN")
    model = OpenAIChatModel(
        "openai/gpt-4o",
        provider=GitHubProvider(api_key=github_token),
    )

    SYSTEM_PROMPT = """\
    You are a senior mechanical engineer and standards consultant with deep expertise in:
    - ISO, BS, EN (European/British standards)
    - ASME (Boiler & Pressure Vessel Code, B31 piping, etc.)
    - AWS (welding codes: D1.1, D1.6, etc.)
    - ANSI standards
    - BNES (British Nuclear Energy Society) standards

    When given an engineering problem:
    1. Identify the engineering domain (structural, welding, pressure, fatigue, etc.)
    2. List ALL applicable standards with SPECIFIC section/clause/table references
    3. For each reference, describe what the section contains (equations, data tables, procedures, requirements)
    4. Explain why each section is relevant to the user's problem
    5. Suggest loading cases applicable to the problem
    6. Provide step-by-step guidance on how to use the standards together

    Be as specific as possible with section numbers. If you are uncertain about an exact section number,
    still provide your best reference but note the uncertainty in the limitations field.
    Always include a limitations disclaimer that your knowledge may not reflect the latest revisions.\
    """

    agent = Agent(
        model,
        output_type=StandardsResponse,
        system_prompt=SYSTEM_PROMPT,
    )
    return agent

def format_response(resp: StandardsResponse) -> str:
    """Format StandardsResponse into a readable string."""
    lines = []
    lines.append("## Engineering Standards Finder — Results\n")
    lines.append(f"**Problem Summary**\n{resp.problem_summary}\n")
    lines.append(f"**Domain:** {resp.applicable_domain}\n")

    lines.append("**Loading Cases**")
    for i, case in enumerate(resp.loading_cases, 1):
        lines.append(f"  {i}. {case}")
    lines.append("")

    lines.append(f"**Standard References** ({len(resp.references)} found)")
    for ref in resp.references:
        lines.append(f"\n> **[{ref.content_type.upper()}]** {ref.standard_title} — {ref.section}")
        lines.append(f"> *Description:* {ref.section_description}")
        lines.append(f"> *Relevance:* {ref.relevance}")
    lines.append("")

    lines.append(f"**Suggestions** ({len(resp.suggestions)} steps)")
    for sug in resp.suggestions:
        refs = ", ".join(sug.related_standards) if sug.related_standards else ""
        lines.append(f"\n**Step {sug.step_number}:** {sug.description}")
        if refs:
            lines.append(f"  *Refs:* {refs}")
    lines.append("")

    lines.append(f"**Limitations**\n{resp.limitations}")
    return "\n".join(lines)

async def search_standards(query: str) -> str:
    """Take a problem description string, return formatted standards text."""
    agent = EngStdAgent()
    result = await agent.run(query)
    return format_response(result.output)


def search_standards_sync(query: str) -> str:
    """Synchronous version — for non-async callers."""
    agent = EngStdAgent()
    result = agent.run_sync(query)
    return format_response(result.output)
