import json, os, common
agent = common.load_agent()
st = agent.STYLES[0]
print("field.json present in bot/:", os.path.exists(os.path.join(common.ROOT, "bot", "field.json")))
print("3 hole cards -> eq_vs_range returns fallback:", agent.eq_vs_range(("As", "Kd", "7c"), 20.0, -1.0), "| 2 cards:", agent.eq_vs_range(("As", "Kd"), 20.0, -1.0))
print("hand_strength 3 cards vs 1:", agent.hand_strength(("As", "Kd", "7c"), 1))
print("no field: _fold_prob behind=0 ->", agent._fold_prob(st, 0, "<=8"), " behind=2 ->", agent._fold_prob(st, 2, "<=8"))
d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "v5_field_theirs.json")))
agent._apply_field(d)      # in-memory only
print("after _apply_field(mixed300): ALLFOLD", agent._F_ALLFOLD, "\n FOLD1", {k: round(v, 4) for k, v in agent._F_FOLD1.items()}, "\n CALLER", agent._F_CALLER, "SHOVER", agent._F_SHOVER)
print(" call_range flags:", d["call_range"].get("flags"))
for b in range(0, 8): print("  behind", b, "fold_prob", [round(agent._fold_prob(st, b, k)[0], 3) for k in ("<=5", "<=8", "<=12")])
