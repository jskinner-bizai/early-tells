// Draws the map like a coach's whiteboard. The floor comes from where players have stood.
export const INK = {A: "#c0341d", B: "#1c5bb0", C: "#1b7442"};

export class Board {
  constructor(canvas, data) {
    this.canvas = canvas;
    this.data = data;
    this.turn = this.bestTurn();
    const spots = data.floor.map(([x, y]) => this.flat(x * data.cell, y * data.cell));
    data.callouts.concat(data.sites).forEach(([, x, y]) => spots.push(this.flat(x, y)));
    const xs = spots.map(p => p[0]), ys = spots.map(p => p[1]);
    const low = xs.reduce((a, b) => Math.min(a, b)), high = xs.reduce((a, b) => Math.max(a, b));
    const top = ys.reduce((a, b) => Math.min(a, b)), end = ys.reduce((a, b) => Math.max(a, b));
    this.box = {x: low - 700, y: top - 700, w: high - low + 1400, h: end - top + 1400};
    this.fit();
    new ResizeObserver(() => { this.fit(); this.again?.(); }).observe(canvas);
  }

  // Turn the map in quarter steps until the attackers start at the bottom.
  bestTurn() {
    const [ax, ay] = this.data.attack, [dx, dy] = this.data.defend;
    let best = 0, up = Infinity;
    for (let turn = 0; turn < 4; turn++) {
      const rise = rotate(dy - ay, -(dx - ax), turn)[1];
      if (rise < up) { up = rise; best = turn; }
    }
    return best;
  }

  flat(x, y) { return rotate(y, -x, this.turn); }

  at(x, y) {
    const [fx, fy] = this.flat(x, y);
    return [(fx - this.box.x) * this.scale, (fy - this.box.y) * this.scale];
  }

  fit() {
    const width = this.canvas.clientWidth || 700, dpr = window.devicePixelRatio || 1;
    this.scale = Math.min(width / this.box.w, Math.max(380, Math.min(760, innerHeight - 380)) / this.box.h);
    const height = Math.round(this.box.h * this.scale);
    this.canvas.style.height = height + "px";
    this.canvas.width = Math.round(width * dpr);
    this.canvas.height = Math.round(height * dpr);
    this.shift = (width - this.box.w * this.scale) / 2;
    this.pen = this.canvas.getContext("2d");
    this.pen.setTransform(dpr, 0, 0, dpr, this.shift * dpr, 0);
    this.size = [width, height];
  }

  // Keep the last picture so a resize can draw it again.
  show(draw) { this.again = () => { this.floor(); draw(this); }; this.again(); }

  floor() {
    const {pen, data} = this;
    pen.clearRect(-this.shift, 0, ...this.size);
    pen.fillStyle = "#dde2da";
    const r = data.cell * this.scale * 0.95;
    pen.beginPath();
    for (const [x, y] of data.floor) {
      const [px, py] = this.at(x * data.cell, y * data.cell);
      pen.moveTo(px + r, py);
      pen.arc(px, py, r, 0, 7);
    }
    pen.fill();
    for (const [name, x, y] of data.sites) {
      const [px, py] = this.at(x, y);
      pen.strokeStyle = INK[name]; pen.lineWidth = 3;
      pen.beginPath(); pen.arc(px, py, 1050 * this.scale, 0, 7); pen.stroke();
      this.text(name, px, py, "600 30px 'Barlow Condensed'", INK[name]);
    }
    if (this.size[0] > 480) for (const [name, x, y] of data.callouts) this.text(name, ...this.at(x, y), "400 12px Barlow", "#4d5751");
    this.text("Attackers start here", ...this.at(...data.attack), "600 13px Barlow", "#1a211e");
  }

  text(words, x, y, font, color) {
    const {pen} = this;
    pen.font = font; pen.textAlign = "center"; pen.textBaseline = "middle";
    pen.lineWidth = 3; pen.lineJoin = "round"; pen.strokeStyle = "rgba(255,255,255,.75)";
    pen.strokeText(words, x, y);
    pen.fillStyle = color; pen.fillText(words, x, y);
  }

  magnet(cast, color, fresh) {
    const {pen} = this, [x, y] = this.at(cast.x, cast.y), r = 13;
    if (fresh) { pen.strokeStyle = "#e2a400"; pen.lineWidth = 4; pen.beginPath(); pen.arc(x, y, r + 5, 0, 7); pen.stroke(); }
    pen.fillStyle = color; pen.strokeStyle = "#fff"; pen.lineWidth = 2;
    pen.beginPath(); pen.arc(x, y, r, 0, 7); pen.fill(); pen.stroke();
    pen.fillStyle = "#fff"; pen.font = "600 12px Barlow"; pen.textAlign = "center"; pen.textBaseline = "middle";
    pen.fillText(cast.agent.slice(0, 2), x, y + 0.5);
  }

  arrow(from, to, color, width, dash = []) {
    const {pen} = this, [x1, y1] = this.at(...from), [x2, y2] = this.at(...to);
    const bend = Math.atan2(y2 - y1, x2 - x1), stop = 1050 * this.scale;
    const ex = x2 - Math.cos(bend) * stop, ey = y2 - Math.sin(bend) * stop;
    if (Math.hypot(x2 - x1, y2 - y1) <= stop + 12) return;
    pen.strokeStyle = pen.fillStyle = color; pen.lineWidth = width; pen.setLineDash(dash);
    pen.beginPath(); pen.moveTo(x1, y1); pen.lineTo(ex, ey); pen.stroke(); pen.setLineDash([]);
    const head = 8 + width;
    pen.beginPath(); pen.moveTo(ex, ey);
    for (const side of [2.6, -2.6]) pen.lineTo(ex + Math.cos(bend + side) * head, ey + Math.sin(bend + side) * head);
    pen.fill();
  }

  bomb([x, y], color) {
    const {pen} = this, [px, py] = this.at(x, y);
    pen.save(); pen.translate(px, py); pen.rotate(Math.PI / 4);
    pen.fillStyle = color; pen.strokeStyle = "#fff"; pen.lineWidth = 3;
    pen.fillRect(-10, -10, 20, 20); pen.strokeRect(-10, -10, 20, 20); pen.restore();
  }
}

function rotate(x, y, turns) {
  for (let i = 0; i < turns; i++) [x, y] = [-y, x];
  return [x, y];
}
