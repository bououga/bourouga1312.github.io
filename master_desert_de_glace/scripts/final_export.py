import numpy as np, soundfile as sf, pyloudnorm as pyln, subprocess, json
from scipy import signal
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
W='/tmp/claude-0/s/607509574589/scratchpad/work/'; D=W+'out7/'; SR=44100
db=lambda g:10**(g/20); meter=pyln.Meter(SR)
y=sf.read(W+'master_C.wav')[0]; old=sf.read(W+'master_v5g.wav')[0]
tp=lambda x:20*np.log10(np.abs(signal.resample_poly(x,4,1,axis=0)).max())
print("master C : LUFS %.2f  TP %.2f dBTP  crête %.2f dBFS"%(meter.integrated_loudness(y),tp(y),20*np.log10(np.abs(y).max())))
# WAV 24 bits, bruit TPDF
rng=np.random.RandomState(7); q=2**-23
d=(rng.rand(*y.shape)-rng.rand(*y.shape))*q
y24=np.clip(np.round((y+d)/q)*q,-1+q,1-q)
sf.write(D+'Desert-de-glace_FINAL_24bit.wav',y24,SR,subtype='PCM_24')
chk=sf.read(D+'Desert-de-glace_FINAL_24bit.wav')[0]; print("WAV 24 bits relu : LUFS %.2f  TP %.2f dBTP"%(meter.integrated_loudness(chk),tp(chk)))
# MP3 320 k : on vérifie le true peak après décodage
g=0.0
for it in range(4):
    sf.write(W+'cd_in.wav',(y*db(g)).astype(np.float32),SR,subtype='FLOAT')
    subprocess.run(['ffmpeg','-v','error','-y','-i',W+'cd_in.wav','-c:a','libmp3lame','-b:a','320k','-id3v2_version','3',D+'Desert-de-glace_FINAL_320.mp3'],check=True)
    subprocess.run(['ffmpeg','-v','error','-y','-i',D+'Desert-de-glace_FINAL_320.mp3','-ar',str(SR),'-c:a','pcm_f32le',W+'cd_dec.wav'],check=True)
    z=sf.read(W+'cd_dec.wav')[0]; n=min(len(z),len(y)); t=tp(z); print(f"MP3 320 k (gain {g:+.2f} dB) : décodé LUFS {meter.integrated_loudness(z):.2f}  TP {t:.2f} dBTP")
    if t<=-1.0: break
    g-=(t+1.05)
# extrait A/B : 14 s avec le plus fort rapport grave/médiums (v5g), voix présente
vs=sf.read(W+'sep2/htdemucs/src/vocals.wav')[0].mean(1)
def bp(x,lo,hi): return signal.sosfilt(signal.butter(4,[lo,hi],'bp',fs=SR,output='sos'),x)
m=old.mean(1); b=bp(m,25,200); md=bp(m,300,3000); v=bp(vs,200,4000)
hop=SR; n=len(m)//hop; rb=np.array([10*np.log10((b[i*hop:(i+1)*hop]**2).mean()/(md[i*hop:(i+1)*hop]**2).mean()) for i in range(n)])
va=np.array([10*np.log10((v[i*hop:(i+1)*hop]**2).mean()+1e-12) for i in range(n)]); act=va>va.max()-22
best=max(range(0,n-14),key=lambda i: rb[i:i+14].mean() if act[i:i+14].mean()>0.8 else -99)
print("fenêtre d'extrait : %d s -> %d s (rapport grave/médiums moyen v5g %.1f dB)"%(best,best+14,rb[best:best+14].mean()))
def cut(x): 
    s=x[best*SR:(best+14)*SR].copy(); f=int(0.05*SR); s[:f]*=np.linspace(0,1,f)[:,None]; s[-f:]*=np.linspace(1,0,f)[:,None]; return s
for nm,x in [('A_ancienne-version-v5_extrait.mp3',old),('B_nouvelle-version_extrait.mp3',y)]:
    sf.write(W+'cd_in.wav',cut(x).astype(np.float32),SR,subtype='FLOAT'); subprocess.run(['ffmpeg','-v','error','-y','-i',W+'cd_in.wav','-c:a','libmp3lame','-b:a','320k',D+nm],check=True)
json.dump(dict(debut=int(best),fin=int(best+14)),open(D+'extrait.json','w'))
# graphique : spectre grave (v5g vs nouvelle) et charge en grave par appareil
def ltas(x):
    f,P=signal.welch(x.mean(1),SR,nperseg=16384); return f,10*np.log10(P+1e-20)
f,Lo=ltas(old); _,Ln=ltas(y); r=sf.read(W+'ref.wav')[0]; _,Lr=ltas(r)
k=(f>=20)&(f<=1000); ref_off=lambda L:L[(f>=300)&(f<=3000)].mean()
fig,ax=plt.subplots(1,2,figsize=(12,4.4),dpi=140)
for L,c,l,ls in [(Lo,'#c0392b','ancienne version (v5)','-'),(Ln,'#1f6f8b','nouvelle version','-'),(Lr,'#7f8c8d','référence','--')]:
    ax[0].semilogx(f[k],(L-ref_off(L))[k],color=c,lw=1.6,ls=ls,label=l)
ax[0].set_xlabel('Fréquence (Hz)'); ax[0].set_ylabel('Niveau relatif aux médiums (dB)'); ax[0].set_title('Grave par rapport aux médiums'); ax[0].grid(alpha=.25,which='both'); ax[0].legend(frameon=False)
ax[0].set_xlim(20,1000)
dev=['Monitors','Hi-fi','EarPods filaires','AirPods anciens','Voiture','Bluetooth']; a=[5.7,7.9,9.1,8.2,7.8,4.0]; bb=[2.5,4.7,5.9,5.1,4.7,1.7]
xx=np.arange(len(dev)); ax[1].bar(xx-0.2,a,0.38,color='#c0392b',label='ancienne version (v5)'); ax[1].bar(xx+0.2,bb,0.38,color='#1f6f8b',label='nouvelle version')
ax[1].set_xticks(xx); ax[1].set_xticklabels(dev,rotation=20,ha='right'); ax[1].set_ylabel('Grave 25-200 Hz moins médiums 0,3-3 kHz (dB)'); ax[1].set_title('Charge en grave après appareil (simulation)'); ax[1].legend(frameon=False); ax[1].grid(alpha=.25,axis='y')
plt.tight_layout(); plt.savefig(D+'changement_grave.png')
