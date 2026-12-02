/* Locally hosted image-space tile pyramids for Leaflet. No remote map service. */
(function (L) {
  'use strict';
  const R = 6378137;
  const mercatorY = lat => R * Math.log(Math.tan(Math.PI / 4 + lat * Math.PI / 360));
  const latitude = y => (2 * Math.atan(Math.exp(y / R)) - Math.PI / 2) * 180 / Math.PI;
  L.HistoricPyramidLayer = L.Layer.extend({
    initialize(pyramid, options) {
      this.pyramid = pyramid;
      L.setOptions(this, { opacity: 1, pane: 'overlayPane', ...options });
      this._tiles = new Map();
    },
    onAdd(map) {
      this._map = map;
      this._group = L.layerGroup().addTo(map);
      map.on('moveend zoomend resize', this._update, this);
      this._update();
    },
    onRemove(map) {
      map.off('moveend zoomend resize', this._update, this);
      map.removeLayer(this._group);
      this._tiles.clear();
      this._map = null;
    },
    setOpacity(opacity) {
      this.options.opacity = opacity;
      for (const tile of this._tiles.values()) tile.setOpacity(opacity);
      return this;
    },
    getBounds() { return L.latLngBounds(this.pyramid.bounds); },
    _update() {
      if (!this._map) return;
      const p = this.pyramid, map = this._map, size = p.tileSize || 512;
      const west = p.bounds[0][1] * Math.PI / 180 * R;
      const east = p.bounds[1][1] * Math.PI / 180 * R;
      const south = mercatorY(p.bounds[0][0]), north = mercatorY(p.bounds[1][0]);
      const worldWidth = east - west, worldHeight = north - south;
      const pixelRatio = Math.min(2, window.devicePixelRatio || 1);
      const mapResolution = 2 * Math.PI * R / (256 * 2 ** map.getZoom() * pixelRatio);
      const sourceResolution = Math.max(worldWidth / p.width, worldHeight / p.height);
      const level = Math.min(p.maxLevel, Math.max(0, p.maxLevel + Math.ceil(Math.log2(sourceResolution / mapResolution))));
      const divisor = 2 ** (p.maxLevel - level);
      const width = Math.ceil(p.width / divisor), height = Math.ceil(p.height / divisor);
      const view = map.getBounds().pad(.1);
      const x0 = Math.max(0, Math.floor((view.getWest() * Math.PI / 180 * R - west) / worldWidth * width / size));
      const x1 = Math.min(Math.ceil(width / size) - 1, Math.floor((view.getEast() * Math.PI / 180 * R - west) / worldWidth * width / size));
      const y0 = Math.max(0, Math.floor((north - mercatorY(view.getNorth())) / worldHeight * height / size));
      const y1 = Math.min(Math.ceil(height / size) - 1, Math.floor((north - mercatorY(view.getSouth())) / worldHeight * height / size));
      const needed = new Set();
      for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
        const key = `${level}/${x}/${y}`;
        needed.add(key);
        if (this._tiles.has(key)) continue;
        const left = x * size / width, right = Math.min((x + 1) * size, width) / width;
        const top = y * size / height, bottom = Math.min((y + 1) * size, height) / height;
        const bounds = [[latitude(north - worldHeight * bottom), (west + worldWidth * left) / R * 180 / Math.PI], [latitude(north - worldHeight * top), (west + worldWidth * right) / R * 180 / Math.PI]];
        const url = p.url.replace('{level}', level).replace('{x}', x).replace('{y}', y);
        const tile = L.imageOverlay(url, bounds, {opacity: this.options.opacity, pane: this.options.pane, interactive: false, className: 'historic-map-tile', alt: ''});
        tile.on('error', () => this.fire('error', {url}));
        tile.addTo(this._group);
        this._tiles.set(key, tile);
      }
      for (const [key, tile] of this._tiles) if (!needed.has(key)) { this._group.removeLayer(tile); this._tiles.delete(key); }
    }
  });
  L.historicPyramidLayer = (pyramid, options) => new L.HistoricPyramidLayer(pyramid, options);
})(window.L);
