import numpy as np, soundfile as sf, pyloudnorm as pyln, sys, json
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from spectral import stft_process
W='/tmp/claude-0/s/607509574589/scratchpad/work/'
db=lambda g:10**(g/20)
TARGET=-12.5; CEIL=-1.0
FC=1000*2**(np.arange(-18,15)/3)  # 16 Hz .. 20 kHz

def ltas(x,sr):
    m=x.mean(1) if x.ndim>1 else x
    # gating : trames à moins de 20 dB du max (mesure sur le corps du morceau)
    n=int(2**round(np.log2(8192*sr/44100))); f,t,Z=signal.stft(m,sr,nperseg=n,noverlap=n//2); P=np.abs(Z)**2
    e=10*np.log10(P.sum(0)+1e-20); P=P[:,e>e.max()-20].mean(1)
    return np.array([10*np.log10(P[(f>=c/2**(1/6))&(f<c*2**(1/6))].sum()+1e-20) for c in FC])
def norm(L): s=(FC>=200)&(FC<=5000); return L-L[s].mean()

x,sr=sf.read(W+'src.wav'); r,_=sf.read(W+'ref.wav')
VR_REF=json.load(open(W+'vr_ref.json')) if __import__('os').path.exists(W+'vr_ref.json') else None
R=norm(ltas(r,sr))
extra=json.load(open(W+'eq_extra3.json')) if len(sys.argv)>1 else [0]*len(FC)

# 1. DC + HPF 20 Hz
x=x-x.mean(0); x=signal.sosfiltfilt(signal.butter(2,20,'hp',fs=sr,output='sos'),x,axis=0)

# 2. Générateurs d'octave inférieure + traitement voix
from vocal import vocal_chain, active_level
def band_db(L,lo,hi): s=(FC>=lo)&(FC<=hi); return 10*np.log10(np.sum(10**(L[s]/10)))
def octave_down(y,src_band,out_band,env_ms=10):
    b=signal.sosfiltfilt(signal.butter(4,src_band,'bp',fs=sr,output='sos'),y)
    z=signal.hilbert(b); env=uniform_filter1d(np.abs(z),int(env_ms*1e-3*sr))
    o=env*np.cos(np.unwrap(np.angle(z))/2)
    return signal.sosfiltfilt(signal.butter(4,out_band,'bp',fs=sr,output='sos'),o)
def add_gen(M,src_band,out_band,strength,name):
    g=octave_down(M,src_band,out_band); off=ltas(np.stack([M,M],1),sr)-norm(ltas(np.stack([M,M],1),sr))
    Lx=norm(ltas(np.stack([M,M],1),sr)); Lg=ltas(np.stack([g,g],1),sr)-off
    lo,hi=out_band; want=band_db(Lx,lo,hi)+strength*(band_db(R,lo,hi)-band_db(Lx,lo,hi))
    k=np.sqrt(max(10**(want/10)-10**(band_db(Lx,lo,hi)/10),0)/10**(band_db(Lg,lo,hi)/10))
    print(f"{name} : {lo}-{hi} Hz {band_db(Lx,lo,hi):.1f} -> {want:.1f} dB (réf {band_db(R,lo,hi):.1f})")
    return M+k*g
VOC=W+'sep2/htdemucs/src/vocals.wav'
v,_=sf.read(VOC); v=v[:len(x)]; v=np.pad(v,((0,len(x)-len(v)),(0,0)))
inst=x-v
# voix : chaîne + doublure à l'octave inférieure (poids)
vp=vocal_chain(v,sr)
vm=vp.mean(1); dbl=octave_down(vm,(140,900),(70,450),env_ms=15)
dbl*=np.sqrt(np.mean(vm**2)/(np.mean(dbl**2)+1e-14))*10**(-13/20)
vp=vp+dbl[:,None]
# niveau voix/instru calé sur la référence
lv,_=active_level(vp,sr); li=20*np.log10(np.sqrt(np.mean(inst.mean(1)**2)))
# niveau : ratio voix/instru dans 250 Hz-6 kHz calé sur l'original (+1 dB), déjà au-dessus de la référence
def bratio(vv,ii):
    sos=signal.butter(4,[250,6000],'bp',fs=sr,output='sos'); a=signal.sosfiltfilt(sos,vv.mean(1)); b=signal.sosfiltfilt(sos,ii.mean(1))
    _,act=active_level(vv,sr); return 10*np.log10(np.mean(a[act]**2)/np.mean(b[act]**2))
r0=bratio(v,inst); r1=bratio(vp,inst); vp*=db(r0+1.0-r1); print(f"voix/instru (bande voix) : original {r0:+.1f}, traité {r1:+.1f} -> {r0+1.0:+.1f} dB")
x=inst+vp
M=(x[:,0]+x[:,1])/2; Sd=(x[:,0]-x[:,1])/2
M=add_gen(M,(45,110),(25,55),1.0,"sub1")
M=add_gen(M,(110,200),(55,100),1.0,"sub2")
M=add_gen(M,(200,400),(100,200),0.6,"corps")
x=np.stack([M+Sd,M-Sd],1)

# 2b. Générateurs d'octave supérieure (médiums, aigus, air) : par canal, stéréo conservée
def octave_up(y,src_band,out_band):
    b=signal.sosfiltfilt(signal.butter(4,src_band,'bp',fs=sr,output='sos'),y,axis=0)
    o=np.abs(b); o=o-uniform_filter1d(o,int(0.005*sr),axis=0)          # redressement : 2e harmonique, sans DC
    hi=min(out_band[1],sr/2*0.98)
    return signal.sosfiltfilt(signal.butter(4,(out_band[0],hi),'bp',fs=sr,output='sos'),o,axis=0)
def add_up(x,src_band,out_band,strength,name,want_abs=None):
    g=octave_up(x,src_band,out_band); lo,hi=out_band
    raw=ltas(x,sr); off=raw-norm(raw); Lx=norm(raw); Lg=ltas(g,sr)-off
    cur=band_db(Lx,lo,hi); tgt=want_abs if want_abs is not None else band_db(R,lo,hi)
    want=cur+strength*(tgt-cur)
    k=np.sqrt(max(10**(want/10)-10**(cur/10),0)/10**(band_db(Lg,lo,hi)/10))
    print(f"{name} : {lo}-{hi} Hz {cur:.1f} -> {want:.1f} dB (cible {tgt:.1f})")
    return x+k*g
x=add_up(x,(1200,3000),(2500,6000),0.7,"présence")
x=add_up(x,(3500,8000),(7000,14000),0.7,"aigus")
# air : la source MP3 est coupée vers 16-19 kHz ; cible = prolongement de la pente 8-14 kHz
L0=norm(ltas(x,sr)); s_=(FC>=8000)&(FC<=14000); p=np.polyfit(np.log2(FC[s_]),L0[s_],1)
air_t=band_db(np.polyval(p,np.log2(FC)),16000,20000)
x=add_up(x,(8000,11000),(16000,20000),0.8,"air",want_abs=air_t)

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

# 8b. Haute résolution : 96 kHz + bande ultrasonore 20-40 kHz (octave supérieure de 10-20 kHz)
SR_OUT=96000
x=signal.resample_poly(x,320,147,axis=0); sr=SR_OUT
def spec_band(y,lo,hi):
    f,P=signal.welch(y.mean(1),sr,nperseg=16384); i=(f>=lo)&(f<hi); return f[i],P[i]
f1,P1=spec_band(x,8000,18000); p=np.polyfit(np.log2(f1),10*np.log10(P1+1e-30),1)   # pente des aigus
b=signal.sosfiltfilt(signal.butter(6,[10000,20000],'bp',fs=sr,output='sos'),x,axis=0)
u=np.abs(b); u=u-uniform_filter1d(u,int(0.002*sr),axis=0)
u=signal.sosfiltfilt(signal.butter(6,[19000,40000],'bp',fs=sr,output='sos'),u,axis=0)
fu,Pu=spec_band(u,19500,40000)
f0,P0=spec_band(x,16000,20000); ref0=10*np.log10(np.mean(P0)); want=np.mean(ref0-6.0*np.log2(fu/18000)); have=10*np.log10(np.mean(Pu)+1e-30)
ku=db(want-have-1.0); x=x+ku*u                         # prolonge la pente naturelle, 1 dB en dessous
fq,Pq=spec_band(x,20500,40000); print(f"ultrasons 20-40 kHz : niveau densité {10*np.log10(np.mean(Pq)):.1f} dB (pente visée {want:.1f})")

# 8c. Lissage de la dernière octave (bosse 17-19 kHz, creux 20 kHz) + passe-bas 40 kHz
fw,Pw=signal.welch(x.mean(1),sr,nperseg=16384); Pdb=10*np.log10(Pw+1e-30)
pts=12000*2**(np.arange(0,23)/6); pts=pts[pts<44000]
meas=np.array([Pdb[(fw>=c/2**(1/12))&(fw<c*2**(1/12))].mean() for c in pts])
base=meas[pts<=14500].mean()
tgt=np.where(pts<15000,meas,base-6.0*np.log2(np.maximum(pts,15000)/13500))
corr=np.clip(tgt-meas,-10,8); corr[pts<15000]=0
corr=np.convolve(np.pad(corr,1,mode='edge'),[0.25,0.5,0.25],'valid')
fr=np.concatenate([[0],[11000],pts,[sr/2]]); gn=np.concatenate([[0],[0],corr,[corr[-1]]])
fir=signal.firwin2(4095,fr/(sr/2),db(gn)); fm=signal.minimum_phase(fir,method='homomorphic',n_fft=2**17,half=False)
x=signal.fftconvolve(x,fm[:,None],mode='full')[:len(x)]
x=signal.sosfiltfilt(signal.butter(4,40000,'lp',fs=sr,output='sos'),x,axis=0)
print("lissage haut :",' '.join(f"{int(c/1000)}k:{v:+.1f}" for c,v in zip(pts,corr) if abs(v)>0.5))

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
sf.write(W+'master_v3.wav',y.astype(np.float32),sr,subtype='FLOAT')
Y=norm(ltas(y,sr)); res=R-Y; json.dump(list(res),open(W+'residual3.json','w'))
s=(FC>=30)&(FC<=16000); print(f"LUFS {meter.integrated_loudness(y):.2f}; écart spectral RMS à la réf (30 Hz-16 kHz) : {np.sqrt(np.mean(res[s]**2)):.2f} dB (original : {np.sqrt(np.mean((R-norm(ltas(sf.read(W+'src.wav')[0],44100)))[s]**2)):.2f} dB)")
