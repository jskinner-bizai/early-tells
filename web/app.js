import {Board, INK} from "./board.js";

const view = document.querySelector("#view"), box = document.querySelector("#team");
const esc = s => String(s).replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"})[c]);
const pct = n => Math.round(n * 100) + "%";
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const VERDICT = {
  held: ["Held up", "Right more than half the time in newer matches, and better than this team's usual rate."],
  unproven: ["Not proven yet", "It has come up fewer than five times in newer matches. Watch for it, don't rely on it."],
  weak: ["Weak", "Better than this team's usual rate, but wrong at least half the time in newer matches."],
  failed: ["Didn't hold", "No better than this team's usual rate in newer matches. They may have changed it."],
};
let home, stop = () => {}, turn = 0;

async function get(path, params = {}) {
  const answer = await fetch(`/api/${path}?${new URLSearchParams(params)}`);
  const body = await answer.json();
  if (!answer.ok) throw new Error(body.error);
  return body;
}

const parts = () => location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
const seconds = () => { const w = Number(sessionStorage.getItem("window")); return [10, 15, 20].includes(w) ? w : 15; };
const link = (...bits) => "#/" + bits.map(encodeURIComponent).join("/");

async function route() {
  const mine = ++turn;
  stop(); stop = () => {};
  try {
    if (!home || home.window !== seconds()) {
      const fresh = await get("home", {window: seconds()});
      if (mine !== turn) return;
      home = fresh; fillTop();
    }
    const [team, map, mode] = parts();
    const known = home.teams.find(t => t.id === team);
    box.value = known?.name ?? "";
    box.setCustomValidity("");
    if (!team) showHome();
    else if (!known) throw new Error("That team is not in the data.");
    else if (!map) location.replace(link(team, known.maps[0].map));
    else {
      const sheet = await get("sheet", {team, map, window: seconds()});
      const quiz = mode === "call" && await get("practice", {team, map, window: seconds()});
      if (mine !== turn) return;
      quiz ? showCall(sheet, quiz) : showSheet(sheet, known);
    }
    document.title = known ? `${known.name} · Early Tells` : "Early Tells";
  } catch (problem) {
    if (mine === turn) view.innerHTML = `<div class="empty"><h1>Couldn't open that</h1><p>${esc(problem.message)} <a href="#/">Go back to all teams</a>.</p></div>`;
  }
}

function fillTop() {
  document.querySelector("#teams").innerHTML = home.teams.map(t => `<option value="${esc(t.name)}">`).join("");
  const seg = document.querySelector("#window");
  seg.innerHTML = `<legend>Watch the first</legend><div>${home.windows.map(w =>
    `<label><input type="radio" name="w" value="${w}" ${w === home.window ? "checked" : ""}>${w} seconds</label>`).join("")}</div>`;
  seg.onchange = e => { sessionStorage.setItem("window", e.target.value); route(); };
}

function pickTeam() {
  const typed = box.value.trim().toLowerCase();
  const team = home?.teams.find(t => t.name.toLowerCase() === typed);
  if (team) location.hash = link(team.id);
  return team;
}
box.addEventListener("focus", () => box.select());
box.addEventListener("change", pickTeam);
document.querySelector("#find").addEventListener("submit", e => {
  e.preventDefault();
  if (pickTeam()) return;
  const typed = box.value.trim().toLowerCase();
  const near = typed && home?.teams.filter(t => t.name.toLowerCase().includes(typed));
  if (near?.length === 1) location.hash = link(near[0].id);
  else { box.setCustomValidity(near?.length ? "More than one team matches. Pick one from the list." : "No team has that name."); box.reportValidity(); }
});
box.addEventListener("input", () => box.setCustomValidity(""));

