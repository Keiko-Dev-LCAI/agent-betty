const FIELD_TYPES = new Set(["text", "number", "money", "date", "yesno", "pick"]);

export function slug(name) {
  const clean = String(name || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return clean || "field";
}

export function blankCustomize() {
  return { id: "customize", template: "basic", categories: [], fields: [] };
}

export function mergeTemplate(current, template) {
  const base = current && typeof current === "object" ? current : blankCustomize();
  const categories = Array.isArray(base.categories) ? base.categories.map((row) => ({ ...row })) : [];
  const fields = Array.isArray(base.fields) ? base.fields.map((row) => ({ ...row })) : [];
  const catNames = new Set(categories.map((row) => String(row.name || "").toLowerCase()));
  for (const row of (template && template.categories) || []) {
    const name = String(row.name || "").trim();
    if (!name || catNames.has(name.toLowerCase())) continue;
    categories.push({ id: slug(name), name, tax: Boolean(row.tax), archived: false });
    catNames.add(name.toLowerCase());
  }
  const fieldNames = new Set(fields.map((row) => `${row.record || "bill"}:${String(row.name || "").toLowerCase()}`));
  for (const row of (template && template.fields) || []) {
    const name = String(row.name || "").trim();
    const record = row.record === "vendor" ? "vendor" : "bill";
    const key = `${record}:${name.toLowerCase()}`;
    if (!name || fieldNames.has(key)) continue;
    if (fields.filter((item) => (item.record || "bill") === record).length >= 15) continue;
    const type = FIELD_TYPES.has(row.type) ? row.type : "text";
    fields.push({
      id: slug(`${record}-${name}`),
      name,
      record,
      type,
      required: Boolean(row.required),
      show: row.show !== false,
      options: String(row.options || ""),
    });
    fieldNames.add(key);
  }
  const types = Array.isArray(base.vendor_types) ? base.vendor_types.map((name) => String(name)) : [];
  const seenTypes = new Set(types.map((name) => name.toLowerCase()));
  for (const name of (template && template.vendor_types) || []) {
    const clean = String(name || "").trim();
    if (!clean || seenTypes.has(clean.toLowerCase())) continue;
    types.push(clean);
    seenTypes.add(clean.toLowerCase());
  }
  return {
    id: "customize",
    template: (template && template.id) || base.template || "basic",
    categories,
    fields,
    vendor_types: types,
    rev: base.rev,
    updated_at: base.updated_at,
  };
}

export function shownFields(customize, record) {
  const rows = (customize && customize.fields) || [];
  return rows.filter((row) => (row.record || "bill") === record && row.show !== false).slice(0, 15);
}

export function activeCategories(customize) {
  return ((customize && customize.categories) || []).filter((row) => !row.archived);
}
