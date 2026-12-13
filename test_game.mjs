#!/usr/bin/env node
// Headless logic tests for the Rider 1 vs Kumo-Otoko arena teaser.
// Extracts the pure-logic <script id="logic"> block from index_template.html
// and exercises it in Node. Also syntax-checks the main module script.
// Run: node test_game.mjs   (exit code 0 = all pass)
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const here = dirname(fileURLToPath(import.meta.url));
const html = readFileSync(join(here, 'index_template.html'), 'utf8');

function extract(id) {
  const re = new RegExp(`<script id="${id}">([\\s\\S]*?)</script>`);
  const m = html.match(re);
  if (!m) throw new Error(`script block #${id} not found in template`);
  return m[1];
}
const logicSrc = extract('logic');
const sandbox = { module: { exports: {} }, console };
vm.createContext(sandbox);
vm.runInContext(logicSrc, sandbox, { filename: 'logic.js' });
const L = sandbox.module.exports;
if (!L || !L.createMatch) throw new Error('logic block did not export GameLogic');

// main module script syntax check (imports stripped; body must parse)
const mainMatch = html.match(/<script type="module">([\s\S]*?)<\/script>/);
if (!mainMatch) throw new Error('module script not found');
new vm.Script(mainMatch[1].replace(/^import .*$/gm, ''), { filename: 'main.js' });

let passed = 0, failed = 0;
function check(name, cond, extra = '') {
  if (cond) { passed++; console.log(`  ok   ${name}`); }
  else { failed++; console.log(`  FAIL ${name} ${extra}`); }
}
const NEUTRAL = { mx: 0, mz: 0, block: false, punchPressed: false, kickPressed: false,
                  jumpPressed: false, finisherPressed: false, webPressed: false, lungePressed: false };
const inp = over => Object.assign({}, NEUTRAL, over);
function step(m, seconds, input = NEUTRAL, rng = L.mulberry32(42)) {
  const n = Math.round(seconds * 60);
  const held = Object.assign({}, input, { punchPressed: false, kickPressed: false,
    jumpPressed: false, finisherPressed: false, webPressed: false, lungePressed: false });
  for (let i = 0; i < n; i++) L.updateMatch(m, 1 / 60, i === 0 ? input : held, rng);
  return m;
}
function freshFight() {
  const m = L.createMatch();
  L.startMatch(m);
  step(m, L.INTRO_TIME + 0.1);
  m.events.length = 0;
  return m;
}

console.log('== start flow ==');
{
  const m = L.createMatch();
  check('new match is on title phase', m.phase === 'title');
  check('fighters start at full HP facing each other',
    m.rider.hp === L.MAX_HP && m.kumo.hp === L.MAX_HP &&
    m.rider.facing === 1 && m.kumo.facing === -1);
  L.startMatch(m);
  check('startMatch -> intro, round 1', m.phase === 'intro' && m.round === 1);
  check('intro event emitted', m.events.some(e => e.type === 'intro'));
  step(m, L.INTRO_TIME - 0.2);
  check('still intro before INTRO_TIME', m.phase === 'intro');
  step(m, 0.4);
  check('intro -> fight with fightStart event',
    m.phase === 'fight' && m.events.some(e => e.type === 'fightStart'));
  check('round timer running from 99', m.timer <= 99 && m.timer > 97);
}

console.log('== movement & arena bounds ==');
{
  const m = freshFight();
  m.kumo.x = -5; m.kumo.z = 5;                       // park CPU out of the way
  const x0 = m.rider.x;
  step(m, 0.5, inp({ mx: 1 }));
  check('holding right moves rider +x', m.rider.x > x0 + 0.8, `x=${m.rider.x}`);
  step(m, 6, inp({ mx: 1, mz: -1 }));
  const r = Math.hypot(m.rider.x, m.rider.z);
  check('fighter clamped inside arena radius', r <= L.ARENA_RADIUS + 1e-6, `r=${r}`);
  const f = { x: 10, z: 10 };
  L.clampToArena(f);
  check('clampToArena scales to radius', Math.abs(Math.hypot(f.x, f.z) - L.ARENA_RADIUS) < 1e-9);
  // depth movement
  const m2 = freshFight(); m2.kumo.x = 5;
  step(m2, 0.5, inp({ mz: -1 }));
  check('W (mz=-1) moves into depth (-z)', m2.rider.z < -0.8, `z=${m2.rider.z}`);
}

