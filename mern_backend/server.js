const express = require("express");
const cors = require("cors");
const bodyParser = require("body-parser");
const mongoose = require("mongoose");

const app = express();
app.use(cors());
app.use(bodyParser.json());

const MONGO_URI = process.env.MONGO_URI || 
"mongodb+srv://ritiksingh24_db_user:TFeuVsXPOFyi25iL@cluster0.ui8fqe0.mongodb.net/nutriai?retryWrites=true&w=majority";

mongoose.connect(MONGO_URI)
  .then(() => console.log("Mongo connected"))
  .catch(err => console.warn("Mongo connect error:", err.message));

const ProfileSchema = new mongoose.Schema({ profile: Object }, { timestamps: true });
const Profile = mongoose.model("Profile", ProfileSchema);

app.post("/api/profile", async (req, res) => {
  try {
    await Profile.deleteMany({});
    await Profile.create({ profile: req.body.profile });
    res.json({ ok: true });
  } catch (e) { res.status(500).json({ ok:false, error:e.message }); }
});

app.get("/api/profile", async (req, res) => {
  const p = await Profile.findOne().sort({createdAt:-1});
  res.json({ profile: p ? p.profile : null });
});

const Meal = require("./models/Meal");

// Save a meal entry
app.post("/api/meals", async (req, res) => {
  try {
    const meal = await Meal.create(req.body);
    res.json({ ok: true, meal });
  } catch (e) {
    res.status(500).json({ ok: false, error: e.message });
  }
});

// Get all meals (for dashboard later)
app.get("/api/meals", async (req, res) => {
  const meals = await Meal.find().sort({ createdAt: -1 });
  res.json({ meals });
});


app.listen(5001, () => console.log("Node backend listening on 5001"));
