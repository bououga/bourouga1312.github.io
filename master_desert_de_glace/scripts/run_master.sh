#!/bin/bash
# v6 : run_master.sh C 2.5 2.0 0.8 0        (boucle fermée complète : passe 0, calcul de l'EQ, passe 1)
# v7 : run_master.sh v7 2.5 2.0 0.8 1 v6    (palier 1, EQ figé sur celle de la v6 pour que la boucle n'annule pas le recul)
cd /tmp/claude-0/s/607509574589/scratchpad/work
export TAG=$1 BASS_OFFSET=$2 GOV_MARGIN=$3 DUCK_DB=$4 SUBD=${5:-0}
if [ -n "$6" ]; then
  cp eq_extra_$6.json eq_extra_$TAG.json
else
  rm -f eq_extra_$TAG.json
  python3 final_master.py > log_$TAG.txt 2>&1
  python3 - <<PY
import json,numpy as np
W='/tmp/claude-0/s/607509574589/scratchpad/work/'
FC=1000*2**(np.arange(-18,15)/3); r=np.array(json.load(open(W+'residual_$TAG.json')))
e=np.clip(0.5*r,-3,5); e[FC>2500]=np.minimum(e[FC>2500],4.5); e[(FC<28)|(FC>16000)]=0
json.dump(list(e),open(W+'eq_extra_$TAG.json','w'))
PY
fi
python3 final_master.py x >> log_$TAG.txt 2>&1
echo FINI >> log_$TAG.txt
