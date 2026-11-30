// Open Exercise DB explorer — UI. Data logic lives in filter.js / search.js / state.js (unit-tested).
import MiniSearch from "../vendor/minisearch.js";
import { applyFilters, facetCounts, emptyFilters, activeCount, FACETS } from "./filter.js";
import { buildIndex, search, normalize } from "./search.js";
import { parseHash, serializeHash } from "./state.js";
import { makeT, STRINGS } from "./i18n.js";

const REPO = "https://github.com/TheHackdes/open-exercise-db";
const TYPE_ORDER = ["bodyweight", "free_weight", "machine", "cable", "elastic", "suspension", "cardio", "none"];
const EQUIP_GROUPS = ["free_weight", "machine", "cable", "elastic", "suspension", "support", "accessory", "cardio", "bodyweight", "none"];
const GROUP_ORDER = [
  "chest", "back", "shoulders", "upper_arm_anterior", "upper_arm_posterior", "forearm", "abdominals", "lower_back",
  "glutes", "thigh_anterior", "hamstrings", "adductors", "hip_flexors", "calves", "shin", "rotator_cuff", "neck",
];
const DIFFICULTY = ["beginner", "intermediate", "advanced"];
const ROLES = ["primary", "secondary", "stabilizers"];
const $ = (sel, root = document) => root.querySelector(sel);