function showHome() {
  const s = home.scorecard, right = s.new_hits / (s.new_seen || 1), usual = s.new_expected / (s.new_seen || 1);
  const row = m => `<li><a href="${link(m.team.id, m.map)}"><b>${esc(m.team.name)}</b><span class="cap">${esc(m.map)}</span><span>${m.held ? `${m.held} of ${plural(m.tells, "tell")} held up` : plural(m.tells, "tell") + ", none proven"}</span></a></li>`;
  const ours = home.teams.filter(t => t.us).flatMap(t => t.maps.filter(m => m.tells).map(m => ({...m, team: t})));
  const sheets = home.teams.filter(t => !t.us).flatMap(t => t.maps.filter(m => m.tells).map(m => ({...m, team: t})))
    .sort((a, b) => b.held - a.held || b.team.last.localeCompare(a.team.last)).slice(0, 10);
  view.innerHTML = `<div class="home">
    <section>
      <h1>Which site are they going to?</h1>
      <p class="lead">Some teams give it away early. Early Tells finds the ability casts in the first ${home.window} seconds that point to one site, then checks each one on newer matches it wasn't found in.</p>
      <h2>Prep sheets with the strongest tells</h2>
      <ul class="sheets">${sheets.map(row).join("")}</ul>
      ${ours.length ? `<h2 class="group">What are we giving away?</h2><ul class="sheets">${ours.map(row).join("")}</ul>` : ""}
    </section>
    <aside class="proof">
      <h2>Do tells repeat?</h2>
      <p class="big num">${pct(right)}</p>
      <p>of the time, a tell pointed to the right site in newer matches. Guessing at each team's usual rate would get ${pct(usual)}.</p>
      <div class="bar" role="img" aria-label="Tells ${pct(right)}, usual rate ${pct(usual)}"><i style="width:${right * 100}%"></i><u style="left:${usual * 100}%"></u></div>
      <p class="soft">The yellow mark is the usual rate.</p>
      <ul class="num">
        <li><span>Times a tell came up in newer matches</span><b>${s.new_seen}</b></li>
        <li><span>Right when first found</span><b>${pct(s.old_hits / (s.old_seen || 1))}</b></li>
        <li><span>Held up</span><b>${s.held}</b></li>
        <li><span>Not proven yet</span><b>${s.unproven}</b></li>
        <li><span>Weak</span><b>${s.weak}</b></li>
        <li><span>Didn't hold</span><b>${s.failed}</b></li>
        <li><span>Team and map pairs with enough rounds</span><b>${s.enough} of ${s.pairs}</b></li>
      </ul>
    </aside></div>`;
}

function tellCard(t, i) {
  const later = t.later_seen ? `<b class="num">${t.later_hits} of ${t.later_seen}</b><span class="soft">newer rounds</span>` : `<b>0</b><span class="soft">newer rounds</span>`;
  return `<li class="tell" data-i="${i}"><button aria-expanded="false">
    <span class="site" data-s="${t.site}"><span aria-hidden="true">${t.site}</span></span>
    <h3><span class="cap">${esc(t.agent)} ${esc(t.ability)}</span> from ${esc(t.place)}</h3>
    <span class="rate">${later}</span>
    <span>Means ${t.site}. <span class="verdict">${VERDICT[t.verdict][0]}</span></span></button></li>`;
}

function tellMore(t) {
  return `<div class="more"><dl>
    <dt>Verdict</dt><dd>${VERDICT[t.verdict][1]}</dd>
    <dt>When found</dt><dd class="num">${t.hits} of ${t.seen} went ${t.site}. Usual rate then ${pct(t.base)}.</dd>
    <dt>Newer matches</dt><dd class="num">${t.later_seen ? `${t.later_hits} of ${t.later_seen} went ${t.site}. Usual rate ${pct(t.later_base)}.` : "Not seen yet."}</dd>
    <dt>Who and when</dt><dd class="num">${t.player ? `${esc(t.player)} cast it ${pct(t.player_share)} of the time, ` : ""}usually ${t.second} s in.</dd>
    <dt>No plant</dt><dd class="num">${plural(t.no_plant, "more round")} had this cast but no plant. Those aren't counted, and neither are plants within 5 s of the window.</dd></dl>
    <ul class="rounds" aria-label="Rounds with this cast">${t.rounds.map(r => `<li><button data-id="${esc(r.id)}" aria-pressed="false"><span class="num">${r.date}</span><span>${esc(r.against)}, round ${r.number}</span><span>${r.site ? (r.counts ? "Went " + r.site : r.site + ", not counted") : "No plant"}</span></button></li>`).join("")}</ul></div>`;
}

