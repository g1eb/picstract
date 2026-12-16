"""Broad categories for the gallery's filter chips.

Claude picks one while screening a paper (see classify.py). Papers screened before categories
existed get one from their free-text field via guess_category(), and admins can correct any.
"""

from django.db import models


class Category(models.TextChoices):
    COMPUTER_SCIENCE = "computer_science", "Computer Science"
    PHYSICS = "physics", "Physics & Astronomy"
    CHEMISTRY = "chemistry", "Chemistry"
    BIOLOGY = "biology", "Biology"
    MEDICINE = "medicine", "Medicine & Health"
    MIND = "mind", "Psychology & Neuroscience"
    EARTH = "earth", "Earth & Environment"
    MATHEMATICS = "mathematics", "Mathematics"
    ENGINEERING = "engineering", "Engineering"
    SOCIAL_SCIENCES = "social_sciences", "Social Sciences"
    OTHER = "other", "Other"


# Checked in order; the first word found in the field wins.
KEYWORDS = [
    (Category.MIND, ["neuro", "psycholog", "cognitive", "brain", "behavio"]),
    (Category.COMPUTER_SCIENCE, ["comput", "machine learning", "artificial intelligence", "software",
                                 "data science", "robot", "language model", "informatics"]),
    (Category.MEDICINE, ["medic", "clinic", "health", "oncolog", "cancer", "epidemiolog", "pharma",
                         "cardio", "surg", "patholog", "nursing"]),
    (Category.CHEMISTRY, ["chemi"]),
    (Category.PHYSICS, ["physic", "astro", "cosmolog", "quantum", "optic", "particle", "gravitation"]),
    (Category.EARTH, ["geo", "climat", "earth", "environment", "ocean", "atmospher", "ecolog"]),
    (Category.BIOLOGY, ["biolog", "genet", "genom", "bio", "zoolog", "botan", "microb", "immun"]),
    (Category.MATHEMATICS, ["math", "statistic", "probabilit"]),
    (Category.ENGINEERING, ["engineer", "material"]),
    (Category.SOCIAL_SCIENCES, ["econom", "social", "sociolog", "politic", "decision", "forecast",
                                "education", "linguist", "law", "history", "anthropolog", "finance"]),
]


def guess_category(field: str) -> str:
    field = field.lower()
    for category, words in KEYWORDS:
        if any(word in field for word in words):
            return category.value
    return Category.OTHER.value
