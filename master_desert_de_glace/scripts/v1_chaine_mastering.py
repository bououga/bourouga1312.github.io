import numpy as np, soundfile as sf, pyloudnorm as pyln, sys
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d
W='/tmp/claude-0/s/607509574589/scratchpad/work/'
x,sr=sf.read(W+'src.wav'); x=x.astype(np.float64)
TARGET_LUFS=float(sys.argv[1]) if len(sys.argv)>1 else -11.5
CEIL_DBTP=-1.0
db=lambda g:10**(g/20)

# 1. DC + subsonic HPF (Butterworth 4e ordre, 28 Hz)
x=x-x.mean(0)
x=signal.sosfiltfilt(signal.butter(2,28,'hp',fs=sr,output='sos'),x,axis=0)

# 2. EQ correctif de balance tonale (adaptation LTAS -> cible, FIR phase minimale)
fc,cur,tgt=np.load(W+'ltas_src.npy')
d=tgt-cur
d[(fc<45)|(fc>18000)]=0
g=np.clip(0.7*d,-3.5,5.0)
g=np.convolve(np.pad(g,1,mode='edge'),[0.25,0.5,0.25],'valid')  # lissage inter-bandes
freqs=np.concatenate([[0],fc[(fc<sr/2)],[sr/2]]); gains=np.concatenate([[0],g[fc<sr/2],[0]])
freqs[1]=max(freqs[1],1)
N=8191
fir=signal.firwin2(N,freqs/(sr/2),db(gains))
firm=signal.minimum_phase(fir,method='homomorphic',n_fft=2**18)  # pas de pré-écho
x=signal.fftconvolve(x,firm[:,None],mode='full')[:len(x)]
print("EQ (dB):",{int(f):round(v,1) for f,v in zip(fc,g) if abs(v)>0.3})

# 3. Suppression de résonances étroites (pics > 4 dB au-dessus du spectre lissé, 150 Hz-8 kHz)
m=x.mean(1); f,P=signal.welch(m,sr,nperseg=32768); Pd=10*np.log10(P+1e-20)
lf=np.log2(np.maximum(f,1)); sm=np.array([Pd[(lf>l-1/6)&(lf<l+1/6)].mean() for l in lf])
ex=Pd-sm; pk,_=signal.find_peaks(ex,height=4.0,distance=20)
pk=[p for p in pk if 150<f[p]<8000]
pk=[]  # pics tonals = notes du morceau, on ne coupe pas
for p in pk:
    cut=-min(0.5*ex[p],3.0); b,a=signal.iirpeak(f[p],8,fs=sr)  # bande étroite Q=8
    # peaking EQ (RBJ)
    A=db(cut/2); w0=2*np.pi*f[p]/sr; al=np.sin(w0)/(2*8)
    b=np.array([1+al*A,-2*np.cos(w0),1-al*A]); a=np.array([1+al/A,-2*np.cos(w0),1-al/A])
    x=signal.lfilter(b/a[0],a/a[0],x,axis=0)
    print(f"résonance {f[p]:.0f} Hz +{ex[p]:.1f} dB -> {cut:.1f} dB")

# 4. Traitement M/S : graves mono < 140 Hz, léger lift des côtés en haut
M=(x[:,0]+x[:,1])/2; Sd=(x[:,0]-x[:,1])/2
Sd=signal.sosfiltfilt(signal.butter(2,140,'hp',fs=sr,output='sos'),Sd)
def shelf(y,f0,gain,hi=True,Q=0.707):
    A=db(gain/2); w0=2*np.pi*f0/sr; al=np.sin(w0)/(2*Q); c=np.cos(w0); s=2*np.sqrt(A)*al
    if hi: b=[A*((A+1)+(A-1)*c+s),-2*A*((A-1)+(A+1)*c),A*((A+1)+(A-1)*c-s)]; a=[(A+1)-(A-1)*c+s,2*((A-1)-(A+1)*c),(A+1)-(A-1)*c-s]
    else: b=[A*((A+1)-(A-1)*c+s),2*A*((A-1)-(A+1)*c),A*((A+1)-(A-1)*c-s)]; a=[(A+1)+(A-1)*c+s,-2*((A-1)+(A+1)*c),(A+1)+(A-1)*c-s]
    b=np.array(b)/a[0]; a=np.array(a)/a[0]; return signal.lfilter(b,a,y)
Sd=shelf(Sd,5000,+1.2)

# 5. Basses psychoacoustiques : harmoniques paires/impaires de la bande 40-120 Hz (fondamentale manquante)
lp=signal.butter(4,[40,120],'bp',fs=sr,output='sos'); lb=signal.sosfiltfilt(lp,M)
k=3.0; h=np.tanh(k*lb/ (np.max(abs(lb))+1e-9))*(np.max(abs(lb))/k) - lb  # seulement la partie harmonique
h=signal.sosfiltfilt(signal.butter(2,[120,500],'bp',fs=sr,output='sos'),h)
M=M+1.6*h

