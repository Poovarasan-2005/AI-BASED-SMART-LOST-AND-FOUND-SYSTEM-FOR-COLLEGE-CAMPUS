import React, { useState } from "react";
import { ShieldCheck, X } from "lucide-react";
import { api } from "../api";

export default function ClaimModal({ item, matchedItemId = null, onClose, onSubmitted }) {
  const [answer, setAnswer] = useState("");
  const [proofNote, setProofNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const res = await api.createClaim({
        item_id: item.id,
        matched_item_id: matchedItemId,
        verification_answer: answer,
        proof_note: proofNote,
      });
      onSubmitted(res.claim);
    } catch (err) {
      setError(err.message || "Could not submit claim");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()} style={{ maxWidth: 520 }}>
        <div className="panel-header">
          <h2 className="panel-title">
            <ShieldCheck size={18} color="#10b981" />
            Verify Ownership & Claim Item
          </h2>
          <button className="btn btn-sm" onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        <div style={{ background: "var(--surface-2)", padding: 12, borderRadius: 12, marginBottom: 14 }}>
          <div style={{ fontSize: "0.75rem", color: "#94a3b8" }}>Target Item</div>
          <div style={{ fontWeight: 700, marginTop: 2 }}>{item.title}</div>
          <div style={{ fontSize: "0.8rem", color: "#cbd5e1", marginTop: 4 }}>
            Location: {item.zone_name} ({item.location_detail || "Security Desk"})
          </div>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="field">
            <label>
              Verification Prompt:{" "}
              <span style={{ color: "#67e8f9" }}>
                {item.verification_question || "Describe a hidden detail, sticker, serial, or contents inside"}
              </span>
            </label>
            <textarea
              className="textarea"
              rows={3}
              required
              placeholder="Enter specific proof that only the real owner would know..."
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
            />
          </div>

          <div className="field">
            <label>Additional Proof / Student Roll Number Note</label>
            <input
              className="input"
              placeholder="e.g., Roll No. 22CSE104, purchase receipt or serial available"
              value={proofNote}
              onChange={(e) => setProofNote(e.target.value)}
            />
          </div>

          {error && <div style={{ color: "#fda4af", fontSize: "0.84rem" }}>{error}</div>}

          <div style={{ display: "flex", justifyContent: "flex-end", gap: 10, marginTop: 6 }}>
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-found" disabled={submitting}>
              {submitting ? "Submitting..." : "Submit Verification Claim"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
