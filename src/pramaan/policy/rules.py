"""Policy language rules."""

FORBIDDEN_PHRASES: tuple[str, ...] = (
    "buy now",
    "guaranteed",
    "multibagger",
    "sure shot",
    "target price",
    "risk-free",
    "assured returns",
)

REQUIRED_DISCLOSURES: tuple[str, ...] = ("not investment advice", "paper")

SAFE_DISCLOSURE = "Paper trading only. Research and education, not investment advice."
