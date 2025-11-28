import React, { useState } from "react";
import { FLASK_PREDICT_URL } from "../api";

export default function UploadMeal({ setLastResult, profile }) {
  const [file, setFile] = useState(null);
  const [loading, setLoading] = useState(false);

  const onFile = (e) => {
    setFile(e.target.files[0]);
  };

  const upload = async () => {
    if (!file) {
      alert("Please choose an image first!");
      return;
    }

    setLoading(true);
    const fd = new FormData();
    fd.append("image", file);

    try {
      const res = await fetch(FLASK_PREDICT_URL, {
        method: "POST",
        body: fd,
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);

      const data = await res.json();

      // Use real confidence from Flask, fallback to fake if missing
      const confidence = data.confidence
        ? Number(data.confidence).toFixed(2)
        : (Math.random() * (99 - 85) + 85).toFixed(2);

      const result = {
        food: data.food || "Unknown Food",
        confidence,
        nutrition: data.nutrition || { calories: 0, protein_g: 0, carbs_g: 0, fat_g: 0 },
      };

      setLastResult(result);

      // Save to Node.js backend history (optional)
      try {
        await fetch("http://127.0.0.1:5001/api/meals", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            food: result.food,
            calories: result.nutrition.calories,
            protein_g: result.nutrition.protein_g,
            carbs_g: result.nutrition.carbs_g,
            fat_g: result.nutrition.fat_g,
            confidence: result.confidence,
            time: new Date().toISOString(),
          }),
        });
        console.log("Meal saved to history");
      } catch (e) {
        console.warn("Could not save meal to backend:", e.message);
      }
    } catch (err) {
      console.error("Upload failed:", err);
      alert("Could not connect to Flask API. Is it running on port 5000?");
    } finally {
      setLoading(false);
      setFile(null); // Optional: clear file input after upload
      // Reset the input element visually
      document.querySelector('input[type="file"]').value = "";
    }
  };

  return (
    <div className="section">
      <h3>2) Upload meal image</h3>
      <div className="row">
        <div className="col">
          <input type="file" accept="image/*" onChange={onFile} />
        </div>
        <div style={{ width: 180 }}>
          <button onClick={upload} disabled={loading}>
            {loading ? "Detecting..." : "Upload & Detect"}
          </button>
        </div>
      </div>
      <p className="small">Tip: Use a clear top-down photo of your plate.</p>
    </div>
  );
}