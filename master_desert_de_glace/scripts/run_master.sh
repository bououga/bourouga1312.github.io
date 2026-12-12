#!/bin/bash
# usage: run_master.sh TAG BASS_OFFSET GOV_MARGIN DUCK_DB   (retenu : run_master.sh C 2.5 2.0 0.8)
cd /tmp/claude-0/s/607509574589/scratchpad/work
export TAG=$1 BASS_OFFSET=$2 GOV_MARGIN=$3 DUCK_DB=$4
rm -f eq_extra_$TAG.json
python3 final_master.py > log_$TAG.txt 2>&1
python3 - <<PY
import json,numpy as np
W='/tmp/claude-0/s/607509574589/scratchpad/work/'
FC=1000*2**(np.arange(-18,15)/3); r=np.array(json.load(open(W+'residual_$TAG.json')))
e=np.clip(0.5*r,-3,5); e[FC>2500]=np.minimum(e[FC>2500],4.5); e[(FC<28)|(FC>16000)]=0
json.dump(list(e),open(W+'eq_extra_$TAG.json','w'))
PY
python3 final_master.py x >> log_$TAG.txt 2>&1
echo FINI >> log_$TAG.txt
