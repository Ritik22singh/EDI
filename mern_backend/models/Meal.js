const mongoose = require("mongoose");

const MealSchema = new mongoose.Schema({
  food: String,
  calories: Number,
  protein_g: Number,
  carbs_g: Number,
  fat_g: Number,
  confidence: Number,
  time: { type: Date, default: Date.now }
}, { timestamps: true });

module.exports = mongoose.model("Meal", MealSchema);
