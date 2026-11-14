"""Experiment (e): an upper bound on simple in-table adaptation. The hero is
told every seat's true bot type (state.lab_types, lab only) and adapts two
things before the flop:
  steal  - open any two cards when the chance that everyone left folds to a
           raise is high enough to profit outright;
  shove  - use the true chance each remaining seat folds to an all-in in place
           of the single fold_to_shove guess.
A real bot would have to estimate these from the action feed, so its gain is
smaller than what this measures."""
import zoo
from zoo import agent, fake_sdk, Action

# Chance each type folds to a normal open-raise / to an all-in (from zoo rules).
FOLD_RAISE = dict(inactive=1.0, nit=0.95, generic_ai=0.88, tag_plus=0.86, maniac=0.60,
                  station=0.50, shover=0.80, ours_baseline=0.88, ours_aggressive=0.88, hero=0.88)
FOLD_SHOVE = dict(inactive=1.0, nit=0.974, generic_ai=0.96, tag_plus=0.88, maniac=0.75,
                  station=0.72, shover=0.80, ours_baseline=0.90, ours_aggressive=0.90, hero=0.90)


class OracleAgent(fake_sdk.Agent):
    def __init__(self, params):
        params = dict(params)
        self.steal = params.pop("_steal", True)
        self.shove = params.pop("_shove", True)
        self.steal_min = params.pop("_steal_min", 0.70)
        self.base = dict(zoo.BASELINE, **params)

    def act(self, state, memory):
        try:
            st = self.base
            if not state.board:
                types = state.lab_types
                me = state.seat
                pr = ps = 1.0
                k = 0
                for s in state.seats:
                    if s.seat != me and s.status == "active" and s.stack > 0:
                        pr *= FOLD_RAISE[types[s.seat]]
                        ps *= FOLD_SHOVE[types[s.seat]]
                        k += 1
                if k:
                    st = dict(st)
                    if self.shove:
                        st["fold_to_shove"] = ps ** (1.0 / k)
                        if ps > 0.8:
                            st["shove_max"] = 1.0
                    if self.steal and pr > self.steal_min:
                        st["open_base"] = 1.0
            return agent._decide(state, agent.Style(name="oracle", **st)), memory
        except Exception:
            try:
                return agent._fallback(state), memory
            except Exception:
                return Action.fold(), memory
