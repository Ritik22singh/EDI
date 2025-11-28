import React, { useState } from "react";
import { NODE_BACKEND } from "../api";

function computeBMR({ sex = "male", weight_kg = 70, height_cm = 170, age = 25 }) {
  if (sex === "male") {
    return 10 * weight_kg + 6.25 * height_cm - 5 * age + 5;
  }
  return 10 * weight_kg + 6.25 * height_cm - 5 * age - 161;
}

export default function ProfileForm({ profile, setProfile }) {
  const initial = profile || {
    name: "",
    age: 25,
    sex: "male",
    height_cm: 170,
    weight_kg: 70,
    activity: "sedentary",
    diet_pref: "none",
    conditions: [],
  };

  const [form, setForm] = useState(initial);

  const onChange = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const saveProfile = async () => {
    const bmr = computeBMR(form);

    const activityMultiplier = {
      sedentary: 1.2,
      light: 1.375,
      moderate: 1.55,
      active: 1.725,
    }[form.activity] || 1.2;

    const dailyCalories = Math.round(bmr * activityMultiplier);
    const profileToSave = { ...form, dailyCalories };

    setProfile(profileToSave);

    try {
      await fetch(`${NODE_BACKEND}/api/profile`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ profile: profileToSave }),
      });
    } catch (error) {
      console.warn("Backend not reachable:", error.message);
    }

    alert(`Profile saved! Daily calories: ${dailyCalories} kcal`);
  };

  const toggleCondition = (condition) => {
    setForm((prev) => ({
      ...prev,
      conditions: prev.conditions.includes(condition)
        ? prev.conditions.filter((c) => c !== condition)
        : [...prev.conditions, condition],
    }));
  };

  return (
    <div className="section">
      <h3>1) Create Profile</h3>

      <div className="row">
        <div className="col">
          <input placeholder="Name" value={form.name} onChange={(e) => onChange("name", e.target.value)} />
        </div>
        <div style={{ width: 120 }}>
          <input type="number" value={form.age} onChange={(e) => onChange("age", +e.target.value)} />
        </div>
        <div style={{ width: 140 }}>
          <select value={form.sex} onChange={(e) => onChange("sex", e.target.value)}>
            <option value="male">Male</option>
            <option value="female">Female</option>
          </select>
        </div>
      </div>

      <div className="row" style={{ marginTop: 10 }}>
        <div className="col">
          <input
            type="number"
            value={form.height_cm}
            onChange={(e) => onChange("height_cm", +e.target.value)}
            placeholder="Height (cm)"
          />
        </div>
        <div className="col">
          <input
            type="number"
            value={form.weight_kg}
            onChange={(e) => onChange("weight_kg", +e.target.value)}
            placeholder="Weight (kg)"
          />
        </div>
      </div>

      <div className="row" style={{ marginTop: 10 }}>
        <div style={{ flex: 1 }}>
          <label className="small">Activity Level</label>
          <select value={form.activity} onChange={(e) => onChange("activity", e.target.value)}>
            <option value="sedentary">Sedentary</option>
            <option value="light">Light</option>
            <option value="moderate">Moderate</option>
            <option value="active">Very Active</option>
          </select>
        </div>
        <div style={{ flex: 1 }}>
          <label className="small">Diet Preference</label>
          <select value={form.diet_pref} onChange={(e) => onChange("diet_pref", e.target.value)}>
            <option value="none">None</option>
            <option value="vegetarian">Vegetarian</option>
            <option value="vegan">Vegan</option>
            <option value="keto">Keto</option>
            <option value="paleo">Paleo</option>
          </select>
        </div>
      </div>

      <div style={{ marginTop: 10 }}>
        <label className="small">Conditions / Allergies</label><br />
        {["diabetes", "pcos", "gluten", "nuts"].map((c) => (
          <label key={c} style={{ marginRight: 15 }}>
            <input
              type="checkbox"
              checked={form.conditions.includes(c)}
              onChange={() => toggleCondition(c)}
            />{" "}
            {c}
          </label>
        ))}
      </div>

      <div style={{ marginTop: 12 }}>
        <button onClick={saveProfile}>Save Profile</button>
      </div>
    </div>
  );
}