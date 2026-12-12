"use strict";
/* 早見表: Speed ranking (PC: histogram, slow on the left; phone: list) + type chart + hover/tap card (types and base stats). All data comes from data/speed.json (built once a day). */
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
  return `<details class="tcbox" open><summary>タイプ相性表</summary>${chartHtml().replace('id="tchart"', "")}</details>` +
    `<h2 class="lh">素早さ種族値ランキング(速い順)</h2><div class="splist">` + D.rows.map(r => `<div class="sprow"><div class="spnum">${r.spe}</div><div class="spmain">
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

/* ---------- hover / tap card: the types (icons only) and the six base stats ---------- */
function cardHtml(m) {
  const N = ["HP", "こうげき", "ぼうぎょ", "とくこう", "とくぼう", "すばやさ"], K = ["hp", "atk", "def", "spa", "spd", "spe"];
  const stats = K.map((k, i) => `<tr><th>${N[i]}</th><td>${m.base[k]}</td><td class="bar"><i style="width:${Math.min(100, m.base[k] / 200 * 100)}%"></i></td></tr>`).join("");
  const moves = (m.moves || []).map((x, i) => `<tr><th>${i + 1}</th><td>${esc(x)}</td></tr>`).join("");
  return `<div class="cname">${esc(m.name)}</div><div class="cty">${m.types.map(t => typeIcon(t)).join("")}</div>` +
    `<div class="ccols"><table class="cst">${stats}</table>` + (moves ? `<div class="cmv"><div class="cmh">よく使う技${m.mega ? "(元のポケモン)" : ""}</div><table>${moves}</table></div>` : "") + `</div>`;
}
function showCard(el) {
  const card = $("#spcard"), m = D.flat[+el.dataset.i];
  if (!m) return;
  card.innerHTML = cardHtml(m); card.hidden = false;
  const r = el.getBoundingClientRect(), cw = card.offsetWidth, ch = card.offsetHeight;
  let x, y;
  if (cw > innerWidth - r.width - 28) {                                           // narrow screen: below the tile (above it when there is no room), never on top of it
    x = r.left + r.width / 2 - cw / 2;
    y = r.bottom + 8; if (y + ch > innerHeight - 8) y = r.top - ch - 8;
  } else {
    x = r.right + 10; if (x + cw > innerWidth - 8) x = r.left - cw - 10;
    y = r.top + r.height / 2 - ch / 2;
  }
  x = Math.max(8, Math.min(innerWidth - cw - 8, x)); y = Math.max(8, Math.min(innerHeight - ch - 8, y));
  card.style.left = x + "px"; card.style.top = y + "px";
}
const hideCard = () => { $("#spcard").hidden = true; };
document.addEventListener("mouseover", e => {
  if (!matchMedia("(hover: hover)").matches) return;
  const el = e.target.closest?.(".spmon2, .spmon");
  if (el) showCard(el); else hideCard();
});
document.addEventListener("click", e => {
  const ch = e.target.closest?.("#tchart"); if (ch) { ch.classList.toggle("fade"); return; }
  if (matchMedia("(hover: hover)").matches) return;                                 // touch: a tap shows the card, a tap elsewhere hides it
  const el = e.target.closest?.(".spmon2, .spmon"); if (el) showCard(el); else hideCard();
});
document.addEventListener("scroll", hideCard, true);

/* ---------- start ---------- */
function render() {
  $("#app").innerHTML = wide() ? graphHtml() : listHtml();
  document.body.classList.toggle("wide", wide());
  layout();
  const row = $("#row"); if (row && row.scrollHeight > row.clientHeight) row.scrollTop = row.scrollHeight;
}
let wasWide = null;
addEventListener("resize", () => { if (wasWide !== wide()) { wasWide = wide(); render(); } else layout(); });
fetch("data/speed.json", { cache: "no-cache" }).then(r => r.json()).then(d => {
  D = d; D.flat = []; D.rows.forEach(r => r.mons.forEach(m => { m.idx = D.flat.length; D.flat.push(m); }));
  $("#upd").textContent = `更新: ${d.updated}`;
  wasWide = wide(); render();
  $("#app").insertAdjacentHTML("beforeend", `<p class="credit">${esc(d.credit)} ・ 画像: <a href="https://github.com/PokeAPI/sprites" target="_blank" rel="noopener">PokeAPI</a> ・ メガシンカ後のデータ: <a href="https://pokemonshowdown.com/" target="_blank" rel="noopener">Pokémon Showdown</a></p>`);
}).catch(e => { $("#app").innerHTML = `<div class="msg err">読み込めませんでした: ${esc(e.message)}</div>`; });
