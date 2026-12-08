#!/bin/bash
export BK=$1; shift; set -a; . /tmp/bk/$BK/env; set +a
export DPATH=/tmp/bk/$BK/tmpdata.json SUS='⊕|⊗(?:\([의피파기하]|[2-9]|[㉠-㉻@©®])'
cd /tmp/work; python3 dm.py "$@" 2>&1 | grep -v Warning
