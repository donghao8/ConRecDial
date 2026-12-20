"""Reconstruct the controlled user's choices without loading an engine on replay.

At build time and in the generation worker we use the original scoring and
question policies. Only selected aggregate contributions leave this module.
The read path below is deliberately limited to the Python standard library.
"""

import math


QUESTION_KEYS = ("actor", "director", "plot", "runtime")
OPEN = ("below", "close", "sample")
CLOSED = ("budget", "veto", "sufficient")


def _checks(record, condition, offer, heard):
    """V212.Harness.dialogue.play freezes checks *before* the question."""
    from V212.Harness.dialogue import sayable

    if not condition:
        return []
    if record["turn"]:
        return [(sayable(condition), offer["signal"])]
    if condition["strength"] != "hard":
        return []
    signal = 0
    if condition["slot"] == "duration" and heard.get("runtime"):
        signal = 2 if heard["runtime"] <= condition["value"] else -1
    return [(sayable(condition), signal)]


def _snapshot(person, heard, checks, decision):
    from V211.UserSim import taste as old
    from V212.UserSim.choice import content_level

    # The two columns in the attribute chart exclude rating and the two extra
    # semantic plot dimensions. Apply the personal weights before summing.
    x, _ = person.inputs(heard)
    weighted = x[0] * person.model["personal"]
    starts = [old.BASE + i * len(old.CHANNELS) for i, name in enumerate(old.SLOTS)
              if name != "rating" and name in heard]
    def contribution(channel):
        col = old.CHANNELS.index(channel)
        return sum(float(weighted[start + col]) for start in starts)

    long, recent = contribution("stars"), contribution("recent")
    fit = float(decision["fit"]["fit"])
    level = content_level(heard)
    supported = any(c.get("action") != "clarify" and z == 2 for c, z in checks)
    eligible = bool(level or heard.get("genre") or supported) and not decision["veto"]
    return dict(long=round(long, 9), recent=round(recent, 9),
                other=round(fit - long - recent, 9), fit=round(fit, 9),
                adjustment=(decision["utility"] - decision["components"]["fit"]) / 1000,
                score=decision["utility"] / 1000, cutoff=decision["threshold"] / 1000,
                margin=decision["margin"], veto=decision["veto"], eligible=eligible,
                level=level, accepted=decision["accept"])


def _inquiry(profile, heard, seed, index, cursor, decision):
    from V211.UserSim.policy import inquire
    from V212.Harness.core import CFG, at

    # Keep the original order of short-circuits and use the same step seed,
    # including when a reconsidered first recommendation consumed step 1.
    if cursor // 2 >= CFG["max_replies"] - (CFG["max_offers"] - index):
        gate = "budget"
    elif decision["veto"]:
        gate = "veto"
    elif not decision["accept"]:
        gate = "below"
    elif decision["margin"] < .2:
        gate = "close"
    elif at(seed, index, "check") % 3 == 0:
        gate = "sample"
    else:
        gate = "sufficient"
    field, values, override = None, {}, False
    if gate in OPEN:
        field, values = inquire(profile, heard, set(), seed, index, decision["margin"])
        override = at(seed, index, "opinion") % 9 == 0
        if override:
            field = "rating"
    return dict(gate=gate, field=field, override=override,
                values={k: round(float(v), 9) for k, v in values.items()})


