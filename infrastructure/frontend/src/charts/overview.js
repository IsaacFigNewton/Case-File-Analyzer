// The overview row: stat tiles and the column-type breakdown.
//
// Column types are one whole split into four parts, so they are a thin segmented
// bar (HTML, not Plotly) with a legend that names each part and gives its count.

import { formatNumber, formatPercent } from "../lib/format.js";

export const COLUMN_TYPES = [
  { key: "numeric", label: "Numeric", slot: 1 },
  { key: "nested", label: "Nested (lists, objects)", slot: 2 },
  { key: "text", label: "Text", slot: 3 },
  { key: "empty", label: "Empty", slot: 4 },
];

/** [{label, value, detail}] for the four headline numbers. */
export function statTiles(payload) {
  const types = payload.column_types || {};
  const features = payload.n_features || 0;
  const pca = payload.pca || {};
  return [
    { label: "Case files", value: formatNumber(payload.n_casefiles) },
    { label: "Features", value: formatNumber(features) },
    {
      label: "Numeric features",
      value: formatNumber(types.numeric ?? 0),
      detail: features ? `${formatPercent((types.numeric ?? 0) / features)} of all features` : "",
    },
    { label: "Used in the PCA", value: formatNumber(pca.n_features_used ?? 0), detail: "numeric features that vary" },
  ];
}

/** [{key, label, slot, value, share}] for every column type (zero counts included). */
export function columnTypeParts(columnTypes) {
  const total = COLUMN_TYPES.reduce((sum, t) => sum + (Number(columnTypes?.[t.key]) || 0), 0);
  return COLUMN_TYPES
    .map((t) => ({ ...t, value: Number(columnTypes?.[t.key]) || 0 }))
    .map((t) => ({ ...t, share: total ? t.value / total : 0 }));
}

/** "Numeric 746 (97.8%)" style description of one part. */
export function describePart(part) {
  return `${part.label}: ${formatNumber(part.value)} (${formatPercent(part.share, 1)})`;
}
