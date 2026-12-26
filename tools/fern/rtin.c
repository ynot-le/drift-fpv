// RTIN-Netz (rechtwinklige Dreiecke) aus einem Höhenraster, Verfahren nach mapbox/martini
// (https://github.com/mapbox/martini, ISC-Lizenz, Copyright (c) 2019, Mapbox), hier in C nachgebaut und um eine
// ortsabhängige Fehlergrenze erweitert: Der Fehler an jedem Punkt wird durch die dort erlaubte Abweichung geteilt
// und dann wie bei martini an die größeren Dreiecke weitergereicht. Ausgegeben wird mit der Grenze 1. Weil die
// Entscheidung je Kantenmitte fällt, die beide anliegenden Dreiecke teilen, bleibt das Netz rissfrei.
//
// Aufruf: rtin <n> <hoehen.f32> <grenze.f32> <aus.u32>
//   n = 2^k + 1 (Gitterpunkte je Seite), hoehen und grenze je n*n Float32, Zeile 0 zuerst.
//   grenze <= 0 erzwingt den Punkt im Netz.  Ausgabe: je Dreieck drei Gitterindizes (UInt32, y*n+x).
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include <stdint.h>

static int n; static float *H, *E; static uint32_t *aus; static size_t anzahl = 0, platz = 0;

static void dreieck(int ax, int ay, int bx, int by, int cx, int cy) {
  int mx = (ax + bx) >> 1, my = (ay + by) >> 1;
  if (abs(ax - cx) + abs(ay - cy) > 1 && E[my * n + mx] > 1.0f) {
    dreieck(cx, cy, ax, ay, mx, my);
    dreieck(bx, by, cx, cy, mx, my);
  } else {
    if (anzahl + 3 > platz) { platz = platz ? platz * 2 : 1 << 20; aus = realloc(aus, platz * 4); }
    aus[anzahl++] = ay * n + ax; aus[anzahl++] = by * n + bx; aus[anzahl++] = cy * n + cx;
  }
}

int main(int argc, char **argv) {
  if (argc < 5) { fprintf(stderr, "rtin <n> <hoehen.f32> <grenze.f32> <aus.u32>\n"); return 1; }
  n = atoi(argv[1]); int t = n - 1; size_t nn = (size_t)n * n;
  if (t & (t - 1)) { fprintf(stderr, "n-1 muss Zweierpotenz sein\n"); return 1; }
  H = malloc(nn * 4); E = calloc(nn, 4); float *G = malloc(nn * 4);
  FILE *f = fopen(argv[2], "rb"); if (!f || fread(H, 4, nn, f) != nn) { fprintf(stderr, "hoehen?\n"); return 1; } fclose(f);
  f = fopen(argv[3], "rb"); if (!f || fread(G, 4, nn, f) != nn) { fprintf(stderr, "grenze?\n"); return 1; } fclose(f);
  long long dreiecke = (long long)t * t * 2 - 2, eltern = dreiecke - (long long)t * t;
  for (long long i = dreiecke - 1; i >= 0; i--) {
    long long id = i + 2; int ax = 0, ay = 0, bx = 0, by = 0, cx = 0, cy = 0;
    if (id & 1) { bx = by = cx = t; } else { ax = ay = cy = t; }
    while ((id >>= 1) > 1) {
      int mx = (ax + bx) >> 1, my = (ay + by) >> 1;
      if (id & 1) { bx = ax; by = ay; ax = cx; ay = cy; } else { ax = bx; ay = by; bx = cx; by = cy; }
      cx = mx; cy = my;
    }
    int mx = (ax + bx) >> 1, my = (ay + by) >> 1, kx = mx + my - ay, ky = my + ax - mx;
    size_t m = (size_t)my * n + mx; float g = G[m];
    float fehler = g <= 0 ? 1e30f : fabsf((H[ay * n + ax] + H[by * n + bx]) * .5f - H[m]) / g;
    if (fehler > E[m]) E[m] = fehler;
    if (i < eltern) {
      size_t l = (size_t)((ay + ky) >> 1) * n + ((ax + kx) >> 1), r = (size_t)((by + ky) >> 1) * n + ((bx + kx) >> 1);
      if (E[l] > E[m]) E[m] = E[l];
      if (E[r] > E[m]) E[m] = E[r];
    }
  }
  dreieck(0, 0, t, t, t, 0);
  dreieck(t, t, 0, 0, 0, t);
  f = fopen(argv[4], "wb"); fwrite(aus, 4, anzahl, f); fclose(f);
  printf("%zu Dreiecke\n", anzahl / 3);
  return 0;
}
