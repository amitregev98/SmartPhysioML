// =====================================================================
// rl.js — Dyna-Q (JavaScript port of backend/rl/q_learning.py + backend/rl/dyna_q.py)
// ---------------------------------------------------------------------
// After every real interaction (s, a, r, s'):
//   1. Direct Q-Learning:
//        y = r                                   if the step is terminal
//        y = r + γ · max_{a' ∈ M(s')} Q(s', a')   otherwise (continue or truncated)
//        Q(s, a) ← Q(s, a) + α · (y − Q(s, a))
//   2. Model update:  Model(s, a) ← (r, s', M(s'), terminal, truncated)   (LAST_OBSERVATION)
//   3. Planning: n times — pick an already observed pair (s, a) uniformly at random
//      and apply exactly the same update to it from the model.
//
// M = action mask (a boolean per action): only permitted actions are chosen and used in the max.
// Action selection: ε-greedy (random among permitted actions with probability ε, else the best; ties → random).
// The agent does not know what the actions mean — only numbers and masks, as in Python.
// Tests: tests/logic.test.mjs replays a Dyna-Q trace computed in Python (golden) value by value.
// =====================================================================

const key = (s, a) => s * 1000 + a;

export class DynaQAgent {
  /**
   * @param o.nStates, o.nActions   table size
   * @param o.learningRate (α), o.discount (γ), o.planningSteps (n)
   * @param o.q   initial Q-table (array of rows), e.g. the pre-trained table
   * @param o.random  random number generator (default Math.random)
   */
  constructor(o) {
    this.nStates = o.nStates;
    this.nActions = o.nActions;
    this.alpha = o.learningRate;
    this.gamma = o.discount;
    this.planningSteps = o.planningSteps;
    this.random = o.random || Math.random;
    this.q = o.q ? o.q.map((row) => Float64Array.from(row)) : Array.from({ length: o.nStates }, () => new Float64Array(o.nActions).fill(o.initialQ ?? 0));
    if (this.q.length !== this.nStates || this.q.some((r) => r.length !== this.nActions)) throw new Error("Q-table shape mismatch");
    this.model = new Map();        // key(s,a) → outcome
    this.observedPairs = [];       // [s, a] in order of first observation
    this.realSteps = o.realSteps ?? 0;
    this.planningUpdates = o.planningUpdates ?? 0;
  }

  _checkMask(mask) {
    if (!Array.isArray(mask) || mask.length !== this.nActions) throw new Error(`mask must have ${this.nActions} entries`);
    if (!mask.some(Boolean)) throw new Error("empty action mask");
  }

  _randInt(n) { return Math.floor(this.random() * n); }

  /** ε-greedy among the permitted actions. */
  selectAction(s, mask, epsilon) {
    this._checkMask(mask);
    const u = this.random();
    const allowed = mask.flatMap((m, a) => (m ? [a] : []));
    if (u < epsilon) return { action: allowed[this._randInt(allowed.length)], explored: true };
    const row = this.q[s];
    const best = Math.max(...allowed.map((a) => row[a]));
    const ties = allowed.filter((a) => row[a] === best);
    return { action: ties.length === 1 ? ties[0] : ties[this._randInt(ties.length)], explored: false };
  }

  /** The best action (deterministic: lowest index among ties), for reporting. */
  greedyAction(s, mask) {
    this._checkMask(mask);
    const row = this.q[s];
    let best = -Infinity, arg = -1;
    mask.forEach((m, a) => { if (m && row[a] > best) { best = row[a]; arg = a; } });
    return arg;
  }

  /** y = r if terminal, else y = r + γ·max_{a'∈M(s')} Q(s', a'). */
  tdTarget(r, s2, mask2, terminal, truncated) {
    if (terminal && truncated) throw new Error("terminal and truncated are mutually exclusive");
    if (terminal) return r;
    this._checkMask(mask2);
    const row = this.q[s2];
    let v = -Infinity;
    mask2.forEach((m, a) => { if (m && row[a] > v) v = row[a]; });
    return r + this.gamma * v;
  }

  /** One TD update of (s, a). Returns δ = y − Q(s, a). */
  update(s, a, r, s2, mask2, terminal, truncated) {
    const y = this.tdTarget(r, s2, mask2, terminal, truncated);
    const old = this.q[s][a];
    const next = old + this.alpha * (y - old);
    if (!Number.isFinite(next)) throw new Error("Q update produced a non-finite value");
    this.q[s][a] = next;
    return y - old;
  }

  /** Learning from one real interaction: direct update → model update → planning. */
  learn(s, a, r, s2, mask2, { terminal, truncated }) {
    this.update(s, a, r, s2, mask2, terminal, truncated);
    this.realSteps += 1;
    const outcome = { r, s2, mask2: terminal || !mask2 ? null : mask2.slice(), terminal, truncated };
    const k = key(s, a);
    if (!this.model.has(k)) this.observedPairs.push([s, a]);
    this.model.set(k, outcome); // LAST_OBSERVATION: the latest outcome replaces the previous one
    this.plan(this.planningSteps);
  }

  /** One planning update of an already observed pair. */
  planPair(s, a) {
    const o = this.model.get(key(s, a));
    if (!o) throw new Error(`pair (${s}, ${a}) was never observed`);
    const delta = this.update(s, a, o.r, o.s2, o.mask2, o.terminal, o.truncated);
    this.planningUpdates += 1;
    return delta;
  }

  /** n planning updates on pairs drawn uniformly at random from the observed pairs. */
  plan(steps) {
    if (steps > 0 && !this.observedPairs.length) throw new Error("cannot plan: the model is empty");
    for (let i = 0; i < steps; i++) {
      const [s, a] = this.observedPairs[this._randInt(this.observedPairs.length)];
      this.planPair(s, a);
    }
  }

  // ---------- Saving and loading (for Firebase) ----------
  /**
   * Compact state for saving: rounded Q, and the model as a flat array of rows of length 6:
   * [s, a, r, s2, maskBits, flags, s, a, ...]. (Firestore does not store nested arrays.)
   */
  toJSON() {
    const bits = (mask) => (mask ? mask.reduce((b, m, i) => b | (m ? 1 << i : 0), 0) : -1);
    return {
      v: 1,
      q: this.q.flatMap((row) => Array.from(row, (x) => Math.round(x * 1e6) / 1e6)),
      model: this.observedPairs.flatMap(([s, a]) => {
        const o = this.model.get(key(s, a));
        return [s, a, o.r, o.s2, bits(o.mask2), (o.terminal ? 1 : 0) | (o.truncated ? 2 : 0)];
      }),
      realSteps: this.realSteps,
      planningUpdates: this.planningUpdates,
    };
  }

  static fromJSON(data, settings) {
    const n = settings.nActions;
    const q = Array.from({ length: settings.nStates }, (_, s) => data.q.slice(s * n, s * n + n));
    const agent = new DynaQAgent({ ...settings, q, realSteps: data.realSteps, planningUpdates: data.planningUpdates });
    const flat = data.model || [];
    for (let i = 0; i + 6 <= flat.length; i += 6) {
      const [s, a, r, s2, maskBits, flags] = flat.slice(i, i + 6);
      const mask2 = maskBits < 0 ? null : Array.from({ length: n }, (_, i) => !!(maskBits & (1 << i)));
      agent.observedPairs.push([s, a]);
      agent.model.set(key(s, a), { r, s2, mask2, terminal: !!(flags & 1), truncated: !!(flags & 2) });
    }
    return agent;
  }
}
