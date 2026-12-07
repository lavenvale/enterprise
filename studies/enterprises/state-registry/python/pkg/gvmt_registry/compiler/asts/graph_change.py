"""Canonical vocabulary for checked corporate graph proposals."""

QUESTIONS = {
    "identity": "Does each party resolve to a distinct legal identity or a reviewed alias?",
    "kind": "Which legal or economic relationship does the source establish?",
    "direction": "Which parties have which roles, and which edge directions follow?",
    "date": "When did the change take effect, not merely when was it announced?",
    "continuity": "Which legal entities continued, were absorbed, or became independent?",
    "evidence": "Which dated official or primary record supports the entities and the event?",
    "conflicts_and_frontier": "Is this a duplicate or conflicting assertion, and which discovered parties must be reviewed next?",
}
ACTIONS = frozenset({"add_node", "alias", "edge", "merge", "separation"})
DIRECTION = {
    "ownership": ("owner", "owned"),
    "acquisition": ("acquirer", "acquired"),
    "divestiture": ("seller", "divested"),
    "succeeds": ("predecessor", "successor"),
    "trust-breakup": ("predecessor", "successor"),
    "subsidiary": ("parent", "subsidiary"),
    "division": ("parent", "division"),
}
MERGER = ("absorbed", "survivor")
SEPARATION = ("parent", "independent_successor")
