'use strict';

const recipes = [
  {
    name: 'Old Fashioned',
    glass: 'rocks',
    ingredients: [
      { amount: '2 oz', item: 'bourbon or rye whiskey' },
      { amount: '1 tsp', item: 'simple syrup' },
      { amount: '2 dashes', item: 'Angostura bitters' },
      { amount: '1 dash', item: 'orange bitters' },
    ],
    garnish: 'orange peel',
    method: 'stir',
  },
  {
    name: 'Negroni',
    glass: 'rocks',
    ingredients: [
      { amount: '1 oz', item: 'gin' },
      { amount: '1 oz', item: 'sweet vermouth' },
      { amount: '1 oz', item: 'Campari' },
    ],
    garnish: 'orange slice',
    method: 'stir',
  },
  {
    name: 'Daiquiri',
    glass: 'coupe',
    ingredients: [
      { amount: '2 oz', item: 'white rum' },
      { amount: '3/4 oz', item: 'fresh lime juice' },
      { amount: '3/4 oz', item: 'simple syrup' },
    ],
    garnish: 'lime wheel',
    method: 'shake',
  },
  {
    name: 'Margarita',
    glass: 'rocks',
    ingredients: [
      { amount: '2 oz', item: 'tequila blanco' },
      { amount: '1 oz', item: 'fresh lime juice' },
      { amount: '3/4 oz', item: 'triple sec' },
    ],
    garnish: 'salted rim, lime wheel',
    method: 'shake',
  },
  {
    name: 'Whiskey Sour',
    glass: 'rocks',
    ingredients: [
      { amount: '2 oz', item: 'bourbon' },
      { amount: '3/4 oz', item: 'fresh lemon juice' },
      { amount: '3/4 oz', item: 'simple syrup' },
      { amount: '1', item: 'egg white (optional)' },
    ],
    garnish: 'lemon wheel, cherry',
    method: 'dry-shake then shake with ice',
  },
];

module.exports = { recipes };