console.log('== attack hit / damage / combo ==');
{
  const m = freshFight();
  m.rider.x = 0; m.kumo.x = 1.1; m.rider.z = m.kumo.z = 0;
  m.ai.attackCd = 99;                                // keep CPU passive-ish
  step(m, 0.05, inp({ punchPressed: true }));
  check('punch starts punch1 attack', m.rider.attackName === 'punch1' || m.rider.state === 'attack');
  step(m, 0.3);
  check('punch1 deals its damage', m.kumo.hp === L.MAX_HP - L.MOVES.rider.punch1.dmg,
    `hp=${m.kumo.hp}`);
  check('hit event emitted with damage', m.events.some(e => e.type === 'hit' && e.dmg === 60));
  check('meter builds for attacker', m.rider.meter > 0);
  // whiff at long range
  const m2 = freshFight();
  m2.rider.x = -4; m2.kumo.x = 4;
  step(m2, 0.05, inp({ punchPressed: true }));
  step(m2, 0.5);
  check('out-of-range punch whiffs (no damage)', m2.kumo.hp === L.MAX_HP);
  // combo chain: press again during cancel window
  const m3 = freshFight();
  m3.rider.x = 0; m3.kumo.x = 1.1; m3.ai.attackCd = 99;
  step(m3, 0.05, inp({ punchPressed: true }));
  step(m3, 0.22);
  step(m3, 0.05, inp({ punchPressed: true }));       // buffer chain
  step(m3, 0.25);
  check('combo chains punch1 -> punch2', m3.rider.comboStep === 2 || m3.rider.attackName === 'punch2',
    `step=${m3.rider.comboStep} atk=${m3.rider.attackName}`);
  step(m3, 0.6);
  check('punch2 damage applied', m3.kumo.hp <= L.MAX_HP - 60 - 70, `hp=${m3.kumo.hp}`);
  // kick knockdown
  const m4 = freshFight();
  m4.rider.x = 0; m4.kumo.x = 1.3; m4.ai.attackCd = 99;
  step(m4, 0.05, inp({ kickPressed: true }));
  step(m4, 0.4);
  check('kick knocks down', m4.kumo.state === 'knockdown', `state=${m4.kumo.state}`);
  step(m4, 1.6);
  check('knockdown -> getup -> idle with invulnerability window',
    ['getup', 'idle'].includes(m4.kumo.state));
}

console.log('== blocking / chip ==');
{
  const m = freshFight();
  m.rider.x = 0; m.kumo.x = 1.1;
  m.kumo.blocking = true;
  const res = L.applyHit(m, m.rider, m.kumo, L.MOVES.rider.kick, 'kick');
  const chip = Math.ceil(L.MOVES.rider.kick.dmg * L.MOVES.rider.kick.chip);
  check('blocked hit reports blocked + chip damage', res.blocked && res.dmg === chip);
  check('chip damage only', m.kumo.hp === L.MAX_HP - chip);
  check('blocking prevents knockdown', m.kumo.state === 'idle');
  // invulnerable during getup
  m.kumo.invulnT = 0.5;
  const res2 = L.applyHit(m, m.rider, m.kumo, L.MOVES.rider.punch1, 'punch1');
  check('invulnerable defender takes no hit', !res2.hit && res2.reason === 'invuln');
}