def reconstruct(profile, record, seed, condition):
    """Replay every real decision and fail closed on divergence from the trace."""
    from V212.UserSim.choice import decide

    process = []
    for index, offer in enumerate(record["offers"], 1):
        if offer["outcome"] == "reconsidered":
            continue
        start = offer["turn"]
        cursor = 6 if start == 4 and record["turn"] == 5 else start
        questions = offer["questions"]
        if len(questions) > 1:
            raise ValueError("The number of follow-up questions exceeds the V2.12 limit.")
        question = questions[0] if questions else None
        # The trace stores the final heard set. A question can only add a new
        # field. Preserve any preceding VERIFY replacements for duration/genre.
        heard = offer["heard"].copy()
        if question and question["known"]:
            heard.pop(question["key"])
        checks = _checks(record, condition, offer, heard)
        decision = decide(profile, heard, checks, index)
        before = _snapshot(profile["person"], heard, checks, decision)
        inquiry = _inquiry(profile, heard, seed, index, cursor, decision)
        if inquiry["field"] != (question["key"] if question else None):
            raise ValueError("The reconstructed follow-up question differs from the recorded question.")
        item = dict(offer=start, index=index, turn=cursor + 1, before=before, inquiry=inquiry)
        if question:
            decision = decide(profile, offer["heard"], checks, index)
            item["after"] = _snapshot(profile["person"], offer["heard"], checks, decision)
            if question["flip"] != (before["accepted"] != decision["accept"]):
                raise ValueError("The reconstructed effect of the follow-up question differs from the recorded effect.")
        if (any(decision[k] != v for k, v in offer["choice"].items())
                or decision["accept"] != (offer["outcome"] == "ACCEPT")):
            raise ValueError("The reconstructed user choice differs from the recorded choice.")
        process.append(item)
    return process


def _number(value):
    if type(value) not in (float, int) or not math.isfinite(value):
        raise ValueError("Invalid numerical value in the decision record.")
    return value


def _read_snapshot(data):
    # Never forward arbitrary fields (especially raw model data or checks)
    # from a local cache, even when its version and input hashes match.
    result = {k: _number(data[k]) for k in
              ("long", "recent", "other", "fit", "adjustment", "score", "cutoff", "margin")}
    for key in ("eligible", "veto", "accepted"):
        if type(data[key]) is not bool:
            raise ValueError("Invalid decision flag.")
        result[key] = data[key]
    if type(data["level"]) is not int or data["level"] not in (0, 1, 2):
        raise ValueError("Invalid content level.")
    result["level"] = data["level"]
    if (abs(result["long"] + result["recent"] + result["other"] - result["fit"]) > 3e-9
            or result["adjustment"] not in (-.75, -.09, 0)
            or abs(result["fit"] + result["adjustment"] - result["score"]) > .000501
            or abs(result["score"] - result["cutoff"] - result["margin"]) > 1e-9
            or result["veto"] and result["eligible"]
            or result["accepted"] != (result["eligible"] and result["margin"] >= 0)):
        raise ValueError("The decision scores are inconsistent.")
    return result


def validated(rows, events, updates, through):
    """Join to authoritative local turns before exposing any cached fields."""
    starts = [u["offer"] for u in updates if u["turn"] == u["offer"]]
    questions = {e["offer"]: e for e in events if e["type"] == "question"}
    choices = [e for e in events if e["type"] == "choice"]
    result = []
    for item, choice in zip(rows, choices, strict=True):
        offer = choice["offer"]
        index = starts.index(offer) + 1
        question = questions.get(offer)
        turn = (question or choice)["turn"]
        if (item["offer"], item["index"], item["turn"]) != (offer, index, turn):
            raise ValueError("The decision turn does not match the dialogue.")
        if through is not None and turn > through:
            continue
        q = item["inquiry"]
        gate, field, override = q["gate"], q["field"], q["override"]
        if (gate not in OPEN + CLOSED or type(override) is not bool
                or field != (question and question["field"]) or override != (field == "rating")
                or gate in CLOSED and field is not None or not isinstance(q["values"], dict)):
            raise ValueError("The follow-up branch does not match the dialogue.")
        expected = set(QUESTION_KEYS) if gate in OPEN else set()
        for u in updates:
            if u["offer"] == offer and u["turn"] < turn:
                expected.difference_update(u["facts"])
        if set(q["values"]) != expected:
            raise ValueError("The follow-up topic does not match the dialogue.")
        inquiry = dict(gate=gate, field=field, override=override,
                       values={k: _number(v) for k, v in q["values"].items()})
        row = dict(offer=offer, index=index, turn=turn,
                   before=_read_snapshot(item["before"]), inquiry=inquiry)
        if through is None or choice["turn"] <= through:
            if question:
                row["after"] = _read_snapshot(item["after"])
            final = row.get("after", row["before"])
            if any(final[k] != choice[k] for k in ("accepted", "margin", "veto")):
                raise ValueError("The choice differs from the original record.")
        result.append(row)
    return result
