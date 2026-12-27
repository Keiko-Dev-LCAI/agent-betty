export function featureById(features, id) {
  if (!id) return null;
  const rows = Array.isArray(features) ? features : [];
  return rows.find((row) => row && row.id === id && row.href) || null;
}