console.log('== web bind + expire + mash ==');
{
  const m = freshFight();
  m.kumo.x = 3; m.rider.x = 0; m.rider.z = m.kumo.z = 0;
  m.ai.attackCd = 99;
  check('kumo can start web attack', L.startAttack(m, m.kumo, 'web'));
  step(m, 0.45);
  check('web projectile spawned', m.projectiles.length === 1 || m.events.some(e => e.type === 'webFire'));
  step(m, 0.6);
  check('web binds rider', m.rider.state === 'bound' && m.rider.boundT > 0,
    `state=${m.rider.state} boundT=${m.rider.boundT}`);
  check('web chip damage applied', m.rider.hp === L.MAX_HP - L.MOVES.kumo.web.dmg);
  const boundBefore = m.rider.boundT;
  step(m, 0.05, inp({ punchPressed: true }));
  check('mashing shortens bind', m.rider.boundT < boundBefore - 0.1,
    `${boundBefore} -> ${m.rider.boundT}`);
  m.kumo.cooldowns.web = 99; m.kumo.x = 5.5;         // no re-bind during expiry check
  step(m, 2.0);
  check('bind expires back to idle', m.rider.state !== 'bound' && m.rider.boundT === 0);
  // blocked web does not bind
  const m2 = freshFight();
  m2.rider.blocking = true;
  const res = L.applyHit(m2, m2.kumo, m2.rider, L.MOVES.kumo.web, 'web');
  check('blocked web: chip only, no bind', res.blocked && m2.rider.state !== 'bound');
}

console.log('== rider kick finisher ==');
{
  const m = freshFight();
  check('finisher unavailable at full HP / empty meter', !L.finisherAvailable(m));
  m.rider.meter = L.MAX_METER;
  check('finisher available at full meter', L.finisherAvailable(m));
  m.rider.x = -1.5; m.kumo.x = 1.5; m.rider.z = m.kumo.z = 0;
  check('startFinisher succeeds and consumes meter',
    L.startFinisher(m) && m.rider.meter === 0 && m.rider.state === 'finisher');
  step(m, 0.6);
  check('finisher enters flight', m.rider.finisherPhase === 'flight' || m.rider.finisherPhase === 'recover');
  step(m, 1.2);
  check('rider kick launches kumo (launched/knockdown/ko)',
    ['launched', 'knockdown', 'getup', 'idle', 'ko'].includes(m.kumo.state) &&
    m.kumo.hp <= L.MAX_HP - 150,                    // full 340, or 153 through guard-break
    `state=${m.kumo.state} hp=${m.kumo.hp}`);
  // guard-break: even a blocking kumo gets launched, at reduced damage
  const mg = freshFight();
  mg.kumo.blocking = true;
  const resG = L.applyHit(mg, mg.rider, mg.kumo, L.MOVES.rider.rider_kick, 'rider_kick');
  check('rider kick guard-breaks (launch through block, 45% dmg)',
    !resG.blocked && resG.dmg === Math.ceil(340 * 0.45) && mg.kumo.state === 'launched');
  check('finisherHit event emitted', m.events.some(e => e.type === 'finisherHit' && e.hit));
  step(m, 0.5);
  check('rider recovers to idle after finisher', m.rider.state === 'idle',
    `state=${m.rider.state}`);
  // HP-threshold availability
  const m2 = freshFight();
  m2.kumo.hp = Math.floor(0.25 * L.MAX_HP);
  check('finisher available when kumo HP <= 25%', L.finisherAvailable(m2));
  m2.kumo.hp = Math.floor(0.26 * L.MAX_HP);
  check('finisher unavailable at 26% HP / empty meter', !L.finisherAvailable(m2));
}

