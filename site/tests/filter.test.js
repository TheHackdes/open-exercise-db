import test from "node:test";
import assert from "node:assert/strict";
import { applyFilters, facetCounts, emptyFilters, activeCount } from "../js/filter.js";

const ex = (id, over = {}) => ({
  id, status: "proposed", deprecated: null, categories: ["strength"], difficulty: "beginner",
  equipment_categories: ["free_weight"], equipment_ids: ["barbell"],
  muscle_filter: { primary: ["chest", "pectoralis_major"], secondary: ["triceps_brachii"], stabilizers: [] },
  bio: { mechanics: "compound", laterality: "bilateral", movement_pattern: "horizontal_push" },
  ...over,
});
const data = [
  ex("a"),
  ex("b", {
    equipment_categories: ["machine"], equipment_ids: ["leg_press_machine"],
    muscle_filter: { primary: ["quadriceps_femoris"], secondary: [], stabilizers: ["chest"] },
  }),
  ex("old", { deprecated: { since: "0.2.0" } }),
];
const ids = (list) => list.map((e) => e.id);

test("no filter returns everything except deprecated", () => {
  assert.deepEqual(ids(applyFilters(data, emptyFilters())), ["a", "b"]);
  assert.equal(applyFilters(data, { ...emptyFilters(), showDeprecated: true }).length, 3);
});

test("muscle filter uses ancestors, primary role only by default", () => {
  assert.deepEqual(ids(applyFilters(data, { ...emptyFilters(), muscles: ["chest"] })), ["a"]);
});

test("roles widen the muscle filter to secondary and stabilizers", () => {
  const f = { ...emptyFilters(), muscles: ["chest"], roles: ["primary", "secondary", "stabilizers"] };
  assert.deepEqual(ids(applyFilters(data, f)), ["a", "b"]);
});

test("OR inside a facet, AND across facets", () => {
  const f = { ...emptyFilters(), equipmentCategories: ["machine", "cable"] };
  assert.deepEqual(ids(applyFilters(data, f)), ["b"]);
  assert.equal(applyFilters(data, { ...f, difficulty: ["advanced"] }).length, 0);
});

test("facetCounts ignores the facet's own selection", () => {
  const counts = facetCounts(data, { ...emptyFilters(), equipmentCategories: ["machine"] }, "equipmentCategories");
  assert.equal(counts.free_weight, 1);
  assert.equal(counts.machine, 1);
});

test("facetCounts for muscles honours the roles", () => {
  const counts = facetCounts(data, emptyFilters(), "muscles");
  assert.equal(counts.chest, 1);
  assert.equal(counts.quadriceps_femoris, 1);
});

test("activeCount counts selected values, not the default role", () => {
  assert.equal(activeCount(emptyFilters()), 0);
  assert.equal(activeCount({ ...emptyFilters(), muscles: ["chest"], difficulty: ["beginner", "advanced"] }), 3);
});
