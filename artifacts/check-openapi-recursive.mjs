import fs from 'node:fs';
const live = await fetch('http://127.0.0.1:18001/openapi.json').then((r) => { if (!r.ok) throw new Error(`live ${r.status}`); return r.json(); });
const stat = JSON.parse(fs.readFileSync('docs/Content/api-contracts/openapi-schema.json', 'utf8'));
const diffs = [];
function walk(a, b, path = '$') {
  if (typeof a !== typeof b) { diffs.push(`${path}:type`); return; }
  if (a === null || b === null) { if (a !== b) diffs.push(`${path}:null`); return; }
  if (Array.isArray(a) || Array.isArray(b)) { if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) diffs.push(`${path}:array`); else a.forEach((v, i) => walk(v, b[i], `${path}[${i}]`)); return; }
  if (typeof a === 'object') { const keys = new Set([...Object.keys(a), ...Object.keys(b)]); for (const k of keys) { if (!(k in a) || !(k in b)) diffs.push(`${path}.${k}:missing`); else walk(a[k], b[k], `${path}.${k}`); } return; }
  if (a !== b) diffs.push(`${path}:value`);
}
walk(live, stat);
console.log(JSON.stringify({paths_live:Object.keys(live.paths ?? {}).length,paths_static:Object.keys(stat.paths ?? {}).length,schemas_live:Object.keys(live.components?.schemas ?? {}).length,schemas_static:Object.keys(stat.components?.schemas ?? {}).length,diff_count:diffs.length,diffs:diffs.slice(0,20)}));
if (diffs.length) process.exitCode = 1;
