import numpy as np, soundfile as sf, pyloudnorm as pyln, json
from scipy import signal
from essai_voix import *
v,sr=sf.read(W+'sep2/htdemucs/src/vocals.wav'); x,_=sf.read(W+'src.wav'); n=min(len(v),len(x)); v=v[:n]; x=x[:n]; inst=x-v
ref,_=sf.read(W+'sep2/htdemucs/ref/vocals.wav')
i0=int(open(W+'excerpt.txt').read()); i1=i0+int(14*sr); sl=slice(i0,i1)
meter=pyln.Meter(sr)
def ltas_v(a):
    m=a.mean(1); nn=8192; f,t,Z=signal.stft(m,sr,nperseg=nn,noverlap=nn//2); P=np.abs(Z)**2; e=10*np.log10(P.sum(0)+1e-20); P=P[:,e>e.max()-25].mean(1)
    L=np.array([10*np.log10(P[(f>=c/2**(1/6))&(f<c*2**(1/6))].sum()+1e-20) for c in FC]); return L-L[(FC>=300)&(FC<=3000)].mean()
Lref=ltas_v(ref); sel=(FC>=250)&(FC<=12500)
def dist(a): return float(np.sqrt(np.mean((ltas_v(a)-Lref)[sel]**2)))
def sdr(o,p):
    _,act=active_level(o,sr); a=o.mean(1)[act]; b=(p-o).mean(1)[act]; return float(10*np.log10(np.sum(a**2)/np.sum(b**2)))
mix0=x[sl]; L0=meter.integrated_loudness(mix0); rows=[]; outs={}
print(f"voix d'origine : distance spectrale à la voix de référence {dist(v[sl]):.2f} dB")
for s in [1.0,0.8,0.6,0.4]:
    st,inf,gc,gt=chain(v,sr,s)
    for name in ['rest','corr','final']:
        pv=st[name][sl]; mix=inst[sl]+pv; mix*=db(L0-meter.integrated_loudness(mix))      # niveau égalisé : pas de victoire au volume
        outs[(s,name)]=mix; rows.append((s,name,dist(pv),sdr(v[sl],pv)))
    print(f"s={s}: restauration -{-inf['red_db']:.2f} dB en moyenne ({inf['bins3']:.0f} % des points à plus de 3 dB)")
print("\n s    étape   distance_ref(dB)   fidélité_SDR(dB)")
for r in rows: print(f"{r[0]:.1f}  {r[1]:6s}  {r[2]:8.2f}          {r[3]:7.1f}")
import pickle; pickle.dump((outs,rows),open(W+'essai_out.pkl','wb')); sf.write(W+'ess_orig.wav',mix0,sr,subtype='FLOAT')