function showSheet(s, team) {
  const usual = Object.entries(s.base).map(([k, v]) => `<span data-s="${k}" style="flex:${v}" class="num">${k} ${pct(v)}</span>`).join("");
  const strong = s.tells.filter(t => t.verdict === "held"), rest = s.tells.filter(t => t.verdict !== "held");
  const cards = list => `<ul class="tells">${list.map(t => tellCard(t, s.tells.indexOf(t))).join("")}</ul>`;
  const why = s.enough
    ? `<p class="lead">No cast in the first ${s.window} seconds pointed to one site often enough. That's a real answer: on this map they don't give it away early.</p>`
    : `<p class="lead">There aren't enough matches to judge. A tell needs at least 20 planted rounds in older matches and newer ones to check it on.</p>`;
  view.innerHTML = `<div class="head"><div><h1>${s.team.us ? `What ${esc(s.team.name)} gives away on` : `${esc(s.team.name)} attacking on`} <span class="cap">${esc(s.map)}</span></h1>
      <p class="soft num">${plural(s.rounds, "round")} from ${s.series} series, ${s.first} to ${s.last}</p></div>
      <button class="btn" id="print">Print sheet</button>
      <a class="btn main" id="practise" style="text-decoration:none" href="${link(s.team.id, s.map, "call")}" ${s.practice.length ? "" : "hidden"}>Practise the read</a></div>
    <nav class="maps" aria-label="Maps">${team.maps.map(m => `<a href="${link(team.id, m.map)}" ${m.map === s.map ? 'aria-current="page"' : ""}><span class="cap">${esc(m.map)}</span> <small class="num">${m.tells || ""}</small></a>`).join("")}</nav>
    <div class="sheet"><section class="stage" aria-label="Map"><canvas role="img" aria-label="Map of ${esc(s.map)}"></canvas>
      <div class="play" hidden><button class="btn" id="run">Play</button><input type="range" min="0" max="40" step="0.1" aria-label="Seconds into the round"><output class="num"></output></div>
      <p class="note" aria-live="polite"></p></section>
    <section><h2>Where they plant</h2><div class="usual">${usual || '<p class="soft">No counted plants.</p>'}</div>
      ${s.tells.length ? "" : `<h2>No tells here</h2>${why}`}
      ${strong.length ? `<h2>Held up so far</h2>${cards(strong)}` : ""}
      ${rest.length ? `<div class="group"><h2>${strong.length ? "Treat with care" : "Nothing proven, but worth watching"}</h2>${cards(rest)}</div>` : ""}
    </section></div>`;

  const board = new Board(view.querySelector("canvas"), s.board), note = view.querySelector(".note"), player = makePlayer(board, note, s.window);
  view.querySelector("#print").onclick = () => print();
  const plain = () => { player.hide(); board.show(() => {}); note.textContent = s.tells.length ? "Pick a tell to see it on the map." : ""; };
  plain();
  stop = () => player.pause();

  view.querySelectorAll(".tell").forEach(card => {
    const tell = s.tells[card.dataset.i], head = card.querySelector("button");
    head.onclick = () => {
      const open = card.hasAttribute("data-on");
      view.querySelectorAll(".tell[data-on]").forEach(c => { c.removeAttribute("data-on"); c.querySelector("button").setAttribute("aria-expanded", "false"); c.querySelector(".more").remove(); });
      if (open) return plain();
      card.setAttribute("data-on", ""); head.setAttribute("aria-expanded", "true");
      card.insertAdjacentHTML("beforeend", tellMore(tell));
      player.hide(); drawTell(board, s, tell);
      note.textContent = `${tell.agent} ${tell.ability} from ${tell.place}. Arrow width is how often they went there. Pick a round to replay it.`;
      card.querySelectorAll(".rounds button").forEach(b => b.onclick = async () => {
        card.querySelectorAll('[aria-pressed="true"]').forEach(x => x.setAttribute("aria-pressed", "false"));
        b.setAttribute("aria-pressed", "true");
        try { player.load(await get("round", {id: b.dataset.id, window: s.window})); }
        catch (problem) { note.textContent = problem.message; }
      });
    };
  });
  view.querySelector(".tell > button")?.click();
}

