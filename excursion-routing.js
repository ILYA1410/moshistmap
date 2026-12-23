export const maxStops = 12;

export function distanceKm(a, b) {
  const rad = Math.PI / 180;
  const lat = (b.lat - a.lat) * rad / 2;
  const lng = (b.lng - a.lng) * rad / 2;
  const h = Math.sin(lat) ** 2 + Math.cos(a.lat * rad) * Math.cos(b.lat * rad) * Math.sin(lng) ** 2;
  return 12742 * Math.asin(Math.sqrt(Math.min(1, h)));
}

const walkingMinutes = (a, b) => distanceKm(a, b) * 17;
const accessMinutes = 3;

export function createRouter({stations, lines, edges}) {
  const ids = Object.keys(stations);
  const graph = new Map(ids.map(id => [id, []]));
  for (const [a, b, line] of edges) {
    const distance = distanceKm(stations[a], stations[b]);
    const minutes = line ? 0.65 + distance * 1.55 : 3 + distance * 14;
    graph.get(a).push({to: b, minutes, line});
    graph.get(b).push({to: a, minutes, line});
  }

  function routesFrom(start) {
    const costs = new Map(ids.map(id => [id, walkingMinutes(start, stations[id]) + accessMinutes]));
    const previous = new Map();
    const pending = new Set(ids);
    while (pending.size) {
      let best = Infinity;
      let current;
      for (const id of pending) {
        if (costs.get(id) < best) {
          best = costs.get(id);
          current = id;
        }
      }
      pending.delete(current);
      for (const edge of graph.get(current)) {
        const cost = best + edge.minutes;
        if (cost < costs.get(edge.to)) {
          costs.set(edge.to, cost);
          previous.set(edge.to, {from: current, edge});
        }
      }
    }
    return end => {
      let minutes = walkingMinutes(start, end);
      let last;
      for (const id of ids) {
        const via = costs.get(id) + walkingMinutes(stations[id], end) + accessMinutes;
        if (via < minutes) {
          minutes = via;
          last = id;
        }
      }
      if (!last) return {minutes, segments: [{points: [start, end]}]};
      const lastStation = stations[last];
      const rail = [];
      while (previous.has(last)) {
        const {from, edge} = previous.get(last);
        rail.push({points: [stations[from], stations[last]], line: edge.line, transfer: !edge.line});
        last = from;
      }
      rail.reverse();
      const segments = [{points: [start, stations[last]]}];
      for (const leg of rail) {
        const tail = segments.at(-1);
        if (leg.line && tail.line === leg.line) tail.points.push(leg.points.at(-1));
        else segments.push(leg);
      }
      segments.push({points: [lastStation, end]});
      return {minutes, segments};
    };
  }

  return {lines, routesFrom};
}

export function planExcursion(places, router) {
  const count = places.length;
  if (count < 2 || count > maxStops) throw new RangeError('Invalid number of excursion stops');
  const routes = places.map((start, i) => {
    const route = router.routesFrom(start);
    return places.map((end, j) => i === j ? null : route(end));
  });
  // Exact shortest open visit order under the displayed travel-time model. Any stop may be first.
  const states = 1 << count;
  const costs = new Float64Array(states * count).fill(Infinity);
  const previous = new Int8Array(costs.length).fill(-1);
  for (let i = 0; i < count; i++) costs[(1 << i) * count + i] = 0;
  for (let mask = 1; mask < states; mask++) {
    for (let end = 0; end < count; end++) {
      const cost = costs[mask * count + end];
      if (!Number.isFinite(cost)) continue;
      for (let next = 0; next < count; next++) {
        const bit = 1 << next;
        if (mask & bit) continue;
        const index = (mask | bit) * count + next;
        const candidate = cost + routes[end][next].minutes;
        if (candidate < costs[index]) {
          costs[index] = candidate;
          previous[index] = end;
        }
      }
    }
  }
  let mask = states - 1;
  let last = places.reduce((best, _, i) => costs[mask * count + i] < costs[mask * count + best] ? i : best, 0);
  const minutes = costs[mask * count + last];
  const order = [];
  while (last >= 0) {
    order.push(last);
    const prior = previous[mask * count + last];
    mask ^= 1 << last;
    last = prior;
  }
  order.reverse();
  return {minutes, places: order.map(i => places[i]), legs: order.slice(1).map((j, i) => routes[order[i]][j])};
}
