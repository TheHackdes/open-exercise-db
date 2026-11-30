import test from "node:test";
import assert from "node:assert/strict";
import { parseHash, serializeHash } from "../js/state.js";
import { emptyFilters } from "../js/filter.js";
import { STRINGS } from "../js/i18n.js";

test("parse a full hash", () => {
  const s = parseHash("#q=curl%20halt%C3%A8re&m=biceps_brachii,chest&t=machine&d=beginner&r=primary,secondary&lang=fr&ex=dip");
  assert.equal(s.q, "curl haltère");
  assert.deepEqual(s.filters.muscles, ["biceps_brachii", "chest"]);
  assert.deepEqual(s.filters.equipmentCategories, ["machine"]);
  assert.deepEqual(s.filters.difficulty, ["beginner"]);
  assert.deepEqual(s.filters.roles, ["primary", "secondary"]);
  assert.equal(s.lang, "fr");
  assert.equal(s.open, "dip");
});

test("empty or garbage hash gives defaults without throwing", () => {
  for (const h of ["", "#", "#%E0%A4%A", "#zz=1&r=", "#=&&="]) {
    const s = parseHash(h);
    assert.equal(s.q, "");
    assert.deepEqual(s.filters.roles, ["primary"]);
  }
});

test("round trip, defaults are omitted", () => {
  const state = { q: "squat", lang: "en", open: null,
    filters: { ...emptyFilters(), muscles: ["quadriceps_femoris"], categories: ["powerlifting"], showDeprecated: true } };
  const h = serializeHash(state);
  assert.ok(!h.includes("r="), h);
  assert.deepEqual(parseHash(h), state);
  assert.equal(serializeHash({ q: "", lang: null, open: null, filters: emptyFilters() }), "");
});

test("UI strings exist in both languages", () => {
  assert.deepEqual(Object.keys(STRINGS.fr).sort(), Object.keys(STRINGS.en).sort());
  for (const lang of ["fr", "en"]) for (const [k, v] of Object.entries(STRINGS[lang])) assert.ok(v, `${lang}.${k}`);
});
