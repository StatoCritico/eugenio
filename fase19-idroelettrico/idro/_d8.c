/* Cicli caldi della rete di drenaggio (fase 19, agente B, 18/12/2026).
 *
 * Si compila da solo al primo uso (idro/d8.py, gcc -O2 -shared -fPIC) e si chiama con ctypes.
 * Griglia in ordine di riga (r * nc + c). Codici delle direzioni D8:
 *   -1 senza dato, 0 uscita (bordo o vicino a celle senza dato), 1 E, 2 SE, 3 S, 4 SO, 5 O, 6 NO, 7 N, 8 NE.
 *
 * riempi_direzioni: "priority-flood" (Barnes et al. 2014) dai bordi e dalle celle vicine al vuoto (mare, fuori Italia).
 *   - riempito = quota con le depressioni riempite (senza pendenza artificiale);
 *   - direzione = discesa più ripida sulla quota riempita; nelle zone piatte (anche le depressioni riempite) verso la cella
 *     da cui è arrivata l'inondazione, che è stata trattata prima: nessun ciclo, ogni cella arriva a un'uscita;
 *   - a parità di quota riempita si tratta prima la cella più bassa nel DTM originale: nei laghi riempiti dietro a un
 *     rilevato le direzioni seguono il fondovalle.
 * accumula: somma dei pesi a monte (area in km² di ogni cella, più gli apporti dei bacini a monte) in ordine topologico.
 */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

static const int DR[9] = {0, 0, 1, 1, 1, 0, -1, -1, -1};
static const int DC[9] = {0, 1, 1, 0, -1, -1, -1, 0, 1};

typedef struct { float v; float zo; uint64_t seq; int64_t i; } voce;
typedef struct { voce *a; int64_t n, cap; } mucchio;

/* ordine: quota riempita, poi quota originale (nei laghi riempiti l'inondazione risale il fondovalle vero, così le
 * direzioni seguono il talweg e non tagliano per i versanti), poi ordine d'arrivo (zone davvero piatte: in larghezza) */
static int prima(const voce *x, const voce *y) {
    if (x->v != y->v) return x->v < y->v;
    if (x->zo != y->zo) return x->zo < y->zo;
    return x->seq < y->seq;
}

static int metti(mucchio *h, voce e) {
    if (h->n == h->cap) {
        int64_t nc = h->cap ? h->cap * 2 : 1 << 16;
        voce *na = (voce *)realloc(h->a, (size_t)nc * sizeof(voce));
        if (!na) return -1;
        h->a = na; h->cap = nc;
    }
    int64_t k = h->n++;
    h->a[k] = e;
    while (k > 0) {
        int64_t p = (k - 1) / 2;
        if (!prima(&h->a[k], &h->a[p])) break;
        voce t = h->a[k]; h->a[k] = h->a[p]; h->a[p] = t; k = p;
    }
    return 0;
}

static voce togli(mucchio *h) {
    voce top = h->a[0];
    h->a[0] = h->a[--h->n];
    int64_t k = 0;
    for (;;) {
        int64_t l = 2 * k + 1, r = l + 1, m = k;
        if (l < h->n && prima(&h->a[l], &h->a[m])) m = l;
        if (r < h->n && prima(&h->a[r], &h->a[m])) m = r;
        if (m == k) break;
        voce t = h->a[k]; h->a[k] = h->a[m]; h->a[m] = t; k = m;
    }
    return top;
}

