/* ============ THEME ENGINE: RULES ============
 * The small language of a theme's state rules ("when"): paths into the snapshot, numbers, 'text', true, false,
 * null, ! && || == != < > <= >= and parentheses. Example: "onroad && !engaged && speed > 5".
 * Compiled once to a function; no eval, nothing but reads from the snapshot. */
const PSExpr = (function () {
  const TOKEN = /\s*(?:(\d+(?:\.\d+)?)|('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")|([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*)|(&&|\|\||==|!=|<=|>=|[!<>()]))/y;

  function tokenize(src) {
    const out = [];
    TOKEN.lastIndex = 0;
    let pos = 0;
    while (pos < src.length) {
      if (/^\s*$/.test(src.slice(pos))) break;
      TOKEN.lastIndex = pos;
      const m = TOKEN.exec(src);
      if (!m) throw new Error(`can't read "${src.slice(pos, pos + 12)}"`);
      pos = TOKEN.lastIndex;
      if (m[1] !== undefined) out.push({ t: 'lit', v: parseFloat(m[1]) });
      else if (m[2] !== undefined) out.push({ t: 'lit', v: m[2].slice(1, -1).replace(/\\(.)/g, '$1') });
      else if (m[3] !== undefined) {
        const w = m[3];
        if (w === 'true' || w === 'false') out.push({ t: 'lit', v: w === 'true' });
        else if (w === 'null') out.push({ t: 'lit', v: null });
        else out.push({ t: 'path', v: w.split('.') });
      } else out.push({ t: 'op', v: m[4] });
    }
    return out;
  }

  function lookup(obj, parts) {
    let v = obj;
    for (const p of parts) {
      if (v === null || v === undefined || typeof v !== 'object' || !Object.prototype.hasOwnProperty.call(v, p)) return undefined;
      v = v[p];
    }
    return v;
  }

  function compile(src) {
    const toks = tokenize(String(src || 'false'));
    let i = 0;
    const peek = () => toks[i];
    const isOp = v => toks[i] && toks[i].t === 'op' && toks[i].v === v;
    function expect(v) { if (!isOp(v)) throw new Error(`expected ${v}`); i++; }

    function primary() {
      const tk = peek();
      if (!tk) throw new Error('rule ends too early');
      if (isOp('(')) { i++; const e = or(); expect(')'); return e; }
      if (isOp('!')) { i++; const e = primary(); return s => !e(s); }
      i++;
      if (tk.t === 'lit') return () => tk.v;
      if (tk.t === 'path') return s => lookup(s, tk.v);
      throw new Error(`unexpected ${tk.v}`);
    }
    function compare() {
      const a = primary();
      const tk = peek();
      if (tk && tk.t === 'op' && ['==', '!=', '<', '>', '<=', '>='].includes(tk.v)) {
        i++;
        const b = primary();
        switch (tk.v) {
          case '==': return s => a(s) == b(s);  // eslint-disable-line eqeqeq
          case '!=': return s => a(s) != b(s);  // eslint-disable-line eqeqeq
          case '<': return s => num(a(s)) < num(b(s));
          case '>': return s => num(a(s)) > num(b(s));
          case '<=': return s => num(a(s)) <= num(b(s));
          default: return s => num(a(s)) >= num(b(s));
        }
      }
      return a;
    }
    function and() { let e = compare(); while (isOp('&&')) { i++; const l = e, r = compare(); e = s => !!l(s) && !!r(s); } return e; }
    function or() { let e = and(); while (isOp('||')) { i++; const l = e, r = and(); e = s => !!l(s) || !!r(s); } return e; }

    const fn = or();
    if (i !== toks.length) throw new Error(`unexpected ${toks[i].v}`);
    return s => { try { return !!fn(s); } catch { return false; } };
  }

  function num(v) { return typeof v === 'number' ? v : (v === null || v === undefined || v === '' ? NaN : Number(v)); }

  return { compile, lookup };
})();

if (typeof module !== 'undefined') module.exports = PSExpr;
