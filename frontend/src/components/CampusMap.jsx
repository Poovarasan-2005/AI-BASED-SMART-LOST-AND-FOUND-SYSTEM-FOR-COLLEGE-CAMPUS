import React from "react";

export default function CampusMap({ zones = [], selectedZone, onSelectZone }) {
  const byId = Object.fromEntries(zones.map((z) => [z.zone_id, z]));

  // Deduplicate walkway edges
  const edges = [];
  const seen = new Set();
  for (const z of zones) {
    for (const n of z.neighbors || []) {
      const key = [z.zone_id, n].sort().join("--");
      if (!seen.has(key) && byId[n]) {
        seen.add(key);
        edges.push([z, byId[n]]);
      }
    }
  }

  return (
    <div style={{ width: "100%" }}>
      <svg
        viewBox="0 0 860 520"
        style={{
          width: "100%",
          height: "auto",
          borderRadius: "14px",
          background: "linear-gradient(160deg, #0d152b 0%, #131f3d 100%)",
          border: "1px solid rgba(148,163,184,0.16)",
        }}
      >
        <defs>
          <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
            <path d="M 40 0 L 0 0 0 40" fill="none" stroke="rgba(148,163,184,0.06)" strokeWidth="1" />
          </pattern>
        </defs>
        <rect width="860" height="520" fill="url(#grid)" />

        {/* Campus pathways */}
        {edges.map(([a, b]) => (
          <line
            key={`${a.zone_id}-${b.zone_id}`}
            x1={a.x}
            y1={a.y}
            x2={b.x}
            y2={b.y}
            stroke="rgba(99, 102, 241, 0.28)"
            strokeWidth="2.5"
            strokeDasharray="6 4"
          />
        ))}

        {/* Zone Nodes */}
        {zones.map((z) => {
          const isSelected = selectedZone === z.zone_id;
          const hasLost = z.lost > 0;
          const hasFound = z.found > 0;
          const radius = 20 + Math.min(10, z.total * 2);
          const ringColor = isSelected
            ? "#818cf8"
            : hasLost && hasFound
            ? "#06b6d4"
            : hasLost
            ? "#f43f5e"
            : hasFound
            ? "#10b981"
            : "#475569";

          return (
            <g
              key={z.zone_id}
              onClick={() => onSelectZone(isSelected ? "all" : z.zone_id)}
              style={{ cursor: "pointer" }}
            >
              {z.total > 0 && (
                <circle
                  cx={z.x}
                  cy={z.y}
                  r={radius + 8}
                  fill={ringColor}
                  opacity={isSelected ? 0.28 : 0.14}
                />
              )}
              <circle
                cx={z.x}
                cy={z.y}
                r={radius}
                fill={isSelected ? "#312e81" : "#182242"}
                stroke={ringColor}
                strokeWidth={isSelected ? 3.5 : 2.2}
              />
              <text
                x={z.x}
                y={z.y + 4}
                textAnchor="middle"
                fill="#f8fafc"
                fontSize="12"
                fontWeight="700"
              >
                {z.total}
              </text>
              <rect
                x={z.x - 54}
                y={z.y + radius + 7}
                width="108"
                height="20"
                rx="6"
                fill="rgba(11, 16, 32, 0.85)"
                stroke="rgba(148,163,184,0.2)"
              />
              <text
                x={z.x}
                y={z.y + radius + 21}
                textAnchor="middle"
                fill="#e2e8f0"
                fontSize="11"
                fontWeight="600"
              >
                {z.short}
              </text>
            </g>
          );
        })}
      </svg>

      <div style={{ display: "flex", flexWrap: "wrap", gap: 14, marginTop: 10, fontSize: "0.76rem", color: "#94a3b8" }}>
        <span>● <strong style={{ color: "#fda4af" }}>Red</strong>: Active Lost</span>
        <span>● <strong style={{ color: "#6ee7b7" }}>Green</strong>: Found Items</span>
        <span>● <strong style={{ color: "#67e8f9" }}>Cyan</strong>: Both Lost & Found (High Match Zone)</span>
        <span style={{ marginLeft: "auto" }}>Click any building to filter items</span>
      </div>
    </div>
  );
}
