import numpy as np, soundfile as sf, pyloudnorm as pyln, subprocess, os, json, sys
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
    y=signal.sosfilt(d['sos'],y,axis=0); return y
def clip(y,thr): return y if thr is None else thr*np.tanh(y/thr)
def zones(y):
    m=y.mean(1); f,P=signal.welch(m,SR,nperseg=8192); tot=P[(f>=20)&(f<=16000)].sum()
    return np.array([10*np.log10(P[(f>=a)&(f<b)].sum()/tot+1e-20) for _,a,b in ZONES]), np.array([P[(f>=a)&(f<b)].sum()/tot for _,a,b in ZONES])
def load(p):
    x,sr=sf.read(p); assert sr==SR; return x
meter=pyln.Meter(SR)
V={'v2':load(O+'Desert-de-glace_MASTER-v2-ref_24bit.wav'),'v5f':load(W+'master_v5f.wav'),'v5g':load(W+'master_v5g.wav')}
REF=load(W+'ref.wav'); REFL=meter.integrated_loudness(REF)
for k in V: V[k]=V[k]*db(REFL-meter.integrated_loudness(V[k]))        # même loudness que la référence : comparaison au même volume de départ
res={}
car_noise=None
for dn,d in DEV.items():
    yr=play(REF,d); zr,wr=zones(yr); lr=meter.integrated_loudness(clip(yr,d['clip'])) ; thr=d['clip']
    dsr=lambda y: 10*np.log10(np.mean((clip(y,thr)-y)**2)/np.mean(y**2)) if thr else -99.0
    if d.get('car'):
        n=np.random.RandomState(1).randn(len(REF),2); n=signal.sosfilt(signal.butter(2,450,'lp',fs=SR,output='sos'),n,axis=0)
        n=n+signal.sosfilt(signal.butter(2,90,'lp',fs=SR,output='sos'),n,axis=0)*2; car_noise=n*db(meter.integrated_loudness(yr)-9-meter.integrated_loudness(n))
    for k,x in V.items():
        y=play(x,d); z,_=zones(y); diff=z-zr; w=wr+0.02; err=float(np.sqrt(np.sum(w*diff**2)/np.sum(w)))
        yc=clip(y,thr); res[(dn,k)]=dict(err=err,diff=diff,dl=meter.integrated_loudness(yc)-lr,dd=dsr(y)-dsr(yr))
# mono et voiture
mono={}
for k,x in V.items():
    M=(x[:,0]+x[:,1])/2; mm=np.stack([M,M],1); st=meter.integrated_loudness(x); mo=meter.integrated_loudness(mm)
    f,Ps=signal.welch(x.mean(1)*0+ (x[:,0]**2+x[:,1]**2)**0.5,SR,nperseg=8192)  # inutilisé
    mono[k]=mo-st
mono['ref']=meter.integrated_loudness(np.stack([(REF[:,0]+REF[:,1])/2]*2,1))-REFL
d=DEV['Voiture (autoroute)']; car={}
def car_stats(x):
    y=play(x,d); yc=clip(y,d['clip']); m=yc.mean(1); nm=car_noise.mean(1); w=int(3*SR); out=[]
    for i in range(0,len(m)-w,SR):
        seg=m[i:i+w]; sn=nm[i:i+w]
        f,P=signal.welch(seg,SR,nperseg=4096); _,N=signal.welch(sn,SR,nperseg=4096)
        vb=(f>=300)&(f<=4000); bb=(f>=40)&(f<=120); out.append((10*np.log10(P[vb].sum()/N[vb].sum()),10*np.log10(P[bb].sum()/N[bb].sum())))
    o=np.array(out); return dict(voix_mask=float(np.mean(o[:,0]<6)*100),voix_snr=float(np.median(o[:,0])),bass_snr=float(np.median(o[:,1])))
for k,x in V.items(): car[k]=car_stats(x)
car['ref']=car_stats(REF)
# codecs et plateformes
def codec(x,name,args,ext):
    tmp=W+'cd_in.wav'; sf.write(tmp,x.astype(np.float32),SR,subtype='FLOAT'); o=W+'cd_out.'+ext
    subprocess.run(['ffmpeg','-v','error','-y','-i',tmp]+args+[o],check=True); subprocess.run(['ffmpeg','-v','error','-y','-i',o,'-ar',str(SR),'-c:a','pcm_f32le',W+'cd_dec.wav'],check=True)
    y,_=sf.read(W+'cd_dec.wav'); tp=20*np.log10(np.max(np.abs(signal.resample_poly(y,4,1,axis=0)))); return tp,int(np.sum(np.abs(y)>=1.0))
codecs={'MP3 128k':(['-c:a','libmp3lame','-b:a','128k'],'mp3'),'AAC 128k':(['-c:a','aac','-b:a','128k'],'m4a'),'AAC 256k':(['-c:a','aac','-b:a','256k'],'m4a'),'Opus 96k':(['-c:a','libopus','-b:a','96k'],'opus')}
cod={k:{cn:codec(x,cn,*a) for cn,a in codecs.items()} for k,x in V.items()}
json.dump(dict(res={f"{a}|{b}":dict(err=v['err'],diff=list(v['diff']),dl=v['dl'],dd=v['dd']) for (a,b),v in res.items()},mono=mono,car=car,cod=cod,zones=[z[0] for z in ZONES]),open(W+'banc2.json','w'))
print("=== Écart tonal pondéré à la référence, par appareil (dB, plus bas = plus proche) ===")
print(f"{'appareil':24s}  v2    v5f    v5g  | volume perçu vs réf (dB)  v2     v4     v5   | distorsion vs réf (dB) v2  v4  v5")
for dn in DEV:
    print(f"{dn:24s} {res[(dn,'v2')]['err']:5.2f}  {res[(dn,'v5f')]['err']:5.2f}  {res[(dn,'v5g')]['err']:5.2f}   |   {res[(dn,'v2')]['dl']:+5.2f} {res[(dn,'v5f')]['dl']:+5.2f} {res[(dn,'v5g')]['dl']:+5.2f}   |  {res[(dn,'v2')]['dd']:+5.1f} {res[(dn,'v5f')]['dd']:+5.1f} {res[(dn,'v5g')]['dd']:+5.1f}")
print("moyenne écart tonal :",{k:round(float(np.mean([res[(dn,k)]['err'] for dn in DEV])),2) for k in V}, "| pire appareil :",{k:max(((res[(dn,k)]['err'],dn) for dn in DEV)) for k in V})
print("\n=== Mono (perte de volume en somme mono, dB) ===",{k:round(v,2) for k,v in mono.items()})
print("=== Voiture : voix masquée (% du temps SNR<6 dB) / SNR voix médian / SNR grave médian ===")
for k,v in car.items(): print(f"  {k:4s} {v['voix_mask']:5.1f} %   {v['voix_snr']:+5.1f} dB   {v['bass_snr']:+5.1f} dB")
print("=== Codecs : true peak après décodage (dBTP) / échantillons >= 0 dBFS ===")
for k,v in cod.items(): print(f"  {k}: "+"  ".join(f"{cn} {tp:+.2f}/{ov}" for cn,(tp,ov) in v.items()))
