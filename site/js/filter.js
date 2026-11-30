// Faceted filtering. Pure functions: no DOM, tested with `node --test site/tests/*.test.js`.

export const emptyFilters = () => ({
  muscles: [],
  roles: ["primary"],
  equipmentCategories: [],
  equipment: [],
  categories: [],
  difficulty: [],
  mechanics: [],
  laterality: [],
  movement: [],
  showDeprecated: false,
});

// facet name -> values of an exercise for that facet
export const FACETS = {
  equipmentCategories: (e) => e.equipment_categories,
  equipment: (e) => e.equipment_ids,
  categories: (e) => e.categories,
  difficulty: (e) => [e.difficulty],
  mechanics: (e) => [e.bio.mechanics],
  laterality: (e) => [e.bio.laterality],
  movement: (e) => [e.bio.movement_pattern],
};

const hasAny = (values, wanted) => wanted.some((w) => values.includes(w));
const musclePool = (e, roles) => [...new Set(roles.flatMap((r) => e.muscle_filter[r] ?? []))];

function matches(e, f, skip) {
  if (e.deprecated && !f.showDeprecated) return false;
  if (skip !== "muscles" && f.muscles.length && !hasAny(musclePool(e, f.roles), f.muscles)) return false;
  for (const [facet, values] of Object.entries(FACETS)) {
    if (facet !== skip && f[facet].length && !hasAny(values(e), f[facet])) return false;
  }
  return true;
}

/** Exercises matching every facet (OR between the values of one facet, AND between facets). */
export const applyFilters = (list, f) => list.filter((e) => matches(e, f));

/** Number of exercises per value of `facet`, with all the OTHER filters applied. */
export function facetCounts(list, f, facet) {
  const counts = {};
  for (const e of list) {
    if (!matches(e, f, facet)) continue;
    const values = facet === "muscles" ? musclePool(e, f.roles) : FACETS[facet](e);
    for (const v of values) if (v != null) counts[v] = (counts[v] ?? 0) + 1;
  }
  return counts;
}

/** Number of selected values (shown on the mobile "Filters (n)" button). */
export const activeCount = (f) =>
  f.muscles.length + Object.keys(FACETS).reduce((n, k) => n + f[k].length, 0) + (f.showDeprecated ? 1 : 0);
