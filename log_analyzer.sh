#!/bin/bash
if [ -z "$!"]; then
	echo "Error: Pkease provide a log file to analyze."
	exit 1
fi

LOG_FILE=$1
grep " 40" $LOG_FILE | awk '{print $1}'| sort | uniq

