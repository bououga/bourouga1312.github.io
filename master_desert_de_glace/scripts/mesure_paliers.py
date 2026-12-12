import numpy as np, soundfile as sf, pyloudnorm as pyln, sys, subprocess
from scipy import signal
W='/tmp/claude-0/s/607509574589/scratchpad/work/'; SR=44100
tags=sys.argv[1:]; base='v6'
bp=lambda y,lo,hi: signal.sosfiltfilt(signal.butter(4,[lo,hi],'bp',fs=SR,output='sos'),y)
v=sf.read(W+'voice_v5.wav')[0].mean(1); vb=bp(v,200,4000); n=len(vb)//SR
ev=np.array([10*np.log10((vb[k*SR:(k+1)*SR]**2).mean()+1e-14) for k in range(n)]); act=np.where(ev>ev.max()-25)[0]; ina=np.where(ev<ev.max()-45)[0]
meter=pyln.Meter(SR)
FC=1000*2**(np.arange(-12,14)/3)
def band_levels(y,sel,bands):
    out=[]
    for lo,hi in bands:
        b=bp(y,lo,hi); out.append(10*np.log10(np.mean([(b[k*SR:(k+1)*SR]**2).mean() for k in sel])+1e-20))
    return np.array(out)
BANDS=[(25,60),(60,120),(120,250),(250,500),(500,2000),(2000,6000),(6000,16000)]
Y={t:sf.read(W+f'master_{t}.wav')[0] for t in [base]+tags}
ref=band_levels(Y[base].mean(1),act,BANDS); refi=band_levels(Y[base].mean(1),ina,BANDS)
print("=== Niveau par bande (dB) par rapport à la v6 ===")
print("                voix active                                     |  instru seul")
print("bandes (Hz)   "+"  ".join(f"{lo}-{hi}".rjust(8) for lo,hi in BANDS)+"  |  "+"  ".join(f"{lo}-{hi}".rjust(8) for lo,hi in BANDS[:3]))
for t in tags:
    y=Y[t].mean(1); a=band_levels(y,act,BANDS)-ref; b=band_levels(y,ina,BANDS[:3])-refi[:3]
    print(f"{t:6s}        "+"  ".join(f"{x:+8.2f}" for x in a)+"  |  "+"  ".join(f"{x:+8.2f}" for x in b))
print("\n=== Rapport grave(25-120 Hz)/médiums(300-3000 Hz) ===")
def load(y,sel):
    b=bp(y,25,120); m=bp(y,300,3000); return 10*np.log10(np.mean([(b[k*SR:(k+1)*SR]**2).mean() for k in sel])/np.mean([(m[k*SR:(k+1)*SR]**2).mean() for k in sel]))
for t in [base]+tags:
    y=Y[t].mean(1); print(f"  {t:4s}: voix active {load(y,act):+5.2f} dB | instru seul {load(y,ina):+5.2f} dB | LUFS {meter.integrated_loudness(Y[t]):.2f} | crête {20*np.log10(np.abs(Y[t]).max()):.2f} dBFS")
# proxy voix doublée (enveloppe voix vs enveloppe 40-100 Hz)
vs=sf.read(W+'sep2/htdemucs/src/vocals.wav')[0].mean(1)
def env(x,lo,hi,hop=2205):
    y=bp(x,lo,hi); k=len(y)//hop; return 20*np.log10(np.sqrt((y[:k*hop].reshape(k,hop)**2).mean(1)+1e-12))
e1=env(vs,200,4000); a1=e1>e1.max()-30
print("\n=== Proxy voix doublée (corrélation enveloppe voix / enveloppe 40-100 Hz ; instru naturel +0,057) ===")
for t in [base]+tags:
    m=Y[t].mean(1)[:len(vs)]; e2=env(m,40,100)[:len(e1)]; print(f"  {t:4s}: {np.corrcoef(e1[a1],e2[a1])[0,1]:+.3f}")
# limiteur final : GR du limiteur sur le signal pré-limiteur si disponible
print("\n=== Codecs (true peak après décodage, dBTP) ===")
def codec(x,args,ext):
    sf.write(W+'cd_in.wav',x.astype(np.float32),SR,subtype='FLOAT'); o=W+'cd_out.'+ext
    subprocess.run(['ffmpeg','-v','error','-y','-i',W+'cd_in.wav']+args+[o],check=True); subprocess.run(['ffmpeg','-v','error','-y','-i',o,'-ar',str(SR),'-c:a','pcm_f32le',W+'cd_dec.wav'],check=True)
    z,_=sf.read(W+'cd_dec.wav'); return 20*np.log10(np.max(np.abs(signal.resample_poly(z,4,1,axis=0)))),int(np.sum(np.abs(z)>=1.0))
codecs={'MP3 128k':(['-c:a','libmp3lame','-b:a','128k'],'mp3'),'AAC 128k':(['-c:a','aac','-b:a','128k'],'m4a'),'AAC 256k':(['-c:a','aac','-b:a','256k'],'m4a'),'Opus 96k':(['-c:a','libopus','-b:a','96k'],'opus')}
for t in [base]+tags: print(f"  {t:4s}: "+"  ".join(f"{cn} {tp:+.2f}/{ov}" for cn,(tp,ov) in {cn:codec(Y[t],*a) for cn,a in codecs.items()}.items()))
