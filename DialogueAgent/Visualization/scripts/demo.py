"""Handwritten fictional example for the viewer. No research records or model calls."""

INDEX = dict(id="fictional-runtime", fictional=True, scene="visit", slot="duration",
             value=90, release="repair", disclosure=5, count=7, outcome="accepted")
FILMS = [
    dict(id="forecast", title="The Lost Forecast", position=1, runtime=112, genres=["Comedy"]),
    dict(id="drizzle", title="Drizzle FM", position=2, runtime=78, genres=["Comedy"]),
]
TURNS = [
    ("user", "A few friends are coming over. Can you pick a movie for us?"),
    ("recommender", "What are you in the mood for?"),
    ("user", "We got soaked on the way home. We could use a laugh."),
    ("recommender", "Try “The Lost Forecast”, a 112-minute comedy about a weather reporter who loses the sun."),
    ("user", "Wait, one of us has to catch the last train. We only have 90 minutes."),
    ("recommender", "How about “Drizzle FM”? It’s a 78-minute comedy about two radio hosts who accidentally cancel summer."),
    ("user", "Perfect. That leaves us time to walk to the station."),
]
DETAIL = dict(
    INDEX,
    turns=[dict(role=role, text=text) for role, text in TURNS],
    candidates=FILMS,
    offers=[dict(turn=4, id="forecast"), dict(turn=6, id="drizzle")],
    decisions=[dict(turn=4, actual=dict(id="forecast")),
               dict(turn=6, actual=dict(id="drizzle"), masked=dict(id="forecast"))],
)
# Only facts stated in the dialogue. Signal 2 marks a confirmed match.
STATE = dict(available=False, events=[], updates=[
    dict(turn=4, offer=4, facts=dict(genre="Comedy", runtime=112)),
    dict(turn=6, offer=6, facts=dict(genre="Comedy", runtime=78), signal=2),
])
ROUTES = {"/api/cases": [INDEX], "/api/cases/fictional-runtime": DETAIL,
          "/api/cases/fictional-runtime/state": STATE}
