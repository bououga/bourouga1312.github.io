import numpy as np
from scipy import signal
from scipy.ndimage import uniform_filter1d, gaussian_filter1d

def third_oct_centers(): return 1000*2**(np.arange(-17,15)/3)

def target_curve(c):
    t=np.where(c<250,0.0,-3.0*np.log2(c/250))
    t=t+np.where(c<60,-6*np.log2(60/c),0)
    t=t+np.where(c>12000,-9*np.log2(c/12000),0)
    return t

def stft_process(x, sr, n=4096, hop=1024, supp=True, adaptive=True,
                 supp_lo=1500, supp_hi=14000, thr=3.0, ratio=0.6, cap=5.0,
                 adapt_w=0.4, adapt_cap=2.0, adapt_smooth_s=6.0, verbose=True):
    """x: (N,2). Gain linked (calculé sur le mid), appliqué à L et R."""
    win=signal.windows.hann(n,sym=False)
    f,t,ZL=signal.stft(x[:,0],sr,window=win,nperseg=n,noverlap=n-hop,boundary='even')
    _,_,ZR=signal.stft(x[:,1],sr,window=win,nperseg=n,noverlap=n-hop,boundary='even')
    M=np.abs(ZL+ZR)/2; P=M**2+1e-14; Pdb=10*np.log10(P)
    G=np.zeros_like(Pdb)  # gain en dB (F,T)
    lf=np.log2(np.maximum(f,10))
    # --- 1) suppression dynamique des résonances (type « soothe ») ---
    if supp:
        # enveloppe spectrale : moyenne glissante en log-fréquence (~1/3 oct) via interpolation sur grille log
        grid=np.linspace(np.log2(20),np.log2(sr/2),1200); step=grid[1]-grid[0]
        Pg=np.array([np.interp(grid,lf,Pdb[:,k]) for k in range(Pdb.shape[1])]).T
        env=uniform_filter1d(Pg,max(3,int((1/3)/step)),axis=0)
        env=np.array([np.interp(lf,grid,env[:,k]) for k in range(env.shape[1])]).T
        # bruit de fond temporel : la référence est aussi lissée dans le temps (ne cible que l'excès instantané)
        ex=Pdb-env
        gr=-np.clip((ex-thr)*ratio,0,cap)
        band=((f>=supp_lo)&(f<=supp_hi)).astype(float)
        band=gaussian_filter1d(band,8)  # fondu en bord de bande
        gr*=band[:,None]
        gr=gaussian_filter1d(gr,1.5,axis=0)            # lissage fréquentiel
        # attaque rapide / relâchement lent dans le temps
        r=np.exp(-hop/(0.12*sr)); out=np.zeros_like(gr); cur=np.zeros(gr.shape[0])
        for k in range(gr.shape[1]):
            g=gr[:,k]; cur=np.where(g<cur,g,g+(cur-g)*r); out[:,k]=cur
        G+=out
        if verbose: print(f"suppression : GR moy {(-out[band>0.5]).mean():.2f} dB, p99 {np.percentile(-out[band>0.5],99):.1f} dB")
    # --- 2) correction tonale adaptative par section ---
    if adaptive:
        fc=third_oct_centers(); fc=fc[(fc>40)&(fc<18000)]
        E=np.array([P[(f>=c/2**(1/6))&(f<c*2**(1/6))].sum(0) for c in fc])+1e-14
        Edb=10*np.log10(E)
        sm=max(1,int(adapt_smooth_s*sr/hop))
        Edb=uniform_filter1d(Edb,sm,axis=1)
        Tg=target_curve(fc)[:,None]
        glob=Edb.mean(1,keepdims=True)
        sel=(fc>=200)&(fc<=5000)
        dev=(Edb-Edb[sel].mean(0))-(glob-glob[sel].mean())  # écart de la section au profil moyen
        adj=np.clip(-adapt_w*dev,-adapt_cap,adapt_cap)
        loud=Edb.max(0); quiet=loud<np.percentile(loud,10)   # pas de correction dans le quasi-silence
        adj[:,quiet]=0
        adj=uniform_filter1d(adj,sm,axis=1)
        A=np.array([np.interp(lf,np.log2(fc),adj[:,k]) for k in range(adj.shape[1])]).T
        A[f<40]=0
        G+=A
        if verbose: print(f"adaptatif : |corr| moy {np.abs(adj).mean():.2f} dB, max {np.abs(adj).max():.1f} dB")
    g=10**(G/20)
    _,yL=signal.istft(ZL*g,sr,window=win,nperseg=n,noverlap=n-hop)
    _,yR=signal.istft(ZR*g,sr,window=win,nperseg=n,noverlap=n-hop)
    y=np.stack([yL,yR],1)[:len(x)]
    if len(y)<len(x): y=np.pad(y,((0,len(x)-len(y)),(0,0)))
    return y