// ------------------------------------------------------------------ tiny DOM helper (no innerHTML: data is text)
function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs ?? {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.className = v;
    else if (k === "dataset") Object.assign(el.dataset, v);
    else if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat(Infinity)) {
    if (c == null || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
  return el;
}

// ------------------------------------------------------------------ state
let cat = null;
let index = null;
let byId = new Map();
let nodes = {};          // kind -> Map(id -> node)
let state = parseHash(location.hash);
let lang = pickLang();
let t = makeT(lang);
let lastFocus = null;

function pickLang() {
  const supported = Object.keys(STRINGS);
  if (state.lang && supported.includes(state.lang)) return state.lang;
  try {
    const saved = localStorage.getItem("oedb-lang");
    if (supported.includes(saved)) return saved;
  } catch { /* private mode */ }
  return (navigator.languages ?? [navigator.language]).some((l) => /^en\b/i.test(l)) &&
    !(navigator.languages ?? []).some((l) => /^fr\b/i.test(l)) ? "en" : "fr";
}

function commit({ push = false } = {}) {
  const hash = serializeHash(state);
  const url = hash || location.pathname + location.search;
  if (url !== (location.hash || location.pathname + location.search)) history[push ? "pushState" : "replaceState"](null, "", url);
  render();
}

// ------------------------------------------------------------------ labels
const label = (kind, id) => {
  const n = nodes[kind]?.get(id);
  return n?.labels?.[lang]?.name ?? n?.labels?.en?.name ?? id;
};
const vlabel = (vocab, id) => {
  const n = (cat.taxonomies.vocabularies[vocab] ?? []).find((x) => x.id === id);
  return n?.labels?.[lang]?.name ?? n?.labels?.en?.name ?? id;
};
const text = (e, field) => e.i18n[lang]?.[field] ?? e.i18n.en?.[field];
const nameOf = (e) => text(e, "name") ?? e.id;
const isFallback = (e) => lang !== "en" && ["name", "instructions", "description"].some((f) => e.i18n.en?.[f] && !e.i18n[lang]?.[f]);

// ------------------------------------------------------------------ static strings
function applyStrings() {
  document.documentElement.lang = lang;
  for (const el of document.querySelectorAll("[data-t]")) el.textContent = t(el.dataset.t);
  for (const el of document.querySelectorAll("[data-t-label]")) {
    el.setAttribute("aria-label", t(el.dataset.tLabel));
    el.title = t(el.dataset.tLabel);
  }
  $("#q").placeholder = t("searchPlaceholder");
  const contributing = `${REPO}/blob/main/${lang === "fr" ? "CONTRIBUTING.fr.md" : "CONTRIBUTING.md"}`;
  $("#link-contribute").href = contributing;
  $("#foot-contribute").href = contributing;
  $("#lang-switch").setAttribute("aria-label", t("language"));
  for (const b of document.querySelectorAll("#lang-switch button")) b.setAttribute("aria-pressed", String(b.dataset.lang === lang));
  if (cat) {
    $("#version").textContent = `v${cat.version}`;
    $("#notice").textContent = t("dataNotice", { v: cat.version });
    $("#attribution").textContent = cat.attribution;
  }
}

// ------------------------------------------------------------------ facets (built once per language, updated on render)
function chip(facet, value, text) {
  return h("button", { type: "button", class: "chip", "aria-pressed": "false", dataset: { facet, value } },
    h("span", {}, text), h("span", { class: "n" }));
}

function check(facet, value, text, level) {
  return h("li", { dataset: { text: normalize(text) } },
    h("label", { class: `check${level ? ` lvl-${level}` : ""}` },
      h("input", { type: "checkbox", dataset: { facet, value } }), h("span", {}, text), h("span", { class: "n", dataset: { facet, value } })));
}

function subsearch(listId, placeholder) {
  return h("input", {
    type: "search", class: "subsearch", placeholder, "aria-label": placeholder, "aria-controls": listId,
    oninput: (ev) => refreshChecklist($(`#${listId}`), normalize(ev.target.value)),
  });
}

function facetSection(title, ...content) {
  const id = `f-${normalize(title).replace(/[^a-z]+/g, "-")}`;
  return h("section", { class: "facet", "aria-labelledby": id }, h("h3", { class: "facet__title", id }, title), content);
}

function buildFacets() {
  const tax = cat.taxonomies;
  const used = (key) => new Set(cat.exercises.flatMap((e) => (key === "difficulty" ? [e.difficulty] : FACETS[key](e))));

  // equipment
  const types = used("equipmentCategories");
  const eqUsed = used("equipment");
  const eqList = h("ul", { class: "checklist", id: "list-equipment" });
  for (const group of EQUIP_GROUPS) {
    const items = tax.equipment.filter((q) => q.category === group && eqUsed.has(q.id))
      .sort((a, b) => label("equipment", a.id).localeCompare(label("equipment", b.id), lang));
    if (!items.length) continue;
    eqList.append(h("li", { class: "checklist__group", dataset: { group: "1" } }, t(`type_${group}`)));
    for (const q of items) eqList.append(check("equipment", q.id, label("equipment", q.id)));
  }

  // muscles: group chips + precise tree
  const groups = GROUP_ORDER.filter((g) => nodes.muscles.has(g));
  const muscleList = h("ul", { class: "checklist", id: "list-muscles" });
  const children = (parent) => tax.muscles.filter((m) => m.parent === parent)
    .sort((a, b) => label("muscles", a.id).localeCompare(label("muscles", b.id), lang));
  for (const g of groups) {
    const kids = children(g);
    if (!kids.length) continue;
    muscleList.append(h("li", { class: "checklist__group", dataset: { group: "1" } }, label("muscles", g)));
    for (const m of kids) {
      muscleList.append(check("muscles", m.id, label("muscles", m.id), m.level));
      for (const p of children(m.id)) muscleList.append(check("muscles", p.id, label("muscles", p.id), p.level));
    }
  }

  const movement = h("ul", { class: "checklist checklist--flat", id: "list-movement" },
    [...used("movement")].sort((a, b) => vlabel("movement_pattern", a).localeCompare(vlabel("movement_pattern", b), lang))
      .map((v) => check("movement", v, vlabel("movement_pattern", v))));

  const roleToggle = h("label", { class: "toggle" },
    h("input", { type: "checkbox", id: "roles-toggle" }), h("span", {}, t("includeSecondary")));

  const sections = [
    facetSection(t("equipmentType"),
      h("div", { class: "chips" }, TYPE_ORDER.filter((x) => types.has(x)).map((x) => chip("equipmentCategories", x, t(`type_${x}`)))),
      h("details", { class: "more" }, h("summary", {}, t("equipmentPrecise")), subsearch("list-equipment", t("equipmentSearch")), eqList)),
    facetSection(t("muscles"),
      h("div", { class: "chips" }, groups.map((g) => chip("muscles", g, label("muscles", g)))),
      roleToggle,
      h("details", { class: "more" }, h("summary", {}, t("musclesPrecise")), subsearch("list-muscles", t("muscleSearch")), muscleList)),
    facetSection(t("discipline"),
      h("div", { class: "chips" }, tax.categories.filter((c) => used("categories").has(c.id))
        .sort((a, b) => label("categories", a.id).localeCompare(label("categories", b.id), lang))
        .map((c) => chip("categories", c.id, label("categories", c.id))))),
    facetSection(t("difficulty"),
      h("div", { class: "chips" }, DIFFICULTY.filter((d) => used("difficulty").has(d)).map((d) => chip("difficulty", d, t(`diff_${d}`))))),
    facetSection(t("mechanics"),
      h("div", { class: "chips" }, [...used("mechanics")].sort().map((v) => chip("mechanics", v, vlabel("mechanics", v))))),
    facetSection(t("laterality"),
      h("div", { class: "chips" }, ["bilateral", "unilateral", "alternating"].filter((v) => used("laterality").has(v))
        .map((v) => chip("laterality", v, vlabel("laterality", v))))),
    facetSection(t("movement"),
      h("details", { class: "more" }, h("summary", {}, t("movement")), subsearch("list-movement", t("movementSearch")), movement)),
  ];
  if (cat.exercises.some((e) => e.deprecated)) {
    sections.push(h("section", { class: "facet" }, h("label", { class: "toggle" },
      h("input", { type: "checkbox", id: "deprecated-toggle" }), h("span", {}, t("showDeprecated")))));
  }
  $("#facets").replaceChildren(...sections);
}

function toggleValue(facet, value) {
  const list = state.filters[facet];
  state.filters[facet] = list.includes(value) ? list.filter((v) => v !== value) : [...list, value];
  state.open = null;
  commit();
}

function refreshChecklist(list, query = list.dataset.query ?? "") {
  list.dataset.query = query;
  let group = null;
  let groupVisible = false;
  const flushGroup = () => { if (group) group.hidden = !groupVisible; };
  for (const li of list.children) {
    if (li.dataset.group) { flushGroup(); group = li; groupVisible = false; continue; }
    const input = li.querySelector("input");
    const n = Number(li.querySelector(".n").textContent || 0);
    const visible = input.checked || (n > 0 && (!query || li.dataset.text.includes(query)));
    li.hidden = !visible;
    if (visible) groupVisible = true;
  }
  flushGroup();
}

function updateFacets(base) {
  const counts = {};
  for (const facet of ["muscles", ...Object.keys(FACETS)]) counts[facet] = facetCounts(base, state.filters, facet);
  for (const el of $("#facets").querySelectorAll("[data-facet]")) {
    const { facet, value } = el.dataset;
    const n = counts[facet]?.[value] ?? 0;
    const selected = state.filters[facet].includes(value);
    if (el.matches("button.chip")) {
      el.setAttribute("aria-pressed", String(selected));
      el.classList.toggle("is-empty", n === 0);
      el.querySelector(".n").textContent = n;
    } else if (el.matches("input")) {
      el.checked = selected;
      el.closest(".check").classList.toggle("is-empty", n === 0);
    } else {
      el.textContent = n;
    }
  }
  for (const list of $("#facets").querySelectorAll(".checklist")) refreshChecklist(list);
  const roles = $("#roles-toggle");
  if (roles) roles.checked = state.filters.roles.length > 1;
  const dep = $("#deprecated-toggle");
  if (dep) dep.checked = state.filters.showDeprecated;
}

// ------------------------------------------------------------------ results
function activeChips() {
  const items = [];
  const add = (facet, value, text) => items.push(h("li", {}, h("button", {
    type: "button", "aria-label": `${text} — ${t("close")}`, onclick: () => toggleValue(facet, value),
  }, text)));
  for (const v of state.filters.equipmentCategories) add("equipmentCategories", v, t(`type_${v}`));
  for (const v of state.filters.equipment) add("equipment", v, label("equipment", v));
  for (const v of state.filters.muscles) add("muscles", v, label("muscles", v));
  for (const v of state.filters.categories) add("categories", v, label("categories", v));
  for (const v of state.filters.difficulty) add("difficulty", v, t(`diff_${v}`));
  for (const v of state.filters.mechanics) add("mechanics", v, vlabel("mechanics", v));
  for (const v of state.filters.laterality) add("laterality", v, vlabel("laterality", v));
  for (const v of state.filters.movement) add("movement", v, vlabel("movement_pattern", v));
  $("#active").replaceChildren(...items);
}

function levelBars(d) {
  const n = DIFFICULTY.indexOf(d) + 1;
  if (!n) return null;
  return h("span", { class: "level", dataset: { n: String(n) }, title: t(`diff_${d}`) },
    h("i"), h("i"), h("i"), h("span", { class: "visually-hidden" }, t(`diff_${d}`)));
}

function statusTag(e) {
  if (e.deprecated) return h("span", { class: "tag tag--warn" }, t("deprecated"));
  if (e.status === "validated") return h("span", { class: "tag tag--ok" }, t("statusValidated"));
  if (e.status === "referenced") return h("span", { class: "tag tag--ok" }, t("statusReferenced"));
  return null;
}

function row(e) {
  const alias = text(e, "aliases")?.[0];
  const primary = e.muscles.primary.map((m) => label("muscles", m));
  const mainEq = e.equipment.filter((q) => q.role === "primary").map((q) => label("equipment", q.id));
  const href = serializeHash({ ...state, open: e.id }) || "#";
  return h("li", { class: "row" }, h("a", { href, "aria-current": state.open === e.id ? "true" : null, dataset: { id: e.id } },
    h("span", { class: "row__name" }, nameOf(e), alias && alias !== nameOf(e) ? h("span", { class: "row__alias" }, alias) : null),
    h("span", { class: "row__sub" }, h("b", {}, primary.join(" · ")), mainEq.length ? h("span", { class: "row__eq" }, ` — ${mainEq.join(", ")}`) : null),
    h("span", { class: "row__meta" }, e.media?.length ? h("span", { class: "tag tag--anim" }, `▶ ${t("animated")}`) : null,
      statusTag(e), h("span", { class: "tag" }, label("categories", e.categories[0])), levelBars(e.difficulty))));
}

function emptyState() {
  return h("li", { class: "state" }, h("strong", {}, t("noResults")), t("noResultsHint"), h("br"),
    h("button", { type: "button", class: "ghost-btn", onclick: resetAll }, t("reset")));
}

function resetAll() {
  state = { ...state, q: "", open: null, filters: emptyFilters() };
  $("#q").value = "";
  commit();
}

function render() {
  if (!cat) return;
  const q = state.q.trim();
  let base;
  if (q) base = search(index, q).map((r) => byId.get(r.id)).filter(Boolean);
  else base = [...cat.exercises].sort((a, b) => nameOf(a).localeCompare(nameOf(b), lang));
  const results = applyFilters(base, state.filters);

  $("#count").textContent = results.length === 1 ? t("result") : t("results", { n: results.length });
  $("#sort").textContent = results.length > 1 ? `· ${q ? t("sortRelevance") : t("sortAlpha")}` : "";
  $("#list").replaceChildren(...(results.length ? results.map(row) : [emptyState()]));
  activeChips();
  updateFacets(base);

  const n = activeCount(state.filters);
  const btn = $("#filters-open");
  btn.textContent = n ? `${t("filters")} (${n})` : t("filters");
  btn.classList.toggle("has-active", n > 0);
  $("#filters-apply").textContent = t("showResults", { n: results.length });
  $("#reset").disabled = n === 0 && !q;
  renderDetail();
}

// ------------------------------------------------------------------ detail pane
function muscleLink(id, role) {
  const href = serializeHash({ q: "", lang: state.lang, open: null, filters: { ...emptyFilters(), muscles: [id] } });
  return h("a", { class: `m m--${role}`, href }, label("muscles", id));
}

function exerciseLink(id) {
  const e = byId.get(id);
  return e ? h("a", { class: "ghost-btn", href: serializeHash({ ...state, open: id }) }, nameOf(e)) : null;
}

const reduceMotion = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

function mediaBlock(e) {
  const list = (e.media ?? []).filter((m) => m.kind === "animation" || m.kind === "video");
  if (!list.length) return null;
  let current = list.find((m) => m.main) ?? list[0];
  const video = h("video", {
    class: "anim__video", loop: true, muted: true, playsinline: true, preload: "metadata",
    width: "720", height: "720", "aria-label": `${t("animation")} — ${nameOf(e)}`,
  });
  video.muted = true;
  const toggle = h("button", { type: "button", class: "anim__play", "aria-label": t("pause") });
  const sync = () => {
    toggle.textContent = video.paused ? "▶" : "❚❚";
    toggle.setAttribute("aria-label", video.paused ? t("play") : t("pause"));
  };
  video.addEventListener("play", sync);
  video.addEventListener("pause", sync);
  toggle.addEventListener("click", () => (video.paused ? video.play() : video.pause()));
  const load = (m) => {
    current = m;
    video.poster = m.poster ?? "";
    // WebM keeps the transparency; MP4 is the universal fallback (same background colour as the frame)
    const sources = [...(m.alternates ?? []).filter((p) => p.endsWith(".webm")), m.path].map((src) =>
      h("source", { src, type: src.endsWith(".webm") ? "video/webm" : "video/mp4" }));
    video.replaceChildren(...sources);
    video.load();
    if (!reduceMotion()) video.play().catch(() => {});
    sync();
    for (const b of views?.querySelectorAll("button") ?? []) b.setAttribute("aria-pressed", String(b.dataset.id === m.id));
  };
  const views = list.length > 1 ? h("div", { class: "seg anim__views", role: "group", "aria-label": t("view") },
    list.map((m) => h("button", { type: "button", dataset: { id: m.id }, onclick: () => load(m) }, t(`angle_${m.angle ?? "other"}`)))) : null;
  const legend = h("ul", { class: "anim__legend" }, ROLES.filter((r) => e.muscles[r]?.length).map((r) =>
    h("li", { class: `dot dot--${r}` }, t(r))));
  load(current);
  return h("figure", { class: "anim" },
    h("div", { class: "anim__stage" }, video, toggle),
    h("figcaption", { class: "anim__bar" }, legend, views),
    h("p", { class: "anim__note" }, t("animationNote"), " ", current.license ? `· ${current.license}` : ""));
}

function section(title, ...content) {
  return h("section", { class: "section" }, h("h3", {}, title), content);
}

function detailContent(e) {
  const tr = (f) => text(e, f) ?? [];
  const aliases = tr("aliases");
  const b = e.bio;
  const props = [
    [t("movement"), vlabel("movement_pattern", b.movement_pattern)],
    [t("mechanics"), vlabel("mechanics", b.mechanics)],
    [t("laterality"), vlabel("laterality", b.laterality)],
    [t("resistance"), vlabel("resistance", b.resistance)],
    [t("force"), b.force && vlabel("force", b.force)],
    [t("kineticChain"), b.kinetic_chain && vlabel("kinetic_chain", b.kinetic_chain)],
    [t("contraction"), (b.contraction ?? []).map((v) => vlabel("contraction", v)).join(", ")],
    [t("planes"), (b.planes ?? []).map((v) => vlabel("plane", v)).join(", ")],
    [t("bodyPosition"), b.body_position && vlabel("body_position", b.body_position)],
    [t("joints"), (b.joints ?? []).map((v) => vlabel("joint", v)).join(", ")],
    [t("environment"), (e.environment ?? []).map((v) => vlabel("environment", v)).join(", ")],
    [t("tracking"), e.tracking.map((v) => vlabel("tracking", v)).join(", ")],
    [t("difficulty"), e.difficulty && t(`diff_${e.difficulty}`)],
  ].filter(([, v]) => v);
  const variants = cat.exercises.filter((x) => x.variant_of === e.id && !x.deprecated).map((x) => x.id);
  const reportUrl = `${REPO}/issues/new?template=data-error.yml&title=${encodeURIComponent(`[${e.id}] `)}`;
  const status = e.status === "proposed" ? h("span", { class: "tag tag--warn" }, t("statusProposed")) : statusTag(e);

  const copyBtn = h("button", {
    type: "button", class: "ghost-btn",
    onclick: async (ev) => {
      const btn = ev.currentTarget;
      try { await navigator.clipboard.writeText(location.href); btn.textContent = t("copied"); } catch { /* ignore */ }
      setTimeout(() => { btn.textContent = t("copyLink"); }, 1600);
    },
  }, t("copyLink"));

  return [
    h("div", { class: "detail__bar" },
      h("button", { type: "button", class: "ghost-btn", id: "detail-close", onclick: closeDetail },
        h("span", { "aria-hidden": "true" }, "←"), t("close")),
      h("span", { class: "spacer" }), copyBtn,
      h("a", { class: "ghost-btn", href: reportUrl, target: "_blank", rel: "noopener" }, t("reportError"))),
    h("div", { class: "detail__body" },
      h("div", { class: "detail__eyebrow" }, e.categories.map((c) => h("span", { class: "tag" }, label("categories", c))), status),
      h("h2", { id: "detail-title", tabindex: "-1" }, nameOf(e)),
      aliases.length ? h("p", { class: "detail__aliases" }, aliases.join(" · ")) : null,
      isFallback(e) ? h("p", { class: "callout" }, t("untranslated")) : null,
      e.deprecated ? h("p", { class: "callout callout--warn" }, `${t("deprecated")} (${e.deprecated.since}). `,
        e.deprecated.replaced_by ? [t("replacedBy"), " ", exerciseLink(e.deprecated.replaced_by)] : null) : null,
      mediaBlock(e),
      text(e, "description") ? h("p", { class: "detail__desc" }, text(e, "description")) : null,
      section(t("muscles"), h("div", { class: "muscles" }, ROLES.filter((r) => e.muscles[r]?.length).map((r) =>
        h("div", { class: "muscles__row" }, h("span", { class: "muscles__role" }, t(r)),
          h("div", { class: "mchips" }, e.muscles[r].map((m) => muscleLink(m, r))))))),
      tr("instructions").length ? section(t("instructions"), h("ol", { class: "steps" }, tr("instructions").map((s) => h("li", {}, s)))) : null,
      tr("tips").length || tr("common_mistakes").length ? h("div", { class: "cols" },
        tr("tips").length ? section(t("tips"), h("ul", { class: "bullets" }, tr("tips").map((s) => h("li", {}, s)))) : h("div"),
        tr("common_mistakes").length ? section(t("mistakes"), h("ul", { class: "bullets" }, tr("common_mistakes").map((s) => h("li", {}, s)))) : null) : null,
      section(t("equipment"), h("ul", { class: "eq" }, e.equipment.map((q) => h("li", {},
        h("b", {}, label("equipment", q.id)),
        q.alternatives?.length ? h("span", { class: "alt" }, `${t("alternatives")} ${q.alternatives.map((a) => label("equipment", a)).join(", ")}`) : null,
        q.role !== "primary" ? h("span", { class: "role" }, `(${t(q.role === "secondary" ? "roleSecondary" : "roleOptional")})`) : null)))),
      section(t("properties"), h("dl", { class: "props" }, props.flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)]))),
      e.variant_of && byId.has(e.variant_of) ? section(t("variantOf"), h("ul", { class: "variants" }, h("li", {}, exerciseLink(e.variant_of)))) : null,
      variants.length ? section(t("variants"), h("ul", { class: "variants" }, variants.map((id) => h("li", {}, exerciseLink(id))))) : null,
      e.status === "proposed" ? h("p", { class: "callout callout--warn" }, t("draftNotice")) : null),
  ];
}

