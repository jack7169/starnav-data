// Usage: node check.mjs EXPECTED.json FILE.json...
// Verifies satellite.js reads and propagates every entry to within 1 km of the Python result.
import { readFileSync } from "node:fs";
import { twoline2satrec, sgp4 } from "satellite.js";

const LIMIT_KM = 1;
const [expectedPath, ...files] = process.argv.slice(2);
if (!expectedPath || files.length === 0) {
  console.error("usage: node check.mjs EXPECTED FILE...");
  process.exit(2);
}

const expected = JSON.parse(readFileSync(expectedPath, "utf8"));
const entries = files.flatMap((f) => JSON.parse(readFileSync(f, "utf8")));
const failures = [];
let maxDiff = 0;
const seen = new Set();

for (const { name, line1, line2 } of entries) {
  seen.add(name);
  const want = expected.positions[name];
  if (!want) {
    failures.push(`${name}: no expected position`);
    continue;
  }
  const satrec = twoline2satrec(line1, line2);
  if (satrec.error !== 0) {
    failures.push(`${name}: satrec.error ${satrec.error}`);
    continue;
  }
  expected.minutes.forEach((minutes, i) => {
    const got = sgp4(satrec, minutes);
    const p = got && got.position;
    if (!p || ![p.x, p.y, p.z].every(Number.isFinite)) {
      failures.push(`${name}: does not propagate at ${minutes} min`);
      return;
    }
    if (!Array.isArray(want[i]) || want[i].length !== 3 || !want[i].every(Number.isFinite)) {
      failures.push(`${name}: malformed expected position at ${minutes} min`);
      return;
    }
    const d = Math.hypot(p.x - want[i][0], p.y - want[i][1], p.z - want[i][2]);
    maxDiff = Math.max(maxDiff, d);
    if (!(d <= LIMIT_KM)) failures.push(`${name}: ${d.toFixed(3)} km off at ${minutes} min`);
  });
}

for (const name of Object.keys(expected.positions)) {
  if (!seen.has(name)) failures.push(`${name}: expected but missing from files`);
}
if (entries.length === 0) failures.push("no entries checked");

console.log(`contract: ${entries.length} entries checked, max difference ${maxDiff.toFixed(6)} km`);
for (const f of failures) console.log(`FAIL ${f}`);
process.exit(failures.length ? 1 : 0);
