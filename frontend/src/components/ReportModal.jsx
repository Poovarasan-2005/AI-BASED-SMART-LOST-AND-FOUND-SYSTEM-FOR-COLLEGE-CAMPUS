import React, { useState } from "react";
import { Sparkles, Upload, X } from "lucide-react";
import { api } from "../api";

export default function ReportModal({ initialType = "lost", categories, zones, onClose, onCreated }) {
  const [type, setType] = useState(initialType);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState(categories[0] || "Electronics");
  const [zoneId, setZoneId] = useState(zones[0]?.id || "central-library");
  const [locationDetail, setLocationDetail] = useState("");
  const [color, setColor] = useState("");
  const [brand, setBrand] = useState("");
  const [tags, setTags] = useState("");
  const [verificationQuestion, setVerificationQuestion] = useState("");
  const [imageFile, setImageFile] = useState(null);
  const [previewUrl, setPreviewUrl] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  function handleFileChange(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setImageFile(file);
    setPreviewUrl(URL.createObjectURL(file));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const fd = new FormData();
      fd.append("type", type);
      fd.append("title", title);
      fd.append("description", description);
      fd.append("category", category);
      fd.append("zone_id", zoneId);
      fd.append("location_detail", locationDetail);
      fd.append("color", color);
      fd.append("brand", brand);
      fd.append("tags", tags);
      fd.append("verification_question", verificationQuestion);
      if (imageFile) {
        fd.append("image", imageFile);
      }
      const res = await api.createItem(fd);
      onCreated(res);
    } catch (err) {
      setError(err.message || "Failed to submit item");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="panel-header">
          <h2 className="panel-title">
            <Sparkles size={18} color="#818cf8" />
            Report {type === "lost" ? "Lost" : "Found"} Campus Item
          </h2>
          <button className="btn btn-sm" onClick={onClose}>
            <X size={15} />
          </button>
        </div>

        <div style={{ display: "flex", gap: 8, marginBottom: 14 }}>
          <button
            type="button"
            className={`btn ${type === "lost" ? "btn-lost" : ""}`}
            style={{ flex: 1, justifyContent: "center" }}
            onClick={() => setType("lost")}
          >
            I Lost an Item
          </button>
          <button
            type="button"
            className={`btn ${type === "found" ? "btn-found" : ""}`}
            style={{ flex: 1, justifyContent: "center" }}
            onClick={() => setType("found")}
          >
            I Found an Item
          </button>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="field">
            <label>Item Name *</label>
            <input
              className="input"
              required
              placeholder="e.g., Apple AirPods Pro Case or Navy Water Bottle"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>

          <div className="form-grid">
            <div className="field">
              <label>Category *</label>
              <select className="select" value={category} onChange={(e) => setCategory(e.target.value)}>
                {categories.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
            </div>
            <div className="field">
              <label>Campus Zone *</label>
              <select className="select" value={zoneId} onChange={(e) => setZoneId(e.target.value)}>
                {zones.map((z) => (
                  <option key={z.id} value={z.id}>
                    {z.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="field">
            <label>Detailed Description *</label>
            <textarea
              className="textarea"
              rows={3}
              required
              placeholder="Mention distinguishing marks, stickers, case style, or contents..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>

          <div className="form-grid">
            <div className="field">
              <label>Color (or auto-detected from photo)</label>
              <input
                className="input"
                placeholder="e.g., Black, Navy Blue, Silver"
                value={color}
                onChange={(e) => setColor(e.target.value)}
              />
            </div>
            <div className="field">
              <label>Brand / Model</label>
              <input
                className="input"
                placeholder="e.g., Apple, Casio, Dell, Milton"
                value={brand}
                onChange={(e) => setBrand(e.target.value)}
              />
            </div>
          </div>

          <div className="form-grid">
            <div className="field">
              <label>Exact Spot / Room</label>
              <input
                className="input"
                placeholder="e.g., 2nd Floor Table 14"
                value={locationDetail}
                onChange={(e) => setLocationDetail(e.target.value)}
              />
            </div>
            <div className="field">
              <label>Keywords (comma-separated)</label>
              <input
                className="input"
                placeholder="e.g., earbuds, charger, usb-c"
                value={tags}
                onChange={(e) => setTags(e.target.value)}
              />
            </div>
          </div>

          <div className="field">
            <label>Ownership Verification Question (for safe handover)</label>
            <input
              className="input"
              placeholder="e.g., What wallpaper or sticker is on the item?"
              value={verificationQuestion}
              onChange={(e) => setVerificationQuestion(e.target.value)}
            />
          </div>

          <div className="field">
            <label>Item Photo (AI extracts visual hash & color signature)</label>
            <label
              style={{
                display: "flex",
                alignItems: "center",
                gap: 12,
                padding: 12,
                borderRadius: 12,
                border: "1px dashed rgba(148,163,184,0.35)",
                background: "rgba(24, 34, 66, 0.7)",
                cursor: "pointer",
              }}
            >
              <Upload size={18} color="#818cf8" />
              <span style={{ fontSize: "0.84rem", color: "#cbd5e1" }}>
                {imageFile ? imageFile.name : "Click to upload PNG, JPG, or WEBP image"}
              </span>
              <input type="file" accept="image/*" hidden onChange={handleFileChange} />
            </label>
            {previewUrl && (
              <img
                src={previewUrl}
                alt="Preview"
                style={{ width: 120, height: 90, objectFit: "cover", borderRadius: 10, marginTop: 6 }}
              />
            )}
          </div>

          {error && <div style={{ color: "#fda4af", fontSize: "0.84rem" }}>{error}</div>}

          <div style={{ display: "flex", justifyContent: "flex-end", gap: 10, marginTop: 6 }}>
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? "Running AI Match..." : "Submit & Run AI Match"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