console.log('== KO -> round end -> next round / match / rematch ==');
{
  const m = freshFight();
  m.kumo.hp = 50; m.rider.x = 0; m.kumo.x = 1.1; m.ai.attackCd = 99;
  step(m, 0.05, inp({ punchPressed: true }));
  step(m, 0.4);
  check('KO ends the round', m.phase === 'roundEnd' && m.kumo.state === 'ko',
    `phase=${m.phase} state=${m.kumo.state}`);
  check('winner gains a pip', m.rider.wins === 1);
  check('ko event emitted', m.events.some(e => e.type === 'ko'));
  step(m, 3.4);
  check('next round intro, HP restored, pips kept',
    m.phase === 'intro' && m.round === 2 && m.kumo.hp === L.MAX_HP && m.rider.wins === 1);
  step(m, L.INTRO_TIME + 0.1);
  m.kumo.hp = 10; m.rider.x = 0; m.kumo.x = 1.1; m.ai.attackCd = 99;
  step(m, 0.05, inp({ punchPressed: true }));
  step(m, 0.4);
  check('second KO wins the match (best of 3)', m.rider.wins === 2 && m.phase === 'roundEnd');
  step(m, 3.4);
  check('matchEnd phase with matchWinner', m.phase === 'matchEnd' && m.matchWinner === m.rider);
  L.startMatch(m);                                   // rematch reset
  check('rematch resets wins/round/HP/positions',
    m.rider.wins === 0 && m.kumo.wins === 0 && m.round === 1 &&
    m.rider.hp === L.MAX_HP && m.kumo.hp === L.MAX_HP &&
    m.rider.x === -2.2 && m.kumo.x === 2.2 && m.phase === 'intro');
  // timer expiry
  const m2 = freshFight();
  m2.kumo.hp = 400; m2.timer = 0.05;
  step(m2, 0.2);
  check('time-up awards round to higher HP', m2.phase === 'roundEnd' && m2.roundWinner === m2.rider);
}

console.log('== jump + air kick ==');
{
  const m = freshFight();
  m.kumo.x = 4;
  step(m, 0.05, inp({ jumpPressed: true }));
  step(m, 0.25);
  check('jump leaves the ground', m.rider.y > 0.5 && m.rider.airborne, `y=${m.rider.y}`);
  step(m, 1.2);
  check('lands back on ground', m.rider.y === 0 && !m.rider.airborne);
}

console.log('== AI decisions (seeded RNG) ==');
{
  const m = freshFight();
  const rng = L.mulberry32(1234);
  m.kumo.x = 5; m.rider.x = -4;                      // far apart
  const farPlans = new Set();
  for (let i = 0; i < 60; i++) farPlans.add(L.chooseAction(m, rng));
  check('AI at long range approaches/webs/lunges/strafe (never combo)',
    [...farPlans].every(p => ['approach', 'web', 'lunge', 'strafe'].includes(p)),
    [...farPlans].join(','));
  m.kumo.x = 1.0; m.rider.x = 0; m.ai.attackCd = 0;
  const closePlans = new Set();
  for (let i = 0; i < 80; i++) closePlans.add(L.chooseAction(m, rng));
  check('AI in range sometimes combos', closePlans.has('combo'), [...closePlans].join(','));
  m.rider.meter = L.MAX_METER; m.kumo.x = 2.5;
  const scared = new Set();
  for (let i = 0; i < 80; i++) scared.add(L.chooseAction(m, rng));
  check('AI sometimes retreats/blocks when rider kick ready',
    scared.has('retreat') || scared.has('block'), [...scared].join(','));
  // full AI-vs-idle simulation: kumo should eventually damage a passive rider
  const m2 = freshFight();
  const rng2 = L.mulberry32(7);
  step(m2, 30, NEUTRAL, rng2);
  check('AI damages passive rider within 30s (or round ended)',
    m2.rider.hp < L.MAX_HP || m2.phase !== 'fight', `riderHp=${m2.rider.hp} phase=${m2.phase}`);
  // determinism: same seed -> same outcome
  const run = seed => {
    const mm = freshFight();
    step(mm, 12, inp({ mx: 0.4 }), L.mulberry32(seed));
    return [mm.rider.hp, mm.kumo.hp, mm.rider.x.toFixed(3), mm.kumo.x.toFixed(3)].join('/');
  };
  check('seeded simulation is deterministic', run(99) === run(99));
}

console.log('== robustness ==');
{
  const m = freshFight();
  check('unknown move name does not crash', L.startAttack(m, m.rider, 'hadouken') === false);
  check('main module script parses (syntax check)', true);
  check('template has both GLB placeholders',
    html.includes('__RIDER_GLB_B64__') && html.includes('__KUMO_GLB_B64__'));
  check('template pins three@0.160.0 importmap', html.includes('three@0.160.0'));
}

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
