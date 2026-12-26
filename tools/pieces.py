"""Split a recording at its natural pauses and list the pieces that could be the wanted line."""
import numpy as np
def level(x):
    n = len(x)//160; r = (x[:n*160].reshape(n,160)**2).mean(1); return 10*np.log10(np.convolve(r,np.ones(3)/3,"same")+1e-8)
def pauses(db):
    """[(start, end, depth)] in 10 ms steps: stretches clearly quieter than the speech around them."""
    out = []; n = len(db)
    loc = np.array([np.quantile(db[max(0,i-150):i+150], .85) for i in range(0,n,10)]).repeat(10)[:n]
    low = np.array([np.quantile(db[max(0,i-250):i+250], .08) for i in range(0,n,10)]).repeat(10)[:n]
    q = db < np.minimum(loc-9, low+.45*(loc-low)); i = 0
    while i < n:
        if q[i]:
            j = i
            while j < n and q[j]: j += 1
            if j-i >= 7 or i == 0 or j == n: out.append((i, j, float((loc-db)[i:j].max())))
            i = j
        else: i += 1
    return out
def candidates(db, want, limit=14):
    """want: expected seconds. -> [(a, b, quiet_before, quiet_after)] in 10 ms steps, voice only."""
    P = pauses(db); C = []
    for x in range(len(P)-1):
        for y in range(x+1, len(P)):
            a, b = P[x][1], P[y][0]; d = (b-a)/100
            if d > max(1.75*want, want+.5): break
            if d >= .5*want and d > .16:
                inner = max([p[1]-p[0] for p in P[x+1:y]] or [0])
                C.append((abs(np.log(d/want)) + .004*max(0,inner-25), a, b, P[x][1]-P[x][0], P[y][1]-P[y][0]))
    return [c[1:] for c in sorted(C)[:limit]]