# 6. Compression multibande douce (Linkwitz-Riley 4e ordre, 150 Hz / 4 kHz) sur M
def lr4(y,fc_,kind): s=signal.butter(2,fc_,kind,fs=sr,output='sos'); return signal.sosfilt(s,signal.sosfilt(s,y))
def comp(y,thr,ratio,att,rel,knee=6.0,key=None):
    key=y if key is None else key
    e=np.abs(key); a1=np.exp(-1/(att*sr)); r1=np.exp(-1/(rel*sr))
    # détecteur RMS-ish lissé (attaque/relâchement)
    env=signal.lfilter([1-r1],[1,-r1],e**2); env=np.sqrt(np.maximum(env,1e-12))
    lv=20*np.log10(env+1e-12); over=lv-thr
    gr=np.where(over<=-knee/2,0,np.where(over>=knee/2,over*(1-1/ratio),(1-1/ratio)*(over+knee/2)**2/(2*knee)))
    gr=signal.lfilter([1-a1],[1,-a1],gr)  # lissage du gain
    return y*db(-gr), gr
def bands(y):
    lo=lr4(y,150,'low'); hi=lr4(y,4000,'high'); mid=y-lo-hi; return lo,mid,hi
Ml,Mm,Mh=bands(M); Sl,Sm,Sh=bands(Sd)
def thr_for(y,pct): 
    e=np.sqrt(np.maximum(uniform_filter1d(y**2,int(0.05*sr)),0)); return 20*np.log10(np.percentile(e,pct)+1e-12)
for name,(ym,ys,ratio,att,rel,pct) in {'low':(Ml,Sl,2.2,0.030,0.25,80),'mid':(Mm,Sm,1.6,0.020,0.20,85),'high':(Mh,Sh,1.8,0.005,0.10,88)}.items():
    th=thr_for(ym+ys,pct); key=np.abs(ym)+np.abs(ys)
    _,gr=comp(ym,th,ratio,att,rel,key=key); gg=db(-gr)
    ym*=gg; ys*=gg
    print(f"MB {name}: seuil {th:.1f} dBFS, GR moy {gr.mean():.2f} max {gr.max():.1f} dB")
M=Ml+Mm+Mh; Sd=Sl+Sm+Sh
x=np.stack([M+Sd,M-Sd],1)

# 7. Compression parallèle (détail des passages calmes) + glue bus
key=np.max(np.abs(x),1)
crushed,_=comp(x[:,0]*0+key,thr_for(key,40),6,0.002,0.08)
gpar=crushed/(key+1e-12)
x=x+0.18*(x*gpar[:,None])
key=np.max(np.abs(x),1); _,gr=comp(key,thr_for(key,92),1.5,0.030,0.30,knee=8)
x=x*db(-gr)[:,None]; print(f"glue: GR max {gr.max():.1f} dB")

# 8. Gain vers la cible + limiteur true-peak (lookahead 1,5 ms, suréchantillonné x4)
meter=pyln.Meter(sr)
def limit(y,ceil):
    os=4; up=signal.resample_poly(y,os,1,axis=0); pkv=np.max(np.abs(up),1)
    pkv=np.max(pkv.reshape(-1,os),1)[:len(y)]
    need=np.minimum(1.0,db(ceil)/np.maximum(pkv,1e-9))
    la=int(0.0015*sr)
    gmin=minimum_filter1d(need,2*la+1,origin=0)
    # relâchement exponentiel (programme-dépendant simple)
    r=np.exp(-1/(0.060*sr)); out=np.empty_like(gmin); gcur=1.0
    for i in range(len(gmin)):
        t=gmin[i]; gcur = t if t<gcur else t+(gcur-t)*r; out[i]=gcur
    out=uniform_filter1d(out,2*la+1)
    out=np.minimum(out,gmin*1.0+ (out-gmin)*0)  # garantit gain <= besoin
    return y*out[:,None]
pre=x.copy(); gain=TARGET_LUFS-meter.integrated_loudness(pre)
for it in range(4):
    y=limit(pre*db(gain),CEIL_DBTP-0.15)
    L=meter.integrated_loudness(y); gain+=TARGET_LUFS-L
y=np.clip(y,-1,1)
# contrôle true peak final, correction fine si besoin
tp=20*np.log10(np.max(np.abs(signal.resample_poly(y,4,1,axis=0))))
if tp>CEIL_DBTP: y*=db(CEIL_DBTP-tp-0.02)
# fondus propres
fi=int(0.005*sr); y[:fi]*=np.linspace(0,1,fi)[:,None]
fo=int(0.5*sr); y[-fo:]*=np.linspace(1,0,fo)[:,None]**2
sf.write(W+'master_f32.wav',y.astype(np.float32),sr,subtype='FLOAT')
print("final LUFS",round(meter.integrated_loudness(y),2))
