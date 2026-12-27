const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const press = (group, button) => $$("button", group).forEach(b => b.setAttribute("aria-pressed", b === button));
const segment = (id, fn) => $(id).addEventListener("click", e => { const b = e.target.closest("button"); if (b) { press($(id), b); fn(b.value); } });

/* Hero: the name always fills the screen, whatever is typed */
const name = $("#name");
function fit() {
  const stage = name.parentElement;
  name.style.fontSize = "100px";
  const width = (stage.clientWidth - 32) / name.offsetWidth, height = (stage.clientHeight - 32) / name.offsetHeight;
  name.style.fontSize = Math.max(24, Math.min(width, height) * 100) + "px";
}
name.addEventListener("input", fit);
name.addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); name.blur(); } });
name.addEventListener("blur", () => { if (!name.textContent.trim()) { name.textContent = "Marlo"; fit(); } });
$("#w").addEventListener("input", e => { name.style.fontWeight = e.target.value; e.target.nextElementSibling.value = e.target.value; fit(); });
$("#it").addEventListener("change", e => { name.style.fontStyle = e.target.checked ? "italic" : "normal"; fit(); });
segment("#cut", v => { name.style.fontFamily = v === "text" ? "var(--text)" : "var(--display)"; fit(); });
addEventListener("resize", fit);
document.fonts.ready.then(fit);
fit();

/* Interface: theme and font */
const ui = $("#interface");
segment("#theme", v => { ui.classList.toggle("dark", v === "dark"); ui.classList.toggle("light", v === "light"); });
segment("#uifont", v => v === "system" ? ui.style.setProperty("--ui-font", "var(--system)") : ui.style.removeProperty("--ui-font"));

$(".side").addEventListener("click", e => { const b = e.target.closest("button"); if (b) $$(".side button").forEach(x => x === b ? x.setAttribute("aria-current", "page") : x.removeAttribute("aria-current")); });

/* Menus open under the button that called them */
for (const b of $$("[data-menu]")) b.addEventListener("click", () => {
  const menu = $("#" + b.dataset.menu), r = b.getBoundingClientRect();
  menu.showPopover();
  menu.style.top = Math.min(r.bottom + 4, innerHeight - menu.offsetHeight - 8) + "px";
  menu.style.left = Math.max(8, Math.min(r.left, innerWidth - menu.offsetWidth - 8)) + "px";
});
$$("[popover]").forEach(m => m.addEventListener("click", e => { if (e.target.closest("button")) m.hidePopover(); }));
$("[data-dialog]").addEventListener("click", () => $("#dialog").showModal());

let timer;
$("[data-toast]").addEventListener("click", () => { $("#toast").hidden = false; clearTimeout(timer); timer = setTimeout(() => $("#toast").hidden = true, 4000); });

/* Table: status, name filter, sorting and total */
const rows = $$("#table tbody tr"), body = $("#table tbody");
let status = "";
function filter() {
  const q = $("#filter").value.trim().toLowerCase();
  let total = 0, shown = 0;
  for (const r of rows) {
    r.hidden = (status && r.dataset.s !== status) || !r.cells[1].textContent.toLowerCase().includes(q);
    if (!r.hidden) { shown++; total += +r.dataset.v; }
  }
  $("#count").textContent = shown + (shown === 1 ? " project" : " projects");
  $("#sum").textContent = "R$ " + total.toLocaleString("pt-BR", { minimumFractionDigits: 2 });
}
$("#filter").addEventListener("input", filter);
$("#status").addEventListener("click", e => { const b = e.target.closest("button"); if (!b) return; $$("#status button").forEach(x => x.setAttribute("aria-selected", x === b)); status = b.value; filter(); });
$$("[data-sort]").forEach(b => b.addEventListener("click", () => {
  const th = b.closest("th"), up = th.getAttribute("aria-sort") !== "ascending";
  $$("#table th[aria-sort]").forEach(x => x.setAttribute("aria-sort", "none"));
  th.setAttribute("aria-sort", up ? "ascending" : "descending");
  const by = b.dataset.sort === "value" ? (x, y) => x.dataset.v - y.dataset.v : (x, y) => x.cells[1].textContent.localeCompare(y.cells[1].textContent, "pt");
  body.append(...rows.sort((x, y) => up ? by(x, y) : by(y, x)));
}));

/* Single components */
$("#cmd input").addEventListener("input", e => {
  const q = e.target.value.toLowerCase(), items = $$("#cmd button");
  items.forEach(b => b.hidden = !b.textContent.toLowerCase().includes(q));
  $("#cmd p").hidden = items.some(b => !b.hidden);
});
$("#cal").addEventListener("click", e => { const b = e.target.closest("button"); if (b) { press($("#cal"), b); $("#cal .badge").textContent = b.textContent + " selected"; } });
$("#signup").addEventListener("submit", e => {
  e.preventDefault();
  const mail = $("#em"), ok = mail.value && mail.checkValidity();
  mail.setAttribute("aria-invalid", !ok);
  $("#emh").textContent = ok ? "Looks good. This is a demo, so nothing was sent." : "Enter an email such as ines@exemplo.com.br.";
  if (!ok) mail.focus();
});

/* Features and glyphs */
$$(".feats .switch").forEach(s => s.addEventListener("change", () => { const t = s.id.slice(2); $(`[data-f="${t}"]`).style.fontFeatureSettings = s.checked ? `"${t}"` : "normal"; }));
$("#set").addEventListener("click", async e => {
  const b = e.target.closest("button");
  if (!b) return;
  press($("#set"), b);
  $("#big").textContent = b.textContent;
  $("#code").textContent = "U+" + b.textContent.codePointAt(0).toString(16).toUpperCase().padStart(4, "0");
  await copy(b.textContent, $("#copied"));
});
async function copy(text, label, idle = "") {
  try { await navigator.clipboard.writeText(text); label.textContent = "Copied"; } catch { label.textContent = "Select and copy"; }
  setTimeout(() => label.textContent = idle, 1500);
}
$("#copy").addEventListener("click", e => copy($("#css").textContent, e.target, "Copy"));
