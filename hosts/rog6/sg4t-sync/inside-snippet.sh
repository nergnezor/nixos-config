if test -x "$HOME/sg4t-sync/py/bin/python3" && test -r "$HOME/sg4t-sync/daily_photos.py" && ! running "$HOME/sg4t-sync/daily" daily_photos.py
then
 (cd "$HOME/sg4t-sync" && exec ./py/bin/python3 -u daily_photos.py) </dev/null >>"$HOME/sg4t-sync/daily.log" 2>&1 &
fi
