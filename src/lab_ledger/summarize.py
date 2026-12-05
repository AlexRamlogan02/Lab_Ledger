import re

INTERPRETIVE_PATTERNS = (
    r"\bproves?\b",
    r"\bdemonstrates?\b",
    r"\bcauses?\b",
    r"\bstatistically significant\b",
    r"\bbest (?:model|method)\b",
)


def check_summary_boundary(summary: str) -> bool:
    lowered = summary.lower()
    return not any(re.search(pattern, lowered) for pattern in INTERPRETIVE_PATTERNS)


def build_mock_summary(
    status: str,
    code_diff: str,
    output_diff: str,
) -> str:
    code_changes = "Code changes are present." if code_diff.strip() else "No code changes."
    output_changes = (
        "Saved output changes are present."
        if output_diff.strip()
        else "No saved output changes."
    )
    summary = (
        f"This submission has execution status: {status}. "
        f"{code_changes} {output_changes}"
    )
    if not check_summary_boundary(summary):
        raise ValueError("Mock summary failed the descriptive-language boundary.")
    return summary
