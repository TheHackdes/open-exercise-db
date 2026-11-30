// Application state <-> URL hash, so that every view can be shared as a link.
import { emptyFilters } from "./filter.js";

const LIST_KEYS = {
  m: "muscles", r: "roles", t: "equipmentCategories", e: "equipment", c: "categories",
  d: "difficulty", mc: "mechanics", l: "laterality", mv: "movement",
};
const ID = /^[a-z0-9_-]+$/;

function safeDecode(s) {
  try {
    return decodeURIComponent(s.replace(/\+/g, " "));
  } catch {
    return "";
  }
}

export function parseHash(hash) {
  const state = { q: "", lang: null, open: null, filters: emptyFilters() };
  for (const part of String(hash ?? "").replace(/^#/, "").split("&")) {
    const i = part.indexOf("=");
    if (i < 1) continue;
    const key = part.slice(0, i);
    const value = safeDecode(part.slice(i + 1));
    if (key === "q") state.q = value;
    else if (key === "lang" && ID.test(value)) state.lang = value;
    else if (key === "ex" && ID.test(value)) state.open = value;
    else if (key === "x") state.filters.showDeprecated = value === "1";
    else if (key in LIST_KEYS) {
      const list = value.split(",").filter((v) => ID.test(v));
      if (list.length) state.filters[LIST_KEYS[key]] = list;
    }
  }
  return state;
}

export function serializeHash({ q, lang, open, filters }) {
  const parts = [];
  if (q) parts.push(`q=${encodeURIComponent(q)}`);
  for (const [key, name] of Object.entries(LIST_KEYS)) {
    const list = filters[name];
    if (name === "roles" && list.length === 1 && list[0] === "primary") continue; // default
    if (list.length) parts.push(`${key}=${list.join(",")}`);
  }
  if (filters.showDeprecated) parts.push("x=1");
  if (lang) parts.push(`lang=${lang}`);
  if (open) parts.push(`ex=${open}`);
  return parts.length ? `#${parts.join("&")}` : "";
}
