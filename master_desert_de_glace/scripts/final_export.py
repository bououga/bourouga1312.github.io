import numpy as np, soundfile as sf, pyloudnorm as pyln, subprocess, json
from scipy import signal
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
W='/tmp/claude-0/s/607509574589/scratchpad/work/'; D=W+'final/'; SR=44100
db=lambda g:10**(g/20); meter=pyln.Meter(SR)
tp=lambda x:20*np.log10(np.abs(signal.resample_poly(x,4,1,axis=0)).max())
y=sf.read(W+'master_v7.wav')[0]
print("v7 (palier 1) : LUFS %.2f  TP %.2f dBTP"%(meter.integrated_loudness(y),tp(y)))
rng=np.random.RandomState(7); q=2**-23; d=(rng.rand(*y.shape)-rng.rand(*y.shape))*q
y24=np.clip(np.round((y+d)/q)*q,-1+q,1-q); sf.write(D+'Desert-de-glace_v7_24bit.wav',y24,SR,subtype='PCM_24')
chk=sf.read(D+'Desert-de-glace_v7_24bit.wav')[0]; print("WAV relu : LUFS %.2f TP %.2f"%(meter.integrated_loudness(chk),tp(chk)))
g=0.0
for it in range(4):
    sf.write(W+'cd_in.wav',(y*db(g)).astype(np.float32),SR,subtype='FLOAT')
    subprocess.run(['ffmpeg','-v','error','-y','-i',W+'cd_in.wav','-c:a','libmp3lame','-b:a','320k','-id3v2_version','3',D+'Desert-de-glace_v7_320.mp3'],check=True)
    subprocess.run(['ffmpeg','-v','error','-y','-i',D+'Desert-de-glace_v7_320.mp3','-ar',str(SR),'-c:a','pcm_f32le',W+'cd_dec.wav'],check=True)
    z=sf.read(W+'cd_dec.wav')[0]; t=tp(z); print(f"MP3 320 k (gain {g:+.2f}) : LUFS {meter.integrated_loudness(z):.2f} TP {t:.2f}")
    if t<=-1.0: break
    g-=(t+1.05)
# extrait : 14 s où la voix chante en continu et où le grave est le plus présent (dans la version actuelle)
v=sf.read(W+'voice_v5.wav')[0].mean(1); C=sf.read(W+'master_v6.wav')[0]
bp=lambda x,lo,hi: signal.sosfiltfilt(signal.butter(4,[lo,hi],'bp',fs=SR,output='sos'),x)
vb=bp(v,200,4000); cb=bp(C.mean(1),25,120); n=len(vb)//SR
ev=np.array([10*np.log10((vb[k*SR:(k+1)*SR]**2).mean()+1e-14) for k in range(n)]); eb=np.array([10*np.log10((cb[k*SR:(k+1)*SR]**2).mean()+1e-14) for k in range(n)])
act=ev>ev.max()-25
best=max(range(0,n-14),key=lambda i: eb[i:i+14].mean() if act[i:i+14].mean()>0.9 else -999)
print("extrait : %d s -> %d s"%(best,best+14))
def cut(x):
    s=x[best*SR:(best+14)*SR].copy(); f=int(0.05*SR); s[:f]*=np.linspace(0,1,f)[:,None]; s[-f:]*=np.linspace(1,0,f)[:,None]; return s
for nm,t in [('palier0_v6','v6'),('palier1_v7','v7'),('palier2','p2'),('palier3','p3')]:
    x=sf.read(W+f'master_{t}.wav')[0]; sf.write(W+'cd_in.wav',cut(x).astype(np.float32),SR,subtype='FLOAT')
    subprocess.run(['ffmpeg','-v','error','-y','-i',W+'cd_in.wav','-c:a','libmp3lame','-b:a','320k',D+f'{nm}_extrait-{best}s-{best+14}s.mp3'],check=True)
json.dump(dict(debut=best,fin=best+14),open(D+'extrait.json','w'))
# graphique : rapport grave/médiums quand la voix chante et quand l'instru est seul
# valeurs mesurées par mesure_paliers.py (rapport grave 25-120 Hz sur médiums 300-3000 Hz)
lab=['palier 0\n(v6)','palier 1\n(v7)','palier 2','palier 3']; va=[2.53,1.80,1.08,0.39]; io=[4.57,4.50,4.44,4.38]
fig,ax=plt.subplots(figsize=(8,4.2),dpi=140); xx=np.arange(4)
ax.bar(xx-0.2,va,0.38,color='#1f6f8b',label='pendant que la voix chante'); ax.bar(xx+0.2,io,0.38,color='#b9b9b9',label='instru seul')
for i,(a,b) in enumerate(zip(va,io)): ax.text(i-0.2,a+0.08,f"{a:+.1f}",ha='center',fontsize=9); ax.text(i+0.2,b+0.08,f"{b:+.1f}",ha='center',fontsize=9)
ax.set_xticks(xx); ax.set_xticklabels(lab); ax.set_ylabel('Grave 25-120 Hz moins médiums 0,3-3 kHz (dB)'); ax.set_title('Recul du grave sous la voix, par paliers')
ax.legend(frameon=False,loc='upper center',ncol=2); ax.grid(alpha=.25,axis='y'); ax.set_ylim(0,6.0); plt.tight_layout(); plt.savefig(D+'paliers_grave_voix.png')
