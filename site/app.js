"use strict";
/* 早見表: Speed ranking (PC: histogram, slow on the left; phone: list) + type chart + hover/tap card (types and base stats). The ranking comes from data/speed.json (built once a day); the details of the moves, abilities and items from data/moves.json and data/dex.json (made by hand when the game is updated). */
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const wide = () => matchMedia("(min-width: 900px)").matches;
let D = null;

const typeIcon = (t, cls = "ty") => `<img class="${cls}" alt="${esc(D.types.find(x => x.id === t)?.ja || t)}" src="img/types/${t}.png">`;
const pic = m => m.img ? `<img class="ico" alt="" src="${m.img}" loading="lazy">` : `<span class="ico noimg"></span>`;
const attr = m => `data-i="${m.idx}"`;

/* ---------- type chart: attacking type (rows) x defending type (columns) ---------- */
function chartHtml() {
  const T = D.types;
  const head = T.map(t => `<div class="th">${typeIcon(t.id)}</div>`).join("");
  const body = T.map((a, i) => `<div class="th">${typeIcon(a.id)}</div>` + D.chart[i].map((f, j) => {
    const c = f === 0 ? "x0" : f >= 2 ? "x2" : f < 1 ? "xh" : "x1";
    return `<div class="c ${c} t-${a.id}">${f === 0 ? "×" : f >= 2 ? "●" : f < 1 ? "△" : ""}</div>`;
  }).join("")).join("");
  return `<div class="tcwrap" id="tchart"><div class="tclab tp">防御側のポケモンのタイプ</div><div class="tcrow"><div class="tclab left"><span>攻撃側の技のタイプ</span></div><div class="tchart"><div class="th corner"></div>${head}${body}</div></div></div>`;
}

/* ---------- speed graph ---------- */
function tile(m) {
  return `<span class="spmon2${m.mega ? " mega" : ""}" ${attr(m)}>${pic(m)}<b>${esc(m.name)}</b></span>`;
}
function graphHtml() {
  const asc = [...D.rows].reverse();
  return `<div class="graph"><div class="spcolsrow" id="row" style="--n:${asc.length}">${chartHtml()}${asc.map(r => `<div class="spcol"><div class="spstack">${r.mons.map(tile).join("")}</div><div class="spx">${r.spe}</div></div>`).join("")}</div>
    <div class="spaxis"><span>◀ 遅い</span><span>素早さの種族値</span><span>速い ▶</span></div></div>`;
}
function listHtml() {
  const max = Math.max(...D.rows.map(r => r.spe), 1);
  return `<h2 class="lh">素早さ種族値ランキング(速い順)</h2><div class="splist">` + D.rows.map(r => `<div class="sprow"><div class="spnum">${r.spe}</div><div class="spmain">
      <div class="spbar"><i style="width:${(r.spe / max * 100).toFixed(1)}%"></i></div>
      <div class="spmons">${r.mons.map(m => `<span class="spmon${m.mega ? " mega" : ""}" ${attr(m)}>${pic(m)}<b>${esc(m.name)}</b></span>`).join("")}</div></div></div>`).join("") + `</div>`;
}

/* ---------- layout (PC) ---------- */
function layout() {
  const row = $("#row"); if (!row) return;
  const cols = [...row.querySelectorAll(".spcol")];
  const maxStack = Math.max(...cols.map(c => c.querySelectorAll(".spmon2").length));
  const H = row.clientHeight - 14;
  const w = Math.floor(((H - 36) / maxStack - 3) / 1.2);                     // the size at which the tallest column fits without scrolling
  row.style.setProperty("--colmin", Math.max(46, Math.min(72, w)) + "px");
  const ch = $("#tchart"); if (ch) ch.style.width = Math.min(H - 8, 580) + "px";
}

/* ---------- card: types, the six base stats, and the six most used moves in the same rows (tap a move for its details) ----------
   PC: hovering a Pokemon previews the card; a click (or a tap on a phone) pins it. A pinned card stays until you tap outside it; taps inside it never close it. */
