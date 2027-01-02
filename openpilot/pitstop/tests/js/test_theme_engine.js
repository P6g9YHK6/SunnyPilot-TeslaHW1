// node openpilot/pitstop/tests/js/test_theme_engine.js : the theme engine's rules and drive events
const assert = require('assert');
const PSExpr = require('../../static/theme-engine/expr.js');
const PSEvents = require('../../static/theme-engine/events.js');

// rules
const s = { onroad: true, engaged: false, speed: 12, alert: { severity: 3 }, gear: 'drive', nav: { active: true } };
const yes = ['onroad', '!engaged', 'speed > 10', 'alert.severity >= 3', "gear == 'drive'", 'onroad && (engaged || nav.active)', 'missing == null'];
const no = ['engaged', 'speed < 10', 'alert.severity == 2', 'missing.deep > 1', "gear != 'drive'"];
for (const r of yes) assert.strictEqual(PSExpr.compile(r)(s), true, r);
for (const r of no) assert.strictEqual(PSExpr.compile(r)(s), false, r);
for (const bad of ['a +', 'a = 1', '(a', 'constructor.constructor("x")()', 'a; b']) assert.throws(() => PSExpr.compile(bad), bad);
assert.strictEqual(PSExpr.compile('constructor')({}), false);  // own properties only

// events
function snap(o) {
  return Object.assign({ now: 0, online: true, metric: true, onroad: true, engaged: false, override: false, gear: 'drive', speed: 20,
    setSpeed: null, limit: null, alert: null, mads: false, follow: false, blinkerL: false, blinkerR: false, bsmL: false, bsmR: false,
    lead: { present: false, dRel: null, vRel: null }, nav: { destination: null, instruction: null, routeKey: '' },
    device: { hot: false } }, o);
}
function run(frames) {
  const mem = {}, got = [];
  let prev = null;
  for (const f of frames) { got.push(...PSEvents.detect(prev, snap(f), mem).map(e => e.id)); prev = snap(f); }
  return got;
}
assert.deepStrictEqual(run([{ onroad: false, gear: 'park', speed: 0 }, { onroad: true, gear: 'drive' }]), ['car_on', 'gear_drive']);
assert.deepStrictEqual(run([{}, { engaged: true }, { engaged: true }, { engaged: false }]), ['engage', 'disengage']);
const alert = { text1: 'A', text2: 'B', severity: 3, text: 'A: B', status: 'critical' };
assert.deepStrictEqual(run([{}, { alert }, { alert }, { alert: null }, { alert }]), ['alert_critical', 'alert_critical']);
// lead: 20 m at 20 m/s is a 1 s gap, closing; warned once until the gap opens again
const close = { lead: { present: true, dRel: 20, vRel: -3 } }, far = { lead: { present: true, dRel: 60, vRel: 0 } };
assert.deepStrictEqual(run([{}, close, close, far, close]), ['lead_close', 'lead_close']);
// speed limit: the first one seen is not announced, later changes are; over by 10% for 5 s once
const lim = { limit: 13.89 };
assert.deepStrictEqual(run([{ ...lim, speed: 10 }, { limit: 22.22, speed: 10 }]), ['limit_new']);
assert.deepStrictEqual(run([{ ...lim, speed: 10, now: 0 }, { ...lim, speed: 16, now: 1 }, { ...lim, speed: 16, now: 7 }, { ...lim, speed: 16, now: 9 }]), ['limit_over']);
// navigation
const dest = { name: 'X', latitude: 1, longitude: 2 };
const nav = (d, left) => ({ destination: dest, instruction: { distance: d, text: 'Right', type: 'turn', modifier: 'right', distanceLeft: left }, routeKey: 'r' });
assert.deepStrictEqual(run([{}, { nav: nav(900, 5000) }, { nav: nav(250, 4000) }, { nav: nav(250, 3990) }, { nav: nav(40, 3900) }]),
  ['dest_set', 'turn_soon', 'turn_now']);
const last = (d, left) => ({ ...nav(d, left), instruction: { ...nav(d, left).instruction, type: 'arrive' } });
assert.deepStrictEqual(run([{ nav: last(2000, 2000) }, { nav: last(200, 200) }, { nav: last(10, 20), speed: 1 }, { nav: { destination: null } }]),
  ['arriving', 'arrived', 'dest_cleared']);
assert.deepStrictEqual(run([{ nav: nav(500, 900) }, { nav: { ...nav(500, 900), routeKey: 'other' } }]), ['reroute']);
assert.deepStrictEqual(run([{}, { nav: { ...nav(900, 900), destination: { ...dest, source: 'tesla' } } }]), ['dest_from_tesla']);
// blinkers and blind spot
assert.deepStrictEqual(run([{ engaged: true }, { engaged: true, blinkerL: true, bsmL: true }]), ['lane_change', 'blind_spot']);
// connection and chatter
assert.deepStrictEqual(run([{ engaged: true }, { online: false, engaged: true }, { online: true, engaged: true }]), ['link_lost', 'link_back']);
const mem = { chatterS: 10 };
PSEvents.detect(null, snap({ engaged: true, now: 0 }), mem);
assert.deepStrictEqual(PSEvents.detect(snap({ engaged: true }), snap({ engaged: true, now: 11 }), mem).map(e => e.id), ['idle_chatter']);
assert.strictEqual(PSEvents.opening(new Date(2027, 0, 1, 8)).id, 'open_morning');
assert.strictEqual(PSEvents.opening(new Date(2027, 0, 1, 2)).id, 'open_night');
console.log('theme engine: ok');