function drawTell(board, s, tell) {
  const spot = s.board.callouts.concat(s.board.sites.map(([n, x, y]) => [n + " Site", x, y]), [["Attacker Spawn", ...s.board.attack], ["Defender Spawn", ...s.board.defend]])
    .find(p => p[0] === tell.place).slice(1);
  const went = tell.rounds.filter(r => r.counts);
  board.show(b => {
    for (const [name, x, y] of s.board.sites) {
      const n = went.filter(r => r.site === name).length;
      if (n) b.arrow(spot, [x, y], INK[name], 1.5 + 11 * n / went.length, name === tell.site ? [] : [7, 6]);
    }
    b.magnet({x: spot[0], y: spot[1], agent: tell.agent}, "#1a211e", true);
  });
}

// Replays one round: casts appear as they happened, then the plant.
function makePlayer(board, note, window_) {
  const play = view.querySelector(".play"), run = play.querySelector("#run"), bar = play.querySelector("input"), out = play.querySelector("output");
  let rnd, frame = 0, end = 40, now = 0;
  const pause = () => { cancelAnimationFrame(frame); frame = 0; run.textContent = "Play"; };
  const draw = () => {
    const done = now >= end - 0.05;
    bar.value = now;
    out.textContent = now.toFixed(1) + " s";
    board.show(b => {
      if (done && rnd.plant && rnd.site) b.bomb(rnd.plant, INK[rnd.site]);
      rnd.casts.filter(c => c.t <= now).forEach(c => b.magnet(c, "#1a211e", now - c.t < 1.5));
    });
    const last = rnd.casts.filter(c => c.t <= now).at(-1);
    note.textContent = done ? (rnd.site ? `Planted ${rnd.site} at ${Math.round(rnd.plant_t)} s against ${rnd.against}.` : `No plant against ${rnd.against}.`)
      : last ? `${last.t.toFixed(1)} s: ${last.agent} (${last.player}) ${last.ability} from ${last.place}` : "Nothing cast yet.";
  };
  const go = () => {
    if (now >= end) now = 0;
    run.textContent = "Pause";
    let before = performance.now();
    // The clock lives here, not in the slider, which rounds away steps this small.
    const step = time => {
      now = Math.min(end, now + Math.max(0, time - before) / 1000 * 2.5); before = time; draw();
      if (now < end) frame = requestAnimationFrame(step); else pause();
    };
    frame = requestAnimationFrame(step);
  };
  bar.oninput = () => { pause(); now = Number(bar.value); draw(); };
  run.onclick = () => frame ? pause() : go();
  return {
    pause,
    hide() { pause(); play.hidden = true; },
    load(next, upTo = window_ + 5) { pause(); rnd = next; end = upTo; bar.max = end; now = 0; play.hidden = false; go(); },
  };
}

