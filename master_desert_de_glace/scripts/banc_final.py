import numpy as np, soundfile as sf, pyloudnorm as pyln, subprocess, json
from scipy import signal
W='/tmp/claude-0/s/607509574589/scratchpad/work/'; O='/home/user/bourouga1312.github.io/master_desert_de_glace/'
db=lambda g:10**(g/20); SR=44100
def peq(f0,g,Q):
    A=db(g/2); w0=2*np.pi*f0/SR; al=np.sin(w0)/(2*Q); b=np.array([1+al*A,-2*np.cos(w0),1-al*A]); a=np.array([1+al/A,-2*np.cos(w0),1-al/A]); return np.concatenate([b/a[0],a/a[0]])[None,:]
def build(hp,lp,peqs):
    s=[signal.butter(hp[1],hp[0],'hp',fs=SR,output='sos'),signal.butter(lp[1],lp[0],'lp',fs=SR,output='sos')]+[peq(*p) for p in peqs]; return np.vstack(s)
# classes d'appareils : approximations de réponses typiques (pas des mesures de modèles précis)
DEV={
 'Monitors de studio':   dict(sos=build((35,4),(20000,2),[]),width=1.0,clip=None),
 'Casque hi-fi':         dict(sos=build((20,2),(20000,2),[(90,3.5,0.7),(3000,2.0,1.0),(9000,-2,1.5)]),width=1.0,clip=None),
 'Écouteurs intra':      dict(sos=build((35,2),(15000,4),[(60,3,0.7),(3000,4,1.2),(8000,-3,2)]),width=1.0,clip=None),
 'EarPods filaires (scellés)': dict(sos=build((30,2),(14000,2),[(80,5,0.7),(180,3,1.0),(3000,4,1.0),(9000,-3,1.5)]),width=1.0,clip=None),
 'AirPods vieille gén.': dict(sos=build((35,2),(13000,2),[(90,4,0.8),(160,2.5,1.0),(3200,3,1.0),(8000,-3,1.5)]),width=1.0,clip=None),
 'Casque console/gaming':dict(sos=build((45,2),(12000,2),[(90,6,0.7),(2500,-2,1.0),(7000,4,1.5)]),width=1.0,clip=0.9),
 'Voiture (autoroute)':  dict(sos=build((45,2),(14000,2),[(70,5,0.8),(2500,2,1.0),(9000,-2,1.0)]),width=0.7,clip=0.9,car=True),
 'TV intégrée':          dict(sos=build((110,4),(15000,2),[(220,4,2),(2000,2,1),(10000,-3,1)]),width=0.4,clip=0.5),
 'Ordi portable':        dict(sos=build((220,4),(14000,2),[(700,2,2),(1500,3,1.5),(4000,-2,2)]),width=0.4,clip=0.35),
 'Enceinte Bluetooth':   dict(sos=build((85,4),(14000,2),[(110,6,1.0),(2500,1,1.0)]),width=0.0,clip=0.45),
 'Téléphone (HP mono)':  dict(sos=build((380,4),(9000,2),[(1800,5,1.5),(3500,3,2)]),width=0.0,clip=0.3),
}
ZONES=[('sub',20,60),('graves',60,200),('bas-méd.',200,800),('médiums',800,3000),('présence',3000,6000),('aigus',6000,16000)]
def play(x,d):
    M=(x[:,0]+x[:,1])/2; S=(x[:,0]-x[:,1])/2; y=np.stack([M+d['width']*S,M-d['width']*S],1)
    return signal.sosfilt(d['sos'],y,axis=0)
def clip(y,thr): return y if thr is None else thr*np.tanh(y/thr)
def bandp(m,lo,hi):
    f,P=signal.welch(m,SR,nperseg=8192); return P[(f>=lo)&(f<hi)].sum()
def zones(y):
    m=y.mean(1); tot=bandp(m,20,16000); return np.array([10*np.log10(bandp(m,a,b)/tot+1e-20) for _,a,b in ZONES])
def load(p):
    x,sr=sf.read(p); assert sr==SR; return x
