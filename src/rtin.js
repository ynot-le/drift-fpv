// RTIN (Right-Triangulated Irregular Network) nach mapbox/martini, angepasst für DRIFT (Höhen aus einem gemeinsamen Raster,
// Punktsuche für den Aufprall). Gleiches Teilungsmaß wie getMesh: Bild und Aufprall nutzen dieselben Dreiecke.
//
// ISC License
// Copyright (c) 2019, Mapbox
// Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted,
// provided that the above copyright notice and this permission notice appear in all copies.
// THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED
// WARRANTIES OF MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT, INDIRECT, OR
// CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT,
// NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

export class Martini {
  constructor(gridSize = 257) {
    this.gridSize = gridSize;
    const tileSize = gridSize - 1;
    if (tileSize & (tileSize - 1)) throw new Error(`Expected grid size to be 2^n+1, got ${gridSize}.`);
    this.numTriangles = tileSize * tileSize * 2 - 2;
    this.numParentTriangles = this.numTriangles - tileSize * tileSize;
    this.indices = new Uint32Array(gridSize * gridSize);
    // Ecken aller möglichen Dreiecke einer Kachel, Nummer im impliziten Binärbaum
    this.coords = new Uint16Array(this.numTriangles * 4);
    for (let i = 0; i < this.numTriangles; i++) {
      let id = i + 2, ax = 0, ay = 0, bx = 0, by = 0, cx = 0, cy = 0;
      if (id & 1) { bx = by = cx = tileSize; } else { ax = ay = cy = tileSize; }
      while ((id >>= 1) > 1) {
        const mx = (ax + bx) >> 1, my = (ay + by) >> 1;
        if (id & 1) { bx = ax; by = ay; ax = cx; ay = cy; } else { ax = bx; ay = by; bx = cx; by = cy; }
        cx = mx; cy = my;
      }
      const k = i * 4; this.coords[k] = ax; this.coords[k + 1] = ay; this.coords[k + 2] = bx; this.coords[k + 3] = by;
    }
  }
}

// Kachel: Höhen kommen aus dem ganzen Raster (h, Breite b) ab Spalte c0, Zeile r0. errors = größter Fehler je Teilungspunkt.
// rand = Fehler, der jedem Punkt auf der Kachelkante mindestens zugeschrieben wird (Vorgabe unendlich): Jede Stufe mit kleinerem Nennfehler
// nimmt dann alle Kantenpunkte auf. Nachbarkacheln haben so an der gemeinsamen Kante dieselben Ecken und Höhen (dicht, Aufprallhöhe stetig)
export class Kachel {
  constructor(martini, h, b, c0, r0, rand = Infinity) {
    this.m = martini; this.h = h; this.b = b; this.c0 = c0; this.r0 = r0;
    const size = martini.gridSize; this.errors = new Float32Array(size * size);
    const { numTriangles, numParentTriangles, coords } = martini, errors = this.errors, hoehe = (x, y) => h[(r0 + y) * b + c0 + x];
    if (rand > 0) for (let i = 0, m = size - 1; i < size; i++) errors[i] = errors[m * size + i] = errors[i * size] = errors[i * size + m] = rand;
    for (let i = numTriangles - 1; i >= 0; i--) {
      const k = i * 4, ax = coords[k], ay = coords[k + 1], bx = coords[k + 2], by = coords[k + 3], mx = (ax + bx) >> 1, my = (ay + by) >> 1, cx = mx + my - ay, cy = my + ax - mx;
      const middleIndex = my * size + mx, middleError = Math.abs((hoehe(ax, ay) + hoehe(bx, by)) / 2 - hoehe(mx, my));
      errors[middleIndex] = Math.max(errors[middleIndex], middleError);
      if (i < numParentTriangles) {
        const l = ((ay + cy) >> 1) * size + ((ax + cx) >> 1), r = ((by + cy) >> 1) * size + ((bx + cx) >> 1);
        errors[middleIndex] = Math.max(errors[middleIndex], errors[l], errors[r]);
      }
    }
  }
  hoehe(x, y) { return this.h[(this.r0 + y) * this.b + this.c0 + x]; }
  // Netz bei maxError: vertices = Rasterpunkte (x, y) in der Kachel, triangles = Indizes (wie mapbox/martini getMesh)
  netz(maxError = 0) {
    const size = this.m.gridSize, indices = this.m.indices, errors = this.errors, max = size - 1; let numVertices = 0, numTriangles = 0;
    indices.fill(0);
    const countElements = (ax, ay, bx, by, cx, cy) => {
      const mx = (ax + bx) >> 1, my = (ay + by) >> 1;
      if (Math.abs(ax - cx) + Math.abs(ay - cy) > 1 && errors[my * size + mx] > maxError) { countElements(cx, cy, ax, ay, mx, my); countElements(bx, by, cx, cy, mx, my); }
      else { indices[ay * size + ax] = indices[ay * size + ax] || ++numVertices; indices[by * size + bx] = indices[by * size + bx] || ++numVertices; indices[cy * size + cx] = indices[cy * size + cx] || ++numVertices; numTriangles++; }
    };
    countElements(0, 0, max, max, max, 0); countElements(max, max, 0, 0, 0, max);
    const vertices = new Uint16Array(numVertices * 2), triangles = new Uint32Array(numTriangles * 3); let t = 0;
    const processTriangle = (ax, ay, bx, by, cx, cy) => {
      const mx = (ax + bx) >> 1, my = (ay + by) >> 1;
      if (Math.abs(ax - cx) + Math.abs(ay - cy) > 1 && errors[my * size + mx] > maxError) { processTriangle(cx, cy, ax, ay, mx, my); processTriangle(bx, by, cx, cy, mx, my); }
      else {
        const a = indices[ay * size + ax] - 1, b = indices[by * size + bx] - 1, c = indices[cy * size + cx] - 1;
        vertices[2 * a] = ax; vertices[2 * a + 1] = ay; vertices[2 * b] = bx; vertices[2 * b + 1] = by; vertices[2 * c] = cx; vertices[2 * c + 1] = cy;
        triangles[t++] = a; triangles[t++] = b; triangles[t++] = c;
      }
    };
    processTriangle(0, 0, max, max, max, 0); processTriangle(max, max, 0, 0, 0, max);
    return { vertices, triangles };
  }
  // Das Dreieck des Netzes bei maxError, das den Punkt (x, y) in Kachelkoordinaten enthält: [ax, ay, bx, by, cx, cy]
  dreieck(x, y, maxError, aus) {
    const size = this.m.gridSize, max = size - 1, errors = this.errors;
    let ax, ay, bx, by, cx, cy;
    if (x >= y) { ax = 0; ay = 0; bx = max; by = max; cx = max; cy = 0; } else { ax = max; ay = max; bx = 0; by = 0; cx = 0; cy = max; }
    for (;;) {
      const mx = (ax + bx) >> 1, my = (ay + by) >> 1;
      if (!(Math.abs(ax - cx) + Math.abs(ay - cy) > 1 && errors[my * size + mx] > maxError)) break;
      // Teilung entlang c–m: Kind 1 = (c, a, m), Kind 2 = (b, c, m)
      const ux = mx - cx, uy = my - cy, seiteP = ux * (y - cy) - uy * (x - cx), seiteA = ux * (ay - cy) - uy * (ax - cx);
      if (seiteP * seiteA >= 0) { const nx = cx, ny = cy; bx = ax; by = ay; ax = nx; ay = ny; } else { const nx = cx, ny = cy; ax = bx; ay = by; bx = nx; by = ny; }
      cx = mx; cy = my;
    }
    aus[0] = ax; aus[1] = ay; aus[2] = bx; aus[3] = by; aus[4] = cx; aus[5] = cy; return aus;
  }
}