const CAT_CLASS = { "物理": "phy", "特殊": "spc", "変化": "sta" };
let pinned = null, openMv = null;
function cardHtml(m) {
  const N = ["HP", "こうげき", "ぼうぎょ", "とくこう", "とくぼう", "すばやさ"], K = ["hp", "atk", "def", "spa", "spd", "spe"];
  const rows = K.map((k, i) => {
    const name = (m.moves || [])[i], mv = name && D.moves[name];
    const cell = name ? `<td class="mv" data-mv="${esc(name)}">${mv ? typeIcon(mv.type) : ""}<span>${esc(name)}</span></td>` : `<td></td>`;
    return `<tr><th>${N[i]}</th><td>${m.base[k]}</td><td class="bar"><i style="width:${Math.min(100, m.base[k] / 200 * 100)}%"></i></td>${cell}</tr>`;
  }).join("");
  const chips = (label, kind, list) => list && list.length ? `<div class="cchips ${kind}"><div class="lab">${label}</div><div class="crow">${list.map(n => {
    const im = kind === "items" && D.itemimg && D.itemimg[n];
    return `<span class="chip" data-kind="${kind}" data-name="${esc(n)}">${im ? `<img class="iti" alt="" src="${im}">` : ""}<span>${esc(n)}</span></span>`;
  }).join("")}</div></div>` : "";
  return `<div class="cname">${esc(m.name)}</div><div class="cty">${m.types.map(t => typeIcon(t)).join("")}</div><table class="cgrid">${rows}</table>` +
    chips("特性", "abilities", m.abilities) + chips("持ち物", "items", m.items) + `<div class="cdet" hidden></div>`;
}
function detHtml(name) {
  const v = D.moves[name]; if (!v) return `<p class="cunk">この技のデータは、まだ登録されていません。</p>`;
  const n = x => x == null ? "—" : x;
  return `<div class="cfacts"><span class="cat ${CAT_CLASS[v.cat] || ""}">${esc(v.cat)}</span><span class="ct">${v.contact ? "接触する" : "接触しない"}</span></div>` +
    `<div class="cfacts"><span>威力 <b>${n(v.power)}</b></span><span>命中 <b>${v.acc === true ? "必中" : n(v.acc)}</b></span><span>PP <b>${n(v.pp)}</b></span></div>` + (v.desc ? `<p>${esc(v.desc)}</p>` : `<p class="cunk">この技の説明は、まだ登録されていません。</p>`);
}
function dexHtml(kind, name) {
  const t = D.dex[kind][name];
  return `<div class="dname">${esc(name)}</div>` + (t ? `<p>${esc(t)}</p>` : `<p class="cunk">${kind === "abilities" ? "この特性" : "この持ち物"}の説明は、まだ登録されていません。</p>`);
}
/* the card always opens at the same place: top right on PC and phone (the speed ranking grows from the left, so the right side is the free one); the type chart panel on the phone is docked at the bottom right, so both can be open at once */
function place() {
  const card = $("#spcard"), top = Math.round($(".top").getBoundingClientRect().bottom) + 8;
  card.style.top = top + "px";
  card.style.left = "auto"; card.style.right = wide() ? "12px" : "8px";
  fitChart();
}
/* phone: the type chart panel (docked at the bottom right) takes all the height that is free under the card, up to the screen width.
   It is worked out again whenever the card changes (another Pokemon, a move opened or closed, the card closed). Not on tablets and PCs: the CSS decides there. */