meter=pyln.Meter(SR)
V={'v5g':load(W+'master_v5g.wav'),'v6':load(W+'master_v6.wav'),'A':load(W+'master_A.wav'),'B':load(W+'master_B.wav'),'C':load(W+'master_C.wav')}
REF=load(W+'ref.wav'); REFL=meter.integrated_loudness(REF)
for k in V: V[k]=V[k]*db(REFL-meter.integrated_loudness(V[k]))
# 1. charge en grave après chaque appareil : (25-200 Hz) / (300-3000 Hz), médiane sur fenêtres de 1 s
def bass_load(x,d):
    y=clip(play(x,d),d['clip']).mean(1); w=SR; out=[]
    for i in range(0,len(y)-w,w//2):
        s=y[i:i+w]; out.append(10*np.log10(bandp(s,25,200)/bandp(s,300,3000)))
    o=np.array(out); return float(np.median(o)),float(np.percentile(o,90))
print("=== Charge en grave après appareil : rapport 25-200 Hz / 300-3000 Hz (dB), médiane | 90e centile ===")
rows={}
print(f"{'appareil':28s} {'réf':>12s} {'v5g':>12s} {'v6':>12s} {'A':>12s} {'B':>12s} {'C':>12s}   A-v5g")
for dn,d in DEV.items():
    r={k:bass_load(x,d) for k,x in {'ref':REF,**V}.items()}; rows[dn]=r
    print(f"{dn:28s} "+" ".join(f"{r[k][0]:+5.1f}|{r[k][1]:+5.1f} " for k in ['ref','v5g','v6','A','B','C'])+f"  {r['A'][0]-r['v5g'][0]:+.1f}")
# 2. zones tonales nues
print("\n=== Zones tonales sans appareil (dB relatif au total 20 Hz-16 kHz) ===")
print(f"{'':6s}"+"".join(f"{z[0]:>10s}" for z in ZONES))
for k,x in {'réf':REF,**V}.items(): print(f"{k:6s}"+"".join(f"{v:10.1f}" for v in zones(x)))
# 3. écart tonal pondéré (même formule que banc2)
print("\n=== Écart tonal pondéré à la référence par appareil (dB) ===")
res={}
for dn,d in DEV.items():
    zr=zones(play(REF,d)); wr=10**(zr/10)+0.02
    for k,x in V.items():
        diff=zones(play(x,d))-zr; res[(dn,k)]=float(np.sqrt(np.sum(wr*diff**2)/np.sum(wr)))
    print(f"{dn:28s} "+"  ".join(f"{k} {res[(dn,k)]:.2f}" for k in V))
print("moyenne :",{k:round(float(np.mean([res[(dn,k)] for dn in DEV])),2) for k in V})
# 4. proxy de voix doublée : corrélation enveloppe voix (200-4000 Hz) / enveloppe grave 40-100 Hz du master
vs=sf.read(W+'sep2/htdemucs/src/vocals.wav')[0].mean(1)
ns=sf.read(W+'sep2/htdemucs/src/no_vocals.wav')[0].mean(1)
def env(x,lo,hi,hop=2205):
    sos=signal.butter(4,[lo,hi],'bp',fs=SR,output='sos'); y=signal.sosfilt(sos,x); n=len(y)//hop
    e=np.sqrt((y[:n*hop].reshape(n,hop)**2).mean(1)+1e-12); return 20*np.log10(e)
ev=env(vs,200,4000); act=ev>ev.max()-30
def corr(x):
    m=x.mean(1)[:len(vs)]; eb=env(m,40,100)[:len(ev)]
    a=ev[act]; b=eb[act]; return float(np.corrcoef(a,b)[0,1])
def corr_inst(x):
    eb=env(x[:len(vs)],40,100)[:len(ev)]; return float(np.corrcoef(ev[act],eb[act])[0,1])
print("\n=== Proxy voix doublée : corrélation enveloppe voix (200-4k) vs enveloppe 40-100 Hz (plus bas = moins doublé) ===")
print(f"  grave de l'instru naturelle seule : {corr_inst(ns):+.3f}")
for k,x in {'réf':REF,**V}.items(): print(f"  {k:4s} : {corr(x):+.3f}")
# 5. voix / instru
print("\n=== Codecs : true peak après décodage (dBTP) ===")
def codec(x,args,ext):
    sf.write(W+'cd_in.wav',x.astype(np.float32),SR,subtype='FLOAT'); o=W+'cd_out.'+ext
    subprocess.run(['ffmpeg','-v','error','-y','-i',W+'cd_in.wav']+args+[o],check=True); subprocess.run(['ffmpeg','-v','error','-y','-i',o,'-ar',str(SR),'-c:a','pcm_f32le',W+'cd_dec.wav'],check=True)
    y,_=sf.read(W+'cd_dec.wav'); return 20*np.log10(np.max(np.abs(signal.resample_poly(y,4,1,axis=0)))),int(np.sum(np.abs(y)>=1.0))
codecs={'MP3 128k':(['-c:a','libmp3lame','-b:a','128k'],'mp3'),'AAC 128k':(['-c:a','aac','-b:a','128k'],'m4a'),'AAC 256k':(['-c:a','aac','-b:a','256k'],'m4a'),'Opus 96k':(['-c:a','libopus','-b:a','96k'],'opus')}
for t in 'ABC':
    x=sf.read(W+f'master_{t}.wav')[0]
    print(f"  {t} : "+"  ".join(f"{cn} {tp:+.2f}/{ov}" for cn,(tp,ov) in {cn:codec(x,*a) for cn,a in codecs.items()}.items()))
mono=lambda x: meter.integrated_loudness(np.stack([(x[:,0]+x[:,1])/2]*2,1))-meter.integrated_loudness(x)
print("\nMono (perte dB) :",{k:round(mono(x),2) for k,x in V.items()})
for k,x in {**V}.items(): print(k,"LUFS",round(meter.integrated_loudness(x),2),"corr G/D",round(float(np.corrcoef(x[:,0],x[:,1])[0,1]),3))
