#!/bin/bash
### BEGIN INIT INFO
# Provides:          portfolio-app
# Required-Start:    $network
# Required-Stop:     $network
# Default-Start:     2 3 4 5
# Default-Stop:      0 1 6
# Short-Description: Portfolio Tracker App
### END INIT INFO

cd /home/ubuntu/Portfolio
PIDFILE=/home/ubuntu/Portfolio/app.pid
LOGFILE=/home/ubuntu/Portfolio/app.log

start() {
    if [ -f "$PIDFILE" ] && kill -0 $(cat "$PIDFILE") 2>/dev/null; then
        echo "Already running (PID $(cat $PIDFILE))"
        return 1
    fi
    nohup python3 -m uvicorn main:app --host 127.0.0.1 --port 8100 > "$LOGFILE" 2>&1 &
    echo $! > "$PIDFILE"
    echo "Started (PID $!)"
}

stop() {
    if [ -f "$PIDFILE" ]; then
        kill $(cat "$PIDFILE") 2>/dev/null
        rm -f "$PIDFILE"
        echo "Stopped"
    fi
}

case "$1" in
    start) start ;;
    stop) stop ;;
    restart) stop; sleep 2; start ;;
    *) echo "Usage: $0 {start|stop|restart}" ;;
esac
