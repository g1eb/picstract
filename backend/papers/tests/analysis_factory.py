"""A plausible model answer for the TEI produced by tei_factory.make_tei()."""

from papers.analysis import Analysis

QUOTE = "Sleep deprivation reduced recall in the maze task compared with rested controls."


def panel(headline="Does sleep help memory?", caption="Mice that slept remembered the maze better.",
          quote=QUOTE, key_points=None):
    return {
        "headline": headline,
        "caption": caption,
        "key_points": key_points if key_points is not None else ["Mice learned a maze", "Some slept, some did not"],
        "evidence": [{"quote": quote, "section": "Results"}],
        "scene": "A cartoon mouse dozing in a cozy maze while another paces, wide awake.",
    }


def make_analysis(**overrides) -> Analysis:
    data = {
        "one_liner": "Sleep helps mice remember mazes.",
        "why": panel(),
        "how": panel(headline="Mazes, naps and no naps"),
        "what": panel(headline="Rested mice remember more"),
        "numbers": [],
        "limitations": ["Only mice were studied."],
        "visual_style": "Soft night-time blues, one curious mouse in every panel.",
    }
    data.update(overrides)
    return Analysis(**data)