let shownId = null;
function renderDetail() {
  const pane = $("#detail");
  const e = state.open && byId.get(state.open);
  if (!e) {
    if (!pane.hidden) {
      pane.hidden = true;
      $("#scrim").hidden = true;
      syncLock();
      document.title = "Open Exercise DB";
      const back = (lastFocus && document.contains(lastFocus) && lastFocus) || $(`#list a[data-id="${shownId}"]`);
      back?.focus({ preventScroll: false });
    }
    shownId = null;
    return;
  }
  if (shownId === e.id && pane.dataset.lang === lang) return;
  if (pane.hidden && !lastFocus) lastFocus = document.activeElement;
  pane.replaceChildren(...detailContent(e));
  pane.dataset.lang = lang;
  pane.hidden = false;
  pane.scrollTop = 0;
  $("#scrim").hidden = false;
  syncLock();
  document.title = `${nameOf(e)} — Open Exercise DB`;
  shownId = e.id;
  $("#detail-title").focus({ preventScroll: true });
}

function closeDetail() {
  state.open = null;
  commit();
  lastFocus = null;
}

function syncLock() {
  const locked = !$("#detail").hidden || $("#filters").classList.contains("is-open");
  document.body.classList.toggle("locked", locked);
}

// ------------------------------------------------------------------ events
function setLang(next) {
  if (next === lang) return;
  lang = next;
  t = makeT(lang);
  state.lang = lang;
  try { localStorage.setItem("oedb-lang", lang); } catch { /* ignore */ }
  applyStrings();
  buildFacets();
  commit();
}

