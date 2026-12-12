import numpy as np, soundfile as sf, pyloudnorm as pyln, sys, json
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from spectral import stft_process
from essai_voix import chain
W='/tmp/claude-0/s/607509574589/scratchpad/work/'
db=lambda g:10**(g/20)
TARGET=-12.5; CEIL=-1.0
FC=1000*2**(np.arange(-18,15)/3)  # 16 Hz .. 20 kHz

def ltas(x,sr):
    m=x.mean(1) if x.ndim>1 else x
    # gating : trames à moins de 20 dB du max (mesure sur le corps du morceau)
    n=8192; f,t,Z=signal.stft(m,sr,nperseg=n,noverlap=n//2); P=np.abs(Z)**2
    e=10*np.log10(P.sum(0)+1e-20); P=P[:,e>e.max()-20].mean(1)
    return np.array([10*np.log10(P[(f>=c/2**(1/6))&(f<c*2**(1/6))].sum()+1e-20) for c in FC])
def norm(L): s=(FC>=200)&(FC<=5000); return L-L[s].mean()

x,sr=sf.read(W+'src.wav'); r,_=sf.read(W+'ref.wav')
# --- v4 : traitement subtil de la voix (restauration, correction micro d'ordi, émulation TLM 103), puis chaîne v2 inchangée ---
vs,_=sf.read(W+'sep2/htdemucs/src/vocals.wav'); nn_=min(len(vs),len(x)); vs=vs[:nn_]; x=x[:nn_]
_st,_inf,_gc,_gt=chain(vs,sr,1.0); x=(x-vs)+_st['final']; print(f"voix traitée : restauration {_inf['red_db']:.2f} dB moy.")
R=norm(ltas(r,sr))
extra=json.load(open(W+'eq_extra4.json')) if len(sys.argv)>1 else [0]*len(FC)

# 1. DC + HPF 20 Hz
x=x-x.mean(0); x=signal.sosfiltfilt(signal.butter(2,20,'hp',fs=sr,output='sos'),x,axis=0)

# 2. Synthèse sub-harmonique (octave inférieure de la basse 45-110 Hz)
M=(x[:,0]+x[:,1])/2; Sd=(x[:,0]-x[:,1])/2
b=signal.sosfiltfilt(signal.butter(4,[45,110],'bp',fs=sr,output='sos'),M)
z=signal.hilbert(b); env=uniform_filter1d(np.abs(z),int(0.01*sr)); ph=np.unwrap(np.angle(z))
sub=env*np.cos(ph/2)
sub=signal.sosfiltfilt(signal.butter(4,[25,62],'bp',fs=sr,output='sos'),sub)
# niveau du sub : viser 60 % de l'écart de la référence sur 25-55 Hz
def band_db(L,lo,hi): s=(FC>=lo)&(FC<=hi); return 10*np.log10(np.sum(10**(L[s]/10)))
Lx=norm(ltas(np.stack([M,M],1),sr)); Ls=ltas(np.stack([sub,sub],1),sr)-(ltas(np.stack([M,M],1),sr)-Lx)
want=band_db(Lx,25,55)+0.8*(band_db(R,25,55)-band_db(Lx,25,55))
cur=10*np.log10(10**(band_db(Lx,25,55)/10)+1e-12)
gs=np.sqrt(max(10**(want/10)-10**(cur/10),0)/10**(band_db(Ls,25,55)/10))
M=M+gs*sub; print(f"sub : +{20*np.log10(gs+1e-9):.1f} dB de gain synth, 25-55 Hz {band_db(Lx,25,55):.1f} -> {want:.1f} dB (réf {band_db(R,25,55):.1f})")
# second générateur : octave inférieure de 110-200 Hz -> 55-100 Hz
b2=signal.sosfiltfilt(signal.butter(4,[110,200],'bp',fs=sr,output='sos'),M)
z2=signal.hilbert(b2); env2=uniform_filter1d(np.abs(z2),int(0.01*sr)); sub2=env2*np.cos(np.unwrap(np.angle(z2))/2)
sub2=signal.sosfiltfilt(signal.butter(4,[55,100],'bp',fs=sr,output='sos'),sub2)
off=ltas(np.stack([M,M],1),sr)-norm(ltas(np.stack([M,M],1),sr)); Lx2=norm(ltas(np.stack([M,M],1),sr)); Ls2=ltas(np.stack([sub2,sub2],1),sr)-off
w2=band_db(Lx2,55,100)+0.6*(band_db(R,55,100)-band_db(Lx2,55,100))
g2=np.sqrt(max(10**(w2/10)-10**(band_db(Lx2,55,100)/10),0)/10**(band_db(Ls2,55,100)/10))
M=M+g2*sub2; print(f"sub2 : 55-100 Hz {band_db(Lx2,55,100):.1f} -> {w2:.1f} dB (réf {band_db(R,55,100):.1f})")
x=np.stack([M+Sd,M-Sd],1)

# 3. EQ d'appariement à la référence (FIR phase minimale)
X=norm(ltas(x,sr)); d=R-X
g=np.clip(0.6*d,-5,5); g[FC<25]=0; g[FC>18000]=np.minimum(g[FC>18000],0)
g=g+np.array(extra)
g=np.convolve(np.pad(g,1,mode='edge'),[0.25,0.5,0.25],'valid')
fr=np.concatenate([[0],FC[FC<sr/2],[sr/2]]); gn=np.concatenate([[g[0]],g[FC<sr/2],[0]])
fir=signal.firwin2(16383,fr/(sr/2),db(gn)); firm=signal.minimum_phase(fir,method='homomorphic',n_fft=2**19,half=False)
x=signal.fftconvolve(x,firm[:,None],mode='full')[:len(x)]
print("EQ:",' '.join(f"{int(c)}:{v:+.1f}" for c,v in zip(FC,g) if abs(v)>0.5))

# 4. Suppression dynamique des résonances + correction par section (STFT)
x=stft_process(x,sr,ratio=0.5,cap=4.0,adapt_w=0.3,adapt_cap=1.5)

# 5. M/S : graves mono < 120 Hz
M=(x[:,0]+x[:,1])/2; Sd=(x[:,0]-x[:,1])/2
Sd=signal.sosfiltfilt(signal.butter(2,120,'hp',fs=sr,output='sos'),Sd)

# 6. Harmoniques de basse (audibilité petits HP)
lb=signal.sosfiltfilt(signal.butter(4,[40,120],'bp',fs=sr,output='sos'),M); a=np.max(abs(lb))+1e-9
h=np.tanh(3*lb/a)*a/3-lb; h=signal.sosfiltfilt(signal.butter(2,[120,500],'bp',fs=sr,output='sos'),h); M=M+1.2*h

# 7. Multibande (LR4 120 Hz / 4 kHz) : plus dense, comme la référence
def lr4(y,f0,k): s=signal.butter(2,f0,k,fs=sr,output='sos'); return signal.sosfilt(s,signal.sosfilt(s,y))
def gr_curve(key,thr,ratio,att,rel,knee=6):
    a1=np.exp(-1/(att*sr)); r1=np.exp(-1/(rel*sr))
    env=np.sqrt(np.maximum(signal.lfilter([1-r1],[1,-r1],key**2),1e-12)); o=20*np.log10(env)-thr
    gr=np.where(o<=-knee/2,0,np.where(o>=knee/2,o*(1-1/ratio),(1-1/ratio)*(o+knee/2)**2/(2*knee)))
    return signal.lfilter([1-a1],[1,-a1],gr)
def pth(y,p): e=np.sqrt(np.maximum(uniform_filter1d(y**2,int(0.05*sr)),0)); return 20*np.log10(np.percentile(e,p)+1e-12)
def split(y): lo=lr4(y,120,'low'); hi=lr4(y,4000,'high'); return [lo,y-lo-hi,hi]
Mb=split(M); Sb=split(Sd)
for i,(nm,ratio,att,rel,p) in enumerate([("low",2.2,0.030,0.15,82),('mid',2.0,0.015,0.15,70),('high',2.0,0.004,0.08,80)]):
    key=np.abs(Mb[i])+np.abs(Sb[i]); gr=gr_curve(key,pth(Mb[i]+Sb[i],p),ratio,att,rel); Mb[i]*=db(-gr); Sb[i]*=db(-gr)
    print(f"MB {nm}: GR moy {gr.mean():.2f} max {gr.max():.1f}")
M=sum(Mb); Sd=sum(Sb); x=np.stack([M+Sd,M-Sd],1)

# 8. Parallèle + glue
key=np.max(np.abs(x),1); gp=db(-gr_curve(key,pth(key,40),6,0.002,0.08)); x=x+0.2*x*gp[:,None]
key=np.max(np.abs(x),1); gr=gr_curve(key,pth(key,85),2.0,0.030,0.25,8); x*=db(-gr)[:,None]; print(f"glue GR max {gr.max():.1f}")

# 9. Limiteur true peak + cible loudness
meter=pyln.Meter(sr)
def limit(y,ceil):
    up=signal.resample_poly(y,4,1,axis=0); pk=np.max(np.abs(up),1); pk=np.max(pk[:len(y)*4].reshape(-1,4),1)
    need=np.minimum(1,db(ceil)/np.maximum(pk,1e-9)); la=int(0.0015*sr); gm=minimum_filter1d(need,2*la+1)
    rr=np.exp(-1/(0.06*sr)); out=np.empty_like(gm); c=1.0
    for i in range(len(gm)):
        t=gm[i]; c=t if t<c else t+(c-t)*rr; out[i]=c
    return y*np.minimum(uniform_filter1d(out,2*la+1),gm)[:,None]
gain=TARGET-meter.integrated_loudness(x)
for _ in range(4):
    y=limit(x*db(gain),CEIL-0.15); gain+=TARGET-meter.integrated_loudness(y)
tp=20*np.log10(np.max(np.abs(signal.resample_poly(y,4,1,axis=0))))
if tp>CEIL: y*=db(CEIL-tp-0.02)
fi=int(0.005*sr); y[:fi]*=np.linspace(0,1,fi)[:,None]; fo=int(0.5*sr); y[-fo:]*=np.linspace(1,0,fo)[:,None]**2
sf.write(W+'master_v4.wav',y.astype(np.float32),sr,subtype='FLOAT')
Y=norm(ltas(y,sr)); res=R-Y; json.dump(list(res),open(W+'residual4.json','w'))
s=(FC>=30)&(FC<=16000); print(f"LUFS {meter.integrated_loudness(y):.2f}; écart spectral RMS à la réf (30 Hz-16 kHz) : {np.sqrt(np.mean(res[s]**2)):.2f} dB (original : {np.sqrt(np.mean((R-norm(ltas(sf.read(W+'src.wav')[0],sr)))[s]**2)):.2f} dB)")
