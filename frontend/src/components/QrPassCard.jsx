import React from "react";
import { QrCode } from "lucide-react";

/** Deterministic visual verification matrix for a CF-XXXX handover pass code. */
export default function QrPassCard({ code, itemTitle, zoneName }) {
  const size = 9;
  const cells = [];
  let seed = 0;
  for (let i = 0; i < code.length; i++) {
    seed = (seed * 31 + code.charCodeAt(i)) >>> 0;
  }
  for (let r = 0; r < size; r++) {
    for (let c = 0; c < size; c++) {
      const isCorner =
        (r < 3 && c < 3) || (r < 3 && c >= size - 3) || (r >= size - 3 && c < 3);
      const val = isCorner ? (r === 1 && c === 1 ? true : (r + c) % 2 === 0 || true) : ((seed >> ((r * size + c) % 24)) & 1) === 1;
      if (isCorner || val) {
        cells.push({ r, c });
      }
    }
  }

  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 14,
        background: "rgba(16, 185, 129, 0.1)",
        border: "1px solid rgba(16, 185, 129, 0.35)",
        borderRadius: 12,
        padding: "10px 14px",
        marginTop: 10,
      }}
    >
      <svg
        width="62"
        height="62"
        viewBox={`0 0 ${size} ${size}`}
        style={{ background: "white", padding: 4, borderRadius: 8, flexShrink: 0 }}
      >
        {cells.map(({ r, c }) => (
          <rect key={`${r}-${c}`} x={c} y={r} width="0.92" height="0.92" fill="#0f172a" />
        ))}
      </svg>
      <div>
        <div style={{ display: "flex", alignItems: "center", gap: 6, color: "#6ee7b7", fontSize: "0.78rem", fontWeight: 700 }}>
          <QrCode size={14} /> DIGITAL PICKUP PASS
        </div>
        <div style={{ fontSize: "1.05rem", fontWeight: 800, letterSpacing: "0.06em", marginTop: 2 }}>
          {code}
        </div>
        <div style={{ fontSize: "0.75rem", color: "#cbd5e1", marginTop: 2 }}>
          Show pass & student ID at {zoneName || "Security Desk"} to collect "{itemTitle}"
        </div>
      </div>
    </div>
  );
}
