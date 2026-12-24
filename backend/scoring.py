"""HumanShield MVP skill weights and readiness bands."""

WEIGHTS = {
    "verification": 20, "credential": 20, "manipulation": 15,
    "pressure": 15, "redflag": 10, "decision": 10, "reasoning": 10,
}


def weighted_score(answers):
    # Average repeated observations first. Untested skills carry no penalty.
    groups = {}
    for answer in answers:
        groups.setdefault(answer["skill"], []).append(answer["safe"])
    earned = sum(WEIGHTS[key] * sum(values) / len(values)
                 for key, values in groups.items())
    return round(100 * earned / sum(WEIGHTS[key] for key in groups))


def level(score):
    for threshold, name in [(90, "HumanShield Expert"), (75, "Strong"),
                            (60, "Developing"), (40, "Needs Training")]:
        if score >= threshold:
            return name
    return "Vulnerable"