int riempi_direzioni(int nr, int nc, const float *z, float *riempito, int8_t *dir) {
    int64_t n = (int64_t)nr * nc;
    uint8_t *visto = (uint8_t *)calloc((size_t)n, 1);
    int8_t *padre = (int8_t *)calloc((size_t)n, 1);   /* direzione verso la cella da cui è arrivata l'inondazione */
    if (!visto || !padre) { free(visto); free(padre); return -1; }
    mucchio h = {0, 0, 0};
    uint64_t seq = 0;
    for (int64_t i = 0; i < n; i++) {
        riempito[i] = z[i];
        dir[i] = isnan(z[i]) ? -1 : 0;
    }
    /* semi: celle con dato sul bordo o vicine a una cella senza dato */
    for (int r = 0; r < nr; r++) {
        for (int c = 0; c < nc; c++) {
            int64_t i = (int64_t)r * nc + c;
            if (isnan(z[i])) continue;
            int seme = (r == 0 || c == 0 || r == nr - 1 || c == nc - 1);
            for (int k = 1; k <= 8 && !seme; k++) {
                int rr = r + DR[k], cc = c + DC[k];
                if (isnan(z[(int64_t)rr * nc + cc])) seme = 1;
            }
            if (seme) {
                visto[i] = 1;
                voce e = {z[i], z[i], seq++, i};
                if (metti(&h, e)) { free(visto); free(padre); free(h.a); return -1; }
            }
        }
    }
    while (h.n > 0) {
        voce e = togli(&h);
        int r = (int)(e.i / nc), c = (int)(e.i % nc);
        for (int k = 1; k <= 8; k++) {
            int rr = r + DR[k], cc = c + DC[k];
            if (rr < 0 || cc < 0 || rr >= nr || cc >= nc) continue;
            int64_t j = (int64_t)rr * nc + cc;
            if (visto[j] || isnan(z[j])) continue;
            visto[j] = 1;
            float v = z[j] > e.v ? z[j] : e.v;
            riempito[j] = v;
            padre[j] = (int8_t)(((k + 3) % 8) + 1);    /* direzione opposta a k */
            voce f = {v, z[j], seq++, j};
            if (metti(&h, f)) { free(visto); free(padre); free(h.a); return -1; }
        }
    }
    free(h.a);
    free(visto);
    for (int r = 0; r < nr; r++) {
        for (int c = 0; c < nc; c++) {
            int64_t i = (int64_t)r * nc + c;
            if (dir[i] < 0) continue;
            float zi = riempito[i];
            double meglio = 0.0;
            int km = 0;
            for (int k = 1; k <= 8; k++) {
                int rr = r + DR[k], cc = c + DC[k];
                if (rr < 0 || cc < 0 || rr >= nr || cc >= nc) continue;
                int64_t j = (int64_t)rr * nc + cc;
                if (dir[j] < 0) continue;
                float zj = riempito[j];
                if (!(zj < zi)) continue;
                double p = (double)(zi - zj) / ((k % 2) ? 1.0 : 1.4142135623730951);
                if (p > meglio) { meglio = p; km = k; }
            }
            dir[i] = (int8_t)(km ? km : padre[i]);
        }
    }
    free(padre);
    return 0;
}

int accumula(int nr, int nc, const int8_t *dir, const double *peso, double *acc) {
    int64_t n = (int64_t)nr * nc;
    uint8_t *entra = (uint8_t *)calloc((size_t)n, 1);
    int64_t *pila = (int64_t *)malloc((size_t)n * sizeof(int64_t));
    if (!entra || !pila) { free(entra); free(pila); return -1; }
    for (int64_t i = 0; i < n; i++) acc[i] = dir[i] < 0 ? 0.0 : peso[i];
    for (int64_t i = 0; i < n; i++) {
        int k = dir[i];
        if (k <= 0) continue;
        int r = (int)(i / nc) + DR[k], c = (int)(i % nc) + DC[k];
        if (r < 0 || c < 0 || r >= nr || c >= nc) continue;
        entra[(int64_t)r * nc + c]++;
    }
    int64_t top = 0;
    for (int64_t i = 0; i < n; i++)
        if (dir[i] >= 0 && entra[i] == 0) pila[top++] = i;
    while (top > 0) {
        int64_t i = pila[--top];
        int k = dir[i];
        if (k <= 0) continue;
        int r = (int)(i / nc) + DR[k], c = (int)(i % nc) + DC[k];
        if (r < 0 || c < 0 || r >= nr || c >= nc) continue;
        int64_t j = (int64_t)r * nc + c;
        acc[j] += acc[i];
        if (--entra[j] == 0) pila[top++] = j;
    }
    free(entra);
    free(pila);
    return 0;
}
