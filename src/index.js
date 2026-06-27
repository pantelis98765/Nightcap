'use strict';

const express = require('express');
const { recipes } = require('./recipes');

const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.json());

app.get('/healthz', (_req, res) => {
  res.json({ status: 'ok', timestamp: new Date().toISOString() });
});

app.get('/recipes', (_req, res) => {
  res.json(recipes);
});

app.get('/recipes/:name', (req, res) => {
  const recipe = recipes.find(
    (r) => r.name.toLowerCase() === req.params.name.toLowerCase()
  );
  if (!recipe) {
    return res.status(404).json({ error: 'Recipe not found' });
  }
  res.json(recipe);
});

app.listen(PORT, () => {
  console.log(`Nightcap running on port ${PORT}`);
});

module.exports = app;