function toggleTheme() {
  const root = document.documentElement;
  const dark = root.dataset.theme === "dark" ||
    (root.dataset.theme === "auto" && matchMedia("(prefers-color-scheme: dark)").matches);
  root.dataset.theme = dark ? "light" : "dark";
  try { localStorage.setItem("oedb-theme", root.dataset.theme); } catch { /* ignore */ }
}

function openFilters(open) {
  const panel = $("#filters");
  panel.classList.toggle("is-open", open);
  $("#filters-open").setAttribute("aria-expanded", String(open));
  if (open) panel.setAttribute("role", "dialog"), panel.setAttribute("aria-modal", "true");
  else panel.removeAttribute("role"), panel.removeAttribute("aria-modal");
  syncLock();
  if (open) $("#filters-close").focus();
  else $("#filters-open").focus();
}

function trapFocus(ev, container) {
  const focusable = [...container.querySelectorAll("a[href], button:not([disabled]), input, [tabindex='-1']")]
    .filter((el) => el.offsetParent !== null || el === document.activeElement);
  if (!focusable.length) return;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  if (ev.shiftKey && document.activeElement === first) { ev.preventDefault(); last.focus(); }
  else if (!ev.shiftKey && document.activeElement === last) { ev.preventDefault(); first.focus(); }
}