function fitChart() {
  const panel = document.querySelector(".tcpanel"); if (!panel) return;
  if (!matchMedia("(max-width:599px)").matches) { panel.style.width = ""; return; }
  const card = $("#spcard"), top = card.hidden ? Math.round($(".top").getBoundingClientRect().bottom) + 8 : Math.ceil(card.getBoundingClientRect().bottom);
  const room = innerHeight - top - 8 /* gap */ - 6 /* bottom margin */ - 8 /* panel frame */;
  panel.style.width = Math.max(190, Math.min(innerWidth - 16, room, 420)) + "px";
}
function showCard(el, pin) {
  const card = $("#spcard"), m = D.flat[+el.dataset.i];
  if (!m) return;
  card.innerHTML = cardHtml(m); card.classList.toggle("pin", !!pin); card.hidden = false;
  openMv = null; pinned = pin ? el : null;
  place(el);
}
function hideCard() { const c = $("#spcard"); c.hidden = true; c.classList.remove("pin"); pinned = null; openMv = null; fitChart(); }
const canHover = () => matchMedia("(hover: hover)").matches;
document.addEventListener("mouseover", e => {
  if (!canHover() || pinned) return;
  const el = e.target.closest?.(".spmon2, .spmon");
  if (el) showCard(el, false); else hideCard();
});
$("#spcard").addEventListener("click", e => {
  e.stopPropagation();                                                             // a tap inside the card never closes it
  const c = e.target.closest(".mv, .chip"), card = $("#spcard"); if (!c || !pinned) return;
  const det = card.querySelector(".cdet"), key = c.classList.contains("mv") ? "mv:" + c.dataset.mv : c.dataset.kind + ":" + c.dataset.name;
  card.querySelectorAll(".mv.on, .chip.on").forEach(x => x.classList.remove("on"));
  if (openMv === key) { openMv = null; det.hidden = true; }
  else { openMv = key; c.classList.add("on"); det.innerHTML = c.classList.contains("mv") ? detHtml(c.dataset.mv) : dexHtml(c.dataset.kind, c.dataset.name); det.hidden = false; }
  place(pinned);
});
document.addEventListener("click", e => {
  const ch = e.target.closest?.("#tchart"); if (ch) ch.classList.toggle("fade");
  const el = ch ? null : e.target.closest?.(".spmon2, .spmon");
  if (el) showCard(el, true); else { hideCard(); sheet(false); }                    // a tap anywhere else (outside the card and the type chart) closes both
});
document.addEventListener("keydown", e => { if (e.key === "Escape") { hideCard(); sheet(false); } });
document.addEventListener("scroll", () => { if (!pinned) hideCard(); }, true);

/* ---------- start ---------- */
/* phone: the type chart is not on the page any more - a button fixed at the bottom right opens it as a panel docked at the bottom (a tap anywhere else / Esc closes it); the Pokemon card stays open at the same time */
function sheet(open) { $("#tcsheet").hidden = !open; $("#tcbtn").hidden = open; fitChart(); }
$("#tcbtn").addEventListener("click", e => { e.stopPropagation(); sheet($("#tcsheet").hidden); });
$("#tcsheet").addEventListener("click", e => e.stopPropagation());                  // a tap inside the chart does not close anything
function render() {
  hideCard(); sheet(false);
  $("#tcbody").innerHTML = wide() ? "" : chartHtml().replace('id="tchart"', "");
  $("#app").innerHTML = wide() ? graphHtml() : listHtml();
  document.body.classList.toggle("wide", wide());
  layout();
  const row = $("#row"); if (row && row.scrollHeight > row.clientHeight) row.scrollTop = row.scrollHeight;
}
let wasWide = null;
addEventListener("resize", () => { fitChart(); if (wasWide !== wide()) { wasWide = wide(); render(); } else layout(); });
const load = u => fetch(u, { cache: "no-cache" }).then(r => { if (!r.ok) throw new Error(`${u}: ${r.status}`); return r.json(); });
Promise.all([load("data/speed.json"), load("data/moves.json"), load("data/dex.json")]).then(([d, mv, dex]) => {
  D = d; D.moves = mv.moves; D.dex = dex; D.flat = []; D.rows.forEach(r => r.mons.forEach(m => { m.idx = D.flat.length; D.flat.push(m); }));
  $("#upd").textContent = `更新: ${d.updated}`;
  wasWide = wide(); render();
  $("#app").insertAdjacentHTML("beforeend", `<p class="credit">${esc(d.credit)} ・ 画像: <a href="https://github.com/PokeAPI/sprites" target="_blank" rel="noopener">PokeAPI</a> ・ メガシンカ後のデータ: <a href="https://pokemonshowdown.com/" target="_blank" rel="noopener">Pokémon Showdown</a></p>`);
}).catch(e => { $("#app").innerHTML = `<div class="msg err">読み込めませんでした: ${esc(e.message)}</div>`; });
