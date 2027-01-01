/* ============ THEME ENGINE: DRIVE EVENTS ============
 * Turns successive snapshots (see engine.js psSnapshot) into named events a theme maps to voice lines.
 * Each event carries a plain status text, shown when the theme has no clip for it, and a default priority.
 * detect(prev, cur, mem) is pure apart from mem, the detector's own memory, so it can be tested with node. */
const PSEvents = (function () {
  const PRIORITY = {
    alert_critical: 10, lead_close: 7, alert_warning: 6, override: 5, blind_spot: 5, limit_over: 4, engage: 4, disengage: 4,
    turn_now: 4, turn_soon: 3, arriving: 3, arrived: 3, reroute: 3, dest_set: 3, dest_from_tesla: 3, dest_cleared: 2,
    car_on: 3, car_off: 3, hot_device: 6, link_lost: 5, link_back: 2, alert_info: 2, limit_new: 2, set_speed_follow: 2,
    lane_change: 2, mads_on: 2, mads_off: 2, gear_drive: 1, gear_reverse: 2, gear_park: 1,
    open_morning: 2, open_afternoon: 2, open_evening: 2, open_night: 2, idle_chatter: 0,
  };
  const IDS = Object.keys(PRIORITY);
  const LEAD_GAP_S = 1.2, LEAD_RESET_GAP_S = 2.0, LEAD_MIN_SPEED = 5;
  const OVER_FACTOR = 1.1, OVER_HOLD_S = 5;
  const TURN_SOON_M = 300, TURN_NOW_M = 60, ARRIVING_M = 300, ARRIVED_M = 30;
  const LANE_CHANGE_MIN_SPEED = 12;
  const CHATTER_S = 600;

  function speedText(ms, metric) {
    if (ms === null || ms === undefined || Number.isNaN(ms)) return '';
    return `${Math.round(ms * (metric ? 3.6 : 2.2369363))} ${metric ? 'km/h' : 'mph'}`;
  }
  function distText(m, metric) {
    if (m === null || m === undefined) return '';
    if (metric) return m >= 1000 ? `${(m / 1000).toFixed(m >= 10000 ? 0 : 1)} km` : `${Math.round(m / 10) * 10} m`;
    const mi = m / 1609.344;
    return mi >= 0.2 ? `${mi.toFixed(mi >= 10 ? 0 : 1)} mi` : `${Math.round(m * 3.28084 / 50) * 50} ft`;
  }

  function opening(date) {
    const h = date.getHours();
    const id = h >= 5 && h < 12 ? 'open_morning' : h >= 12 && h < 18 ? 'open_afternoon' : h >= 18 && h < 23 ? 'open_evening' : 'open_night';
    const word = { open_morning: 'Good morning.', open_afternoon: 'Good afternoon.', open_evening: 'Good evening.', open_night: 'Good night.' }[id];
    return ev(id, word);
  }

  function ev(id, text, data) {
    return { id, text: text || '', priority: PRIORITY[id] ?? 2, data: data || null };
  }

  function detect(prev, cur, mem) {
    const out = [];
    const now = cur.now;
    const push = (id, text, data) => { out.push(ev(id, text, data)); };
    if (!prev) {
      // the opening snapshot only seeds the memory: what is already there when the page opens is not news
      mem.lastEventAt = now;
      mem.alertKey = cur.alert ? `${cur.alert.text1}|${cur.alert.text2}` : '';
      if (cur.limit) mem.limitShown = Math.round(cur.limit * (cur.metric ? 3.6 : 2.2369363));
      return out;
    }
    const metric = cur.metric;

    if (prev.online !== cur.online) push(cur.online ? 'link_back' : 'link_lost', cur.online ? 'Connection back.' : 'Connection to the comma lost.');
    if (!cur.online) return out;

    if (prev.onroad !== cur.onroad) push(cur.onroad ? 'car_on' : 'car_off', cur.onroad ? 'Car on.' : 'Car off.');

    if (cur.gear && prev.gear !== cur.gear) {
      if (cur.gear === 'drive') push('gear_drive', 'Drive.');
      else if (cur.gear === 'reverse') push('gear_reverse', 'Reverse.');
      else if (cur.gear === 'park') push('gear_park', 'Park.');
    }

    if (cur.onroad && prev.onroad) {
      if (!prev.engaged && cur.engaged) push('engage', cur.setSpeed ? `Engaged at ${speedText(cur.setSpeed, metric)}.` : 'Engaged.');
      if (prev.engaged && !cur.engaged) push('disengage', 'Disengaged.');
      if (!prev.mads && cur.mads) push('mads_on', 'Steering assist on.');
      if (prev.mads && !cur.mads) push('mads_off', 'Steering assist off.');
      if (!prev.override && cur.override && cur.engaged) push('override', 'Driver steering.');
      if (!prev.follow && cur.follow) push('set_speed_follow', `Set speed moving to ${speedText(cur.limit, metric)}.`);

      // alerts: once per new alert text
      const key = cur.alert ? `${cur.alert.text1}|${cur.alert.text2}` : '';
      if (key && key !== mem.alertKey) {
        const id = cur.alert.severity >= 3 ? 'alert_critical' : cur.alert.severity === 2 ? 'alert_warning' : 'alert_info';
        push(id, cur.alert.text, { status: cur.alert.status });
      }
      mem.alertKey = key;

      // lead car closing at a short time gap
      const lead = cur.lead || {};
      const gap = lead.present && cur.speed > LEAD_MIN_SPEED ? lead.dRel / cur.speed : Infinity;
      if (!mem.leadWarned && gap < LEAD_GAP_S && (lead.vRel ?? 0) < -1) {
        mem.leadWarned = true;
        push('lead_close', `Car ahead at ${distText(lead.dRel, metric)}.`, { gap });
      } else if (mem.leadWarned && gap > LEAD_RESET_GAP_S) {
        mem.leadWarned = false;
      }

      // speed limit
      const lim = cur.limit ? Math.round(cur.limit * (metric ? 3.6 : 2.2369363)) : null;
      if (lim && mem.limitShown !== lim) {
        if (mem.limitShown !== undefined) push('limit_new', `Speed limit ${lim} ${metric ? 'km/h' : 'mph'}.`, { limit: lim });
        mem.limitShown = lim;
      }
      if (cur.limit && cur.speed > cur.limit * OVER_FACTOR) {
        mem.overSince = mem.overSince ?? now;
        if (!mem.overWarned && now - mem.overSince >= OVER_HOLD_S) {
          mem.overWarned = true;
          push('limit_over', `Above the ${lim} limit.`);
        }
      } else if (!cur.limit || cur.speed <= cur.limit) {
        mem.overSince = null;
        mem.overWarned = false;
      }

      // blinkers: a lane change while engaged, a car in the blind spot on that side
      for (const side of ['L', 'R']) {
        const blink = cur['blinker' + side], was = prev['blinker' + side];
        if (blink && !was && cur.engaged && cur.speed > LANE_CHANGE_MIN_SPEED) push('lane_change', side === 'L' ? 'Changing lanes left.' : 'Changing lanes right.');
        if (blink && cur['bsm' + side] && !(was && prev['bsm' + side])) push('blind_spot', side === 'L' ? 'Car on the left.' : 'Car on the right.');
      }
    }

    // navigation
    const d0 = prev.nav && prev.nav.destination, d1 = cur.nav && cur.nav.destination;
    const k0 = d0 ? `${d0.latitude},${d0.longitude}` : '', k1 = d1 ? `${d1.latitude},${d1.longitude}` : '';
    if (k1 && k1 !== k0) push(d1.source === 'tesla' ? 'dest_from_tesla' : 'dest_set', `Destination: ${d1.name || 'set'}.`, { destination: d1 });
    if (!k1 && k0) push('dest_cleared', 'Route cancelled.');
    if (k1 !== k0) { mem.arriving = false; mem.arrived = false; mem.turnKey = null; }
    const ins = cur.nav && cur.nav.instruction;
    if (k1 && ins && cur.onroad) {
      const tkey = `${ins.type}|${ins.modifier}|${ins.text}`;
      if (tkey !== mem.turnKey) { mem.turnKey = tkey; mem.turnSoon = false; mem.turnNow = false; }
      const text = ins.text ? `${ins.text}` : 'Turn';
      if (ins.type !== 'arrive' && ins.distance !== null && ins.distance !== undefined) {
        if (!mem.turnSoon && ins.distance <= TURN_SOON_M && ins.distance > TURN_NOW_M) {
          mem.turnSoon = true;
          push('turn_soon', `In ${distText(ins.distance, metric)}: ${text}.`, { instruction: ins });
        }
        if (!mem.turnNow && ins.distance <= TURN_NOW_M) {
          mem.turnNow = true;
          mem.turnSoon = true;
          push('turn_now', `${text}.`, { instruction: ins });
        }
      }
      if (!mem.arriving && ins.distanceLeft !== null && ins.distanceLeft <= ARRIVING_M && ins.distanceLeft > ARRIVED_M) {
        mem.arriving = true;
        push('arriving', `Arriving at ${d1.name || 'the destination'}.`);
      }
      if (!mem.arrived && ins.distanceLeft !== null && ins.distanceLeft <= ARRIVED_M && cur.speed < 3) {
        mem.arrived = true;
        push('arrived', 'Arrived.');
      }
    }
    if (k1 && k0 === k1 && cur.onroad && cur.nav.routeKey && prev.nav.routeKey && cur.nav.routeKey !== prev.nav.routeKey) {
      push('reroute', 'New route.');
    }

    if (cur.device && prev.device && cur.device.hot && !prev.device.hot) push('hot_device', 'The comma is running hot.');

    if (out.length) mem.lastEventAt = now;
    else if (cur.onroad && cur.engaged && now - (mem.lastEventAt ?? now) >= (mem.chatterS || CHATTER_S)) {
      mem.lastEventAt = now;
      push('idle_chatter', '');
    }
    return out;
  }

  return { detect, opening, IDS, PRIORITY, speedText, distText };
})();

if (typeof module !== 'undefined') module.exports = PSEvents;
