import numpy as np, soundfile as sf, pyloudnorm as pyln, json, sys
from scipy import signal
from scipy.ndimage import gaussian_filter1d, uniform_filter1d
from vocal import gr_curve, pth, active_level
W='/tmp/claude-0/s/607509574589/scratchpad/work/'; db=lambda g:10**(g/20)
FC=1000*2**(np.arange(-12,14)/3)          # 63 Hz .. 20 kHz, tiers d'octave

# ---------- 1. Restauration type SoundSoap : profil de bruit + Wiener + queue de réverb, avec dosage ----------
def restore(v,sr,amount=0.5,floor_db=-7.0,rt60=0.5,reverb_k=0.8):
    n,hop=2048,512
    f,t,ZL=signal.stft(v[:,0],sr,nperseg=n,noverlap=n-hop); _,_,ZR=signal.stft(v[:,1],sr,nperseg=n,noverlap=n-hop)
    M=(ZL+ZR)/2; P=np.abs(M)**2+1e-20; E=10*np.log10(P.sum(0)); act=E>E.max()-45
    Nn=uniform_filter1d(np.percentile(P[:,act],12,axis=1),9)             # profil de bruit appris sur les passages chantés
    G=np.ones_like(P); a=0.97; prev=np.ones(P.shape[0])*0.0; prevg=np.ones(P.shape[0])
    for k in range(P.shape[1]):
        gam=P[:,k]/Nn; xi=a*prev+(1-a)*np.maximum(gam-1,0); g=xi/(1+xi); prev=(g**2)*gam; G[:,k]=g
    # queue de réverb : puissance retardée de 60 ms, atténuée selon RT60
    D=5; decay=10**(-6*(D*hop/sr)/rt60); Ps=uniform_filter1d(P,3,axis=1)
    Pr=np.zeros_like(P); Pr[:,D:]=decay*Ps[:,:-D]
    Gd=np.sqrt(np.clip(1-reverb_k*Pr/Ps,0,1))
    Gt=np.clip(G*Gd,db(floor_db),1.0)
    Gt=gaussian_filter1d(gaussian_filter1d(Gt,1.6,axis=1),0.8,axis=0)    # lissage anti bruit musical
    Gt=1+amount*(Gt-1)                                                     # dosage : le reste fusionne avec la voix d'origine
    _,yL=signal.istft(ZL*Gt,sr,nperseg=n,noverlap=n-hop); _,yR=signal.istft(ZR*Gt,sr,nperseg=n,noverlap=n-hop)
    y=np.stack([yL,yR],1)[:len(v)]; y=np.pad(y,((0,len(v)-len(y)),(0,0)))
    return y, dict(red_db=float(np.mean(20*np.log10(Gt[:,act]))), bins3=float(np.mean(Gt[:,act]<db(-3))*100))

# ---------- 2. Filtre EQ phase minimale depuis une courbe en dB sur FC ----------
def eq_apply(x,sr,g):
    g=np.convolve(np.pad(g,1,mode='edge'),[0.25,0.5,0.25],'valid')
    fr=np.concatenate([[0],FC[FC<sr/2],[sr/2]]); gn=np.concatenate([[0],g[FC<sr/2],[0]])
    fir=signal.firwin2(8191,fr/(sr/2),db(gn)); fm=signal.minimum_phase(fir,method='homomorphic',n_fft=2**18,half=False)
    return signal.fftconvolve(x,fm[:,None],mode='full')[:len(x)]

# ---------- 3. Correction des défauts du micro d'ordi : 35 % de l'écart à la voix de référence, plafonné ----------
def correct(v,sr,strength=0.35,cap=2.5):
    d=np.array(json.load(open(W+'voc_diff.json'))); g=np.clip(strength*d,-cap,cap); g[FC<180]=0; g[FC>14000]=0
    return eq_apply(v,sr,g), g

# ---------- 4. Émulation TLM 103 dans l'EQ : plat jusqu'à ~5 kHz, large présence ~+4 dB, proximité, chute après 16 kHz ----------
TLM=dict(zip([63,80,100,125,160,200,250,315,400,500,630,800,1000,1250,1600,2000,2500,3150,4000,5000,6300,8000,10000,12500,16000,20000],
             [0.4,0.7,1.0,1.1,1.0,0.8,0.5,0.3,0.1,0,0,0,0,0,0,0,0,0.2,0.8,1.8,2.8,3.6,4.0,3.6,2.0,-1.5]))
def tlm103(v,sr,strength=0.6):
    g=np.array([TLM[int(round(c))] if int(round(c)) in TLM else np.interp(c,list(TLM),list(TLM.values())) for c in FC])*strength
    return eq_apply(v,sr,g), g

def deess(v,sr,max_gr=3.0):
    _,act=active_level(v,sr); sb=signal.sosfiltfilt(signal.butter(2,[5000,9500],'bp',fs=sr,output='sos'),v,axis=0); k=np.max(np.abs(sb),1)
    gd=np.minimum(gr_curve(k,sr,pth(k,sr,act,88),3.0,0.001,0.05),max_gr); return v+sb*(db(-gd)[:,None]-1)

def chain(v,sr,s=1.0):
    r,inf=restore(v,sr,amount=0.5*s); c,gc=correct(r,sr,strength=0.35*s); t,gt=tlm103(c,sr,strength=0.6*s); out=deess(t,sr,3.0*s)
    return dict(orig=v,rest=r,corr=c,final=out),inf,gc,gt