function showCall(s, rounds) {
  const usual = Object.entries(s.base).sort((a, b) => b[1] - a[1])[0][0], log = [];
  let at = 0;
  view.innerHTML = `<div class="head"><div><h1>Call it: ${esc(s.team.name)} on <span class="cap">${esc(s.map)}</span></h1>
      <p class="soft">You see the first ${s.window} seconds of a real round. Call the site before it's shown.</p></div>
      <a class="btn" style="text-decoration:none" href="${link(s.team.id, s.map)}">Back to the sheet</a></div>
    <div class="call"><section class="stage" aria-label="Map"><canvas role="img" aria-label="Map of ${esc(s.map)}"></canvas><p class="note" aria-live="polite"></p></section>
    <section id="side"></section></div>`;
  const board = new Board(view.querySelector("canvas"), s.board), note = view.querySelector(".note"), side = view.querySelector("#side");
  let frame = 0;
  stop = () => cancelAnimationFrame(frame);

  const draw = (rnd, now, shown) => board.show(b => {
    if (shown) b.bomb(rnd.plant, INK[rnd.site]);
    rnd.casts.filter(c => c.t <= Math.min(now, s.window)).forEach(c => b.magnet(c, "#1a211e", !shown && now - c.t < 1.5));
  });
  const history = () => `<ul class="log">${log.map((l, i) => `<li><span>Round ${i + 1}</span><span>You said ${l.said}, it was ${l.was}</span></li>`).join("")}</ul>`;

  function next() {
    const rnd = rounds[at];
    side.innerHTML = `<h2>Round ${at + 1} of ${rounds.length}</h2><p class="soft">Against ${esc(rnd.against)}, ${rnd.date}</p>
      <div class="choices">${s.board.sites.map(([n]) => n).sort().map(n => `<button data-s="${n}" aria-label="Call ${n}">${n}</button>`).join("")}</div>
      <div id="answer" aria-live="polite"></div>${history()}`;
    let now = 0, before = performance.now();
    const step = t => {
      now += (t - before) / 1000 * 2; before = t; draw(rnd, now, false);
      const last = rnd.casts.filter(c => c.t <= Math.min(now, s.window)).at(-1);
      note.textContent = last ? `${last.agent} ${last.ability} from ${last.place}` : "Nothing cast yet.";
      if (now < s.window) frame = requestAnimationFrame(step); else note.textContent = "That's all you get. What's the call?";
    };
    frame = requestAnimationFrame(step);
    side.querySelectorAll(".choices button").forEach(b => b.onclick = () => {
      cancelAnimationFrame(frame);
      log.push({said: b.dataset.s, was: rnd.site});
      draw(rnd, s.window, true);
      side.querySelectorAll(".choices button").forEach(x => { x.disabled = true; x.classList.toggle("was", x.dataset.s === rnd.site); });
      const known = s.tells.filter(t => t.rounds.some(r => r.id === rnd.id));
      note.textContent = `Planted ${rnd.site} at ${Math.round(rnd.plant_t)} s.`;
      side.querySelector("#answer").innerHTML = `<h2>${b.dataset.s === rnd.site ? "Right" : "Wrong"}, it was ${rnd.site}</h2>
        <p>${known.length ? `The sheet had: ${known.map(t => `<span class="cap">${esc(t.agent)}</span> ${esc(t.ability)} from ${esc(t.place)} (${t.site}, ${VERDICT[t.verdict][0].toLowerCase()})`).join("; ")}.` : "None of the tells on the sheet showed up in this round."}</p>
        <p style="margin-top:1rem"><button class="btn main" id="on">${at + 1 < rounds.length ? "Next round" : "See how you did"}</button></p>`;
      const on = side.querySelector("#on");
      on.onclick = () => ++at < rounds.length ? next() : finish();
      on.focus();
    });
  }

  function finish() {
    const right = log.filter(l => l.said === l.was).length, lazy = log.filter(l => l.was === usual).length;
    board.show(() => {}); note.textContent = "";
    side.innerHTML = `<h2>You called ${right} of ${log.length}</h2><p>Always saying ${usual}, their usual site, would have got ${lazy}.</p>
      <p style="margin-top:1rem"><button class="btn main" id="again">Try eight more</button></p>${history()}`;
    side.querySelector("#again").onclick = () => route();
  }
  next();
}

addEventListener("hashchange", () => { route(); scrollTo(0, 0); });
// The board writes on a canvas, so its fonts have to be ready first.
await Promise.all(["400 12px Barlow", "600 12px Barlow", "600 30px 'Barlow Condensed'"].map(f => document.fonts.load(f))).catch(() => {});
route();
