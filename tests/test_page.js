// index.html の換算の試験。実行: node tests/test_page.js
const fs = require('fs'), path = require('path'), assert = require('assert');
const html = fs.readFileSync(path.join(__dirname, '..', 'firmware', 'index.html'), 'utf8');
const api = new Function(html.match(/<script>([\s\S]*)<\/script>/)[1] + ';return {conv,sText,fText,BARS};')();
const near = (a, b) => assert(Math.abs(a - b) < 0.01, a + ' != ' + b);
[['po', 143, 50], ['po', 213, 100], ['po', 255, 100], ['swr', 0, 1], ['swr', 48, 1.5], ['swr', 80, 2], ['swr', 120, 3], ['alc', 60, 50],
 ['comp', 130, 15], ['comp', 241, 30], ['vd', 13, 10], ['vd', 241, 16], ['id', 97, 10], ['id', 146, 15], ['id', 241, 25]]
  .forEach(([k, r, v]) => near(api.conv(k, r), v));
assert.deepStrictEqual([0, 120, 241].map(api.sText), ['S0', 'S9', 'S9+60dB']);
assert.deepStrictEqual([7074000, 50313000, 136000].map(api.fText), ['7.074.000', '50.313.000', '0.136.000']);
assert.strictEqual(api.BARS[2].t(121), '3.0以上');
console.log('page checks passed');
