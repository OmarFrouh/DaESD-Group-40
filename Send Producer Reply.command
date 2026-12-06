#!/bin/bash
cd "$(dirname "$0")" || exit 1

printf 'When Tasklist is waiting for the producer reply, enter the report reference from Register concern.\n'
while true; do
    printf 'Report reference (blank to cancel): '
    if ! IFS= read -r report || [[ ! "$report" =~ [^[:space:]] ]]; then
        exit 0
    fi
    if python3 -B brfn-system/start_demo.py "--reply=$report"; then
        sent=true
    else
        printf 'Request reference (only if several are waiting, otherwise press Return): '
        if ! IFS= read -r request; then
            exit 0
        fi
        sent=false
        if [[ "$request" =~ [^[:space:]] ]] &&
           python3 -B brfn-system/start_demo.py "--reply=$report" "--request-id=$request"; then
            sent=true
        fi
    fi
    if [[ "$sent" == true ]]; then
        printf '\nReturn to Tasklist and open Assess findings and customer impact.\n'
        if [ -t 0 ]; then
            printf 'Press Return to close this window. '
            read -r _
        fi
        exit 0
    fi
    printf '\nCheck the message above and try again, or leave the report reference blank to close.\n'
done
