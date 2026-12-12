import os
import numpy as np, soundfile as sf, pyloudnorm as pyln, sys, json
from scipy import signal
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from spectral import stft_process
W='/tmp/claude-0/s/607509574589/scratchpad/work/'
db=lambda g:10**(g/20)
TARGET=-12.8; CEIL=-1.6; TAG=os.environ.get('TAG','v7')
FC=1000*2**(np.arange(-18,15)/3)  # 16 Hz .. 20 kHz

def ltas(x,sr):
    m=x.mean(1) if x.ndim>1 else x
    # gating : trames à moins de 20 dB du max (mesure sur le corps du morceau)
    n=8192; f,t,Z=signal.stft(m,sr,nperseg=n,noverlap=n//2); P=np.abs(Z)**2
    e=10*np.log10(P.sum(0)+1e-20); P=P[:,e>e.max()-20].mean(1)
    return np.array([10*np.log10(P[(f>=c/2**(1/6))&(f<c*2**(1/6))].sum()+1e-20) for c in FC])
def norm(L): s=(FC>=200)&(FC<=5000); return L-L[s].mean()

x,sr=sf.read(W+'pre_v7.wav'); r,_=sf.read(W+'ref.wav'); x=x.astype(np.float64)
R=norm(ltas(r,sr))
# cible grave « sûre pour écouteurs » : la référence est abaissée de BASS_OFFSET dB sous 100 Hz, fondu à 0 dB vers 250 Hz
BASS_OFFSET=float(os.environ.get('BASS_OFFSET','2.5')); GOV_MARGIN=float(os.environ.get('GOV_MARGIN','2.0')); DUCK_DB=float(os.environ.get('DUCK_DB','0.8'))
# palier de recul du grave sous la voix (v7 : palier 1 ; 0 redonne la v6)
SUBD=float(os.environ.get('SUBD','1.0'))
R=R-np.interp(np.log2(FC),[np.log2(100),np.log2(250)],[BASS_OFFSET,0.0],left=BASS_OFFSET,right=0.0)
extra=json.load(open(W+'eq_extra_'+TAG+'.json')) if len(sys.argv)>1 else [0]*len(FC)

# 1. DC + HPF 20 Hz
x=x-x.mean(0); x=signal.sosfiltfilt(signal.butter(2,20,'hp',fs=sr,output='sos'),x,axis=0)

# 2. Synthèse sub-harmonique (octave inférieure de la basse 45-110 Hz)
M=(x[:,0]+x[:,1])/2; Sd=(x[:,0]-x[:,1])/2
# les générateurs de grave sont alimentés par l'INSTRU SEUL : plus d'octave grave de la voix (effet voix doublée)
_ic=sf.read(W+'inst_clean.wav')[0]; _n=min(len(_ic),len(M))
Mi=np.zeros(len(M)); Mi[:_n]=_ic[:_n].mean(1); Mi=signal.sosfiltfilt(signal.butter(2,20,'hp',fs=sr,output='sos'),Mi-Mi.mean())
b=signal.sosfiltfilt(signal.butter(4,[45,110],'bp',fs=sr,output='sos'),Mi)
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
b2=signal.sosfiltfilt(signal.butter(4,[110,200],'bp',fs=sr,output='sos'),Mi)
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
lb=signal.sosfiltfilt(signal.butter(4,[40,120],'bp',fs=sr,output='sos'),Mi); a=np.max(abs(lb))+1e-9
h=np.tanh(3*lb/a)*a/3-lb; h=signal.sosfiltfilt(signal.butter(2,[120,500],'bp',fs=sr,output='sos'),h); M=M+1.2*h

# 6b. Contrôle dynamique du grave : (a) plafond de la balance grave/médiums, (b) recul du grave quand la voix chante
vs_,_=sf.read(W+'sep2/htdemucs/src/vocals.wav'); vm=vs_.mean(1)[:len(M)]; vm=np.pad(vm,(0,len(M)-len(vm)))
HOP=100; FS2=sr/HOP
def rms_db(y,win_s):
    w=int(win_s*sr); c=np.cumsum(np.concatenate([[0],y**2])); idx=np.arange(0,len(y)-w,HOP); return 10*np.log10((c[idx+w]-c[idx])/w+1e-14), idx+w//2
def follow(g,att,rel):
    a=np.exp(-1/(att*FS2)); r_=np.exp(-1/(rel*FS2)); out=np.zeros_like(g); c=0.0
    for i,v in enumerate(g):
        c=a*c+(1-a)*v if v>c else r_*c+(1-r_)*v; out[i]=c
    return out
bp=lambda y,lo,hi: signal.sosfiltfilt(signal.butter(2,[lo,hi],'bp',fs=sr,output='sos'),y)
bb=bp(M,25,120); mb=bp(M,300,3000); Lb,idx=rms_db(bb,0.3); Lm,_=rms_db(mb,0.3); ratio=Lb-Lm; valid=Lm>np.percentile(Lm,30)
base=np.median(ratio[valid]); cap=base+GOV_MARGIN; gr=np.where(valid,np.minimum(0.5*np.maximum(ratio-cap,0),4.0),0.0); gr=follow(gr,0.02,0.25)
M=M+(10**(-np.interp(np.arange(len(M)),idx,gr)/20)-1)*bb
print(f"gouverneur de grave : rapport grave/médiums médian {base:.1f} dB, plafond {cap:.1f} dB, GR moy {gr[valid].mean():.2f} dB, max {gr.max():.1f} dB, actif {np.mean(gr>0.3)*100:.0f} % du temps")
vb=bp(vm,200,4000); Lv,iv=rms_db(vb,0.1); act=np.clip((Lv-(Lv.max()-40))/15,0,1); dk=follow(DUCK_DB*act,0.015,0.18)
bb2=bp(M,60,250); M=M+(10**(-np.interp(np.arange(len(M)),iv,dk)/20)-1)*bb2
print(f"recul sous la voix : {DUCK_DB:.1f} dB max sur 60-250 Hz, moyen quand la voix chante {dk[act>0.5].mean():.2f} dB")

# 6c. Recul supplémentaire du grave pendant que la voix chante, par paliers (SUBD) :
#     1,2 dB par palier sur 25-60 Hz, 0,8 dB sur 60-120 Hz, 0,4 dB sur 120-250 Hz, piloté par la voix seule
if SUBD>0:
    dk2=follow(act,0.03,0.25); g2e=np.interp(np.arange(len(M)),iv,dk2)
    lpz=lambda y,f: signal.sosfiltfilt(signal.butter(2,f,'lp',fs=sr,output='sos'),y)
    l60=lpz(M,60); l120=lpz(M,120); l250=lpz(M,250)
    M=M+(10**(-SUBD*1.2*g2e/20)-1)*l60+(10**(-SUBD*0.8*g2e/20)-1)*(l120-l60)+(10**(-SUBD*0.4*g2e/20)-1)*(l250-l120)
    print(f"recul progressif : palier {SUBD:.1f} -> {SUBD*1.2:.1f} dB sur 25-60 Hz, {SUBD*0.8:.1f} dB sur 60-120 Hz, {SUBD*0.4:.1f} dB sur 120-250 Hz quand la voix chante (moyenne {dk2[act>0.5].mean()*SUBD:.2f})")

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
sf.write(W+'master_'+TAG+'.wav',y.astype(np.float32),sr,subtype='FLOAT')
Y=norm(ltas(y,sr)); res=R-Y; json.dump(list(res),open(W+'residual_'+TAG+'.json','w'))
s=(FC>=30)&(FC<=16000); print(f"LUFS {meter.integrated_loudness(y):.2f}; écart spectral RMS à la réf (30 Hz-16 kHz) : {np.sqrt(np.mean(res[s]**2)):.2f} dB (original : {np.sqrt(np.mean((R-norm(ltas(sf.read(W+'src.wav')[0],sr)))[s]**2)):.2f} dB)")
