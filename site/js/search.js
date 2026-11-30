// Full-text search over names, aliases, muscles, equipment and descriptions, in every language at once.

export const normalize = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

const FIELDS = ["name_en", "name_fr", "aliases_en", "aliases_fr", "muscles", "equipment", "categories", "desc_en", "desc_fr"];
const BOOST = { name_en: 6, name_fr: 6, aliases_en: 4, aliases_fr: 4, muscles: 2, equipment: 2, categories: 1.5 };
// words too common to help ranking (both languages)
const STOP = new Set("a au aux de des du en et la le les un une avec sur the of with on to and or".split(" "));

function labelsOf(nodes) {
  const map = new Map();
  for (const n of nodes) {
    const words = [];
    for (const l of Object.values(n.labels ?? {})) words.push(l.name, ...(l.synonyms ?? []));
    map.set(n.id, words.filter(Boolean).join(" "));
  }
  return map;
}

export function toDocuments(cat) {
  const t = cat.taxonomies;
  const muscles = labelsOf(t.muscles);
  const equipment = labelsOf(t.equipment);
  const categories = labelsOf(t.categories);
  return cat.exercises.map((e) => {
    const doc = { id: e.id };
    for (const lang of ["en", "fr"]) {
      const tr = e.i18n[lang] ?? {};
      doc[`name_${lang}`] = tr.name ?? "";
      doc[`aliases_${lang}`] = (tr.aliases ?? []).join(" · ");
      doc[`desc_${lang}`] = tr.description ?? "";
    }
    doc.muscles = [...e.muscles.primary, ...(e.muscles.secondary ?? [])].map((m) => muscles.get(m)).join(" ");
    doc.equipment = e.equipment.filter((q) => q.role !== "optional")
      .flatMap((q) => [q.id, ...(q.alternatives ?? [])]).map((q) => equipment.get(q)).join(" ");
    doc.categories = e.categories.map((c) => categories.get(c)).join(" ");
    return doc;
  });
}

export function buildIndex(MiniSearch, cat) {
  const ms = new MiniSearch({
    fields: FIELDS,
    idField: "id",
    processTerm: (term) => {
      const t = normalize(term);
      return STOP.has(t) ? null : t;
    },
    searchOptions: {
      boost: BOOST,
      prefix: (term) => term.length >= 2,
      fuzzy: (term) => (term.length >= 5 ? 0.25 : false),
      combineWith: "AND",
    },
  });
  ms.addAll(toDocuments(cat));
  return ms;
}

/** Results sorted by relevance; falls back to OR when AND finds nothing (long, partly wrong queries). */
export function search(ms, query) {
  if (!query.trim()) return [];
  const results = ms.search(query);
  return results.length ? results : ms.search(query, { combineWith: "OR" });
}
