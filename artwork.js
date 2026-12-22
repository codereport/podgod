/* Public personality artwork URL contract; see README.md. */
(function (root) {
  'use strict';

  function artworkUrl(source, size) {
    if (!source || ![256, 512, 1024].includes(size)) return source;
    try {
      var url = new URL(source, 'https://podgod.ca');
      if (url.origin !== 'https://podgod.ca') return source;
      var master = url.pathname.match(/^\/data\/v1\/personalities\/art\/([a-z0-9-]+)\.png$/);
      var copy = url.pathname.match(/^\/data\/v1\/personalities\/art\/webp-v1\/([a-z0-9-]+)-([a-f0-9]{8})-(256|512|1024)\.webp$/);
      var revision = master ? url.searchParams.get('v') : copy && copy[2];
      if ((!master && !copy) || !/^[a-f0-9]{8}$/.test(revision || '')) return source;
      return 'https://podgod.ca/data/v1/personalities/art/webp-v1/' +
        (master ? master[1] : copy[1]) + '-' + revision + '-' + size + '.webp';
    } catch (_) {
      return source;
    }
  }

  function artworkSrcSet(source) {
    if (artworkUrl(source, 256) === source && artworkUrl(source, 1024) === source) return '';
    return [256, 512, 1024].map(function (size) {
      return artworkUrl(source, size) + ' ' + size + 'w';
    }).join(', ');
  }

  var api = { artworkUrl: artworkUrl, artworkSrcSet: artworkSrcSet };
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.PodGodArtwork = api;
})(typeof globalThis === 'object' ? globalThis : this);