function bindEvents() {
  const input = $("#q");
  input.addEventListener("input", () => {
    state.q = input.value;
    state.open = null;
    commit();
  });

  $("#facets").addEventListener("click", (ev) => {
    const btn = ev.target.closest("button.chip");
    if (btn) toggleValue(btn.dataset.facet, btn.dataset.value);
  });
  $("#facets").addEventListener("change", (ev) => {
    const el = ev.target;
    if (el.id === "roles-toggle") state.filters.roles = el.checked ? [...ROLES] : ["primary"];
    else if (el.id === "deprecated-toggle") state.filters.showDeprecated = el.checked;
    else if (el.dataset.facet) return toggleValue(el.dataset.facet, el.dataset.value);
    else return;
    commit();
  });
  $("#reset").addEventListener("click", resetAll);
  $("#filters-open").addEventListener("click", () => openFilters(true));
  $("#filters-close").addEventListener("click", () => openFilters(false));
  $("#filters-apply").addEventListener("click", () => openFilters(false));
  $("#scrim").addEventListener("click", closeDetail);
  $("#theme-toggle").addEventListener("click", toggleTheme);
  $("#lang-switch").addEventListener("click", (ev) => {
    const b = ev.target.closest("button[data-lang]");
    if (b) setLang(b.dataset.lang);
  });
  $("#list").addEventListener("click", (ev) => {
    const a = ev.target.closest("a[data-id]");
    if (a) lastFocus = a;
  });

  window.addEventListener("hashchange", () => {
    const next = parseHash(location.hash);
    if (next.lang && next.lang !== lang && STRINGS[next.lang]) {
      lang = next.lang; t = makeT(lang); applyStrings(); buildFacets();
    }
    state = { ...next, lang: next.lang ?? state.lang };
    if (input.value !== state.q) input.value = state.q;
    render();
  });

  document.addEventListener("keydown", (ev) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement?.tagName);
    if (ev.key === "/" && !typing && !ev.ctrlKey && !ev.metaKey && !ev.altKey) {
      ev.preventDefault();
      if (!$("#detail").hidden) closeDetail();
      input.focus();
      input.select();
    } else if (ev.key === "Escape") {
      if (!$("#detail").hidden) { ev.preventDefault(); closeDetail(); }
      else if ($("#filters").classList.contains("is-open")) openFilters(false);
      else if (document.activeElement === input && input.value) { input.value = ""; state.q = ""; commit(); }
    } else if (ev.key === "Tab") {
      if (!$("#detail").hidden) trapFocus(ev, $("#detail"));
      else if ($("#filters").classList.contains("is-open")) trapFocus(ev, $("#filters"));
    }
  });
}

// ------------------------------------------------------------------ boot
async function main() {
  applyStrings();
  bindEvents();
  $("#q").value = state.q;
  try {
    const res = await fetch("data/catalog.json");
    if (!res.ok) throw new Error(res.status);
    cat = await res.json();
  } catch (err) {
    console.error(err);
    $("#list").replaceChildren(h("li", { class: "state" }, h("strong", {}, t("loadError"))));
    return;
  }
  byId = new Map(cat.exercises.map((e) => [e.id, e]));
  for (const kind of ["muscles", "equipment", "categories"]) nodes[kind] = new Map(cat.taxonomies[kind].map((n) => [n.id, n]));
  index = buildIndex(MiniSearch, cat);
  applyStrings();
  buildFacets();
  render();
}

main();
