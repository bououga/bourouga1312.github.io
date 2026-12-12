import soundfile as sf, numpy as np, glob, json
from scipy import signal
U='/root/.claude/uploads/5421960c-3242-5af4-a85a-aadb024a608e/'
FC=1000*2**(np.arange(-18,15)/3)
def ltas(x,sr,gate=None):
    f,t,Z=signal.stft(x,sr,nperseg=4096,noverlap=2048); P=np.abs(Z)**2
    e=10*np.log10(P[(f>100)&(f<5000)].sum(0)+1e-20)
    sel=(e>e.max()-gate) if gate else np.ones(len(e),bool)
    p=P[:,sel].mean(1); out=[]
    for fc in FC:
        k=(f>=fc/2**(1/6))&(f<fc*2**(1/6)); out.append(10*np.log10(p[k].sum()+1e-20) if k.any() else -200)
    return np.array(out),f,P,e
# doublons Prise 9
P9=[sf.read(U+n)[0] for n in ['175bed4e-rec_-_Prise_9_.1.aif','181128c9-rec_-_Prise_9.aif','5a8f7298-rec_-_Prise_9_.2.aif','ee5d8494-rec_-_Prise_9_.3.aif']]
print("Prise 9 : copies identiques ?",[bool(np.array_equal(P9[0],p)) for p in P9[1:]])
P13=[sf.read(U+n)[0] for n in ['fb33f57c-rec__Prise_13.aif','e4613de9-rec__Prise_13.1.aif']]; print("Prise 13 identiques ?",np.array_equal(*P13))
P12=[sf.read(U+n)[0] for n in ['2553664a-rec__Prise_12_mixe__1.aif','3c47c225-rec__Prise_12_mixe__1.1.aif']]; print("Prise 12 mixé identiques ?",np.array_equal(*P12))
sr=48000
S={'Prise 9':P9[0],'Prise 12 mixé':P12[0],'Prise 12 mixé .1':P12[1],'Prise 13':P13[0],'Prise 12.11 (1,5 s)':sf.read(U+'f60a0cd1-rec_Prise_12.11.aif')[0]}
# voix du morceau (stem demucs, 44.1k)
vs,sr2=sf.read('sep2/htdemucs/src/vocals.wav'); vs=vs.mean(1)
Lv,_,_,_=ltas(vs,sr2,gate=25)
print("\n1/3 oct (dB, normalisé à 500-2000 Hz) : voix du morceau vs prises, bandes actives (gate 25 dB)")
res={}
k=(FC>=500)&(FC<=2000)
for n,x in S.items():
    L,f,P,e=ltas(x,sr,gate=25); L=L-np.mean(L[k]); res[n]=L
Lv=Lv-np.mean(Lv[k]); res['Désert (stem)']=Lv
hdr="  Hz   "+"".join(f"{n[:11]:>12s}" for n in res)
print(hdr)
for i,fc in enumerate(FC):
    if fc<40 or fc>20000: continue
    print(f"{fc:6.0f} "+"".join(f"{res[n][i]:12.1f}" for n in res))
json.dump({n:list(map(float,v)) for n,v in res.items()},open('prises/ltas_prises.json','w'))
# bruit réel : Prise 9, 10 % des trames les plus faibles
x=P9[0]; L,f,P,e=ltas(x,sr)
q=e<=np.percentile(e,10); print("\nPrise 9 : trames de bruit (10 % les plus faibles) =",q.sum(),"trames, niveau bande 100-5k:",round(float(np.median(e[q])),1),"dB, voix médiane:",round(float(np.median(e[e>e.max()-25])),1),"dB")
noise=P[:,q].mean(1); nf=[]
for fc in FC:
    kk=(f>=fc/2**(1/6))&(f<fc*2**(1/6)); nf.append(10*np.log10(noise[kk].sum()+1e-20) if kk.any() else -200)
nf=np.array(nf); print("plancher de bruit par tiers d'octave (dB abs):")
print("  "+" ".join(f"{int(fc)}:{v:.0f}" for fc,v in zip(FC,nf) if 30<fc<20000))
# bourdonnement secteur
for h in (50,60,100,120,150,180):
    kk=(f>=h-2)&(f<=h+2); print(f"  {h} Hz : {10*np.log10(noise[kk].sum()+1e-20)-10*np.log10(noise[(f>=h-12)&(f<=h-6)].sum()+1e-20):+.1f} dB au-dessus du voisinage")
np.save('prises/noise_psd_p9.npy',noise); np.save('prises/noise_f.npy',f)
