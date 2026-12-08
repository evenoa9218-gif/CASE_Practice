#!/bin/bash
# r.sh BOOK cmd args ; per-book env in /tmp/bk/BOOK/env
export BK=$1; shift; set -a; . /tmp/bk/$BK/env; set +a; cd /tmp/work; python3 dm.py "$@" 2>&1 | grep -v Warning
