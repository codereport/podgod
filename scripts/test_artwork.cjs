const assert = require('node:assert/strict');
const { readFileSync, existsSync } = require('node:fs');
const { test } = require('node:test');
const { artworkUrl, artworkSrcSet } = require('../artwork.js');

const master = 'https://podgod.ca/data/v1/personalities/art/example-person.png?v=1234abcd';
const copy = size => `https://podgod.ca/data/v1/personalities/art/webp-v1/example-person-1234abcd-${size}.webp`;

test('selects versioned artwork sizes and retains the revision when changing sizes', () => {
  for (const size of [256, 512, 1024]) {
    assert.equal(artworkUrl(master, size), copy(size));
    assert.equal(artworkUrl(copy(512), size), copy(size));
  }
  assert.equal(artworkUrl(master.replace('1234abcd', '8765dcba'), 256), copy(256).replace('1234abcd', '8765dcba'));
  assert.equal(artworkSrcSet(master), [256, 512, 1024].map(size => `${copy(size)} ${size}w`).join(', '));
  assert.equal(artworkSrcSet(copy(512)), artworkSrcSet(master));
});

test('leaves third-party images, unsupported sizes and unversioned masters alone', () => {
  for (const source of [null, '', 'invalid URL', master.replace('?v=1234abcd', ''),
    master.replace('podgod.ca', 'other.test'), master.replace('1234abcd', 'unrecognized'),
    master.replace('podgod.ca/', 'podgod.ca.evil.test/'), '/player-icon.png']) {
    assert.equal(artworkUrl(source, 256), source);
    assert.equal(artworkSrcSet(source), '');
  }
  assert.equal(artworkUrl(master, 800), master);
});

test('every current catalog cover has all three local copies before publication', () => {
  const index = JSON.parse(readFileSync(new URL('../data/v1/personalities.json', `file://${__filename}`), 'utf8'));
  for (const person of index.personalities) {
    for (const size of [256, 512, 1024]) {
      const url = new URL(artworkUrl(person.artwork_url, size));
      assert.match(url.pathname, /webp-v1\/.*\.webp$/);
      assert.ok(existsSync(new URL(`..${url.pathname}`, `file://${__filename}`)), `${person.id}: ${size}px copy missing`);
    }
  }
});
