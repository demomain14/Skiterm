# Skiterm

A dependency-free skee-ball game for Linux terminals.

## Run

```bash
python3 skiball.py
```

Use the left and right arrow keys to choose one of the numbered targets, then
press **Space** to roll. The game randomly decides where the ball lands, so
your selected target is not guaranteed. A gutter hit earns 50 points. Press
**R** to reset the game or **Q** to quit.

Run it as a command from this directory:

```bash
./skiterm
```

Skiterm requires a terminal at least **50 columns by 26 rows**. If the terminal
is smaller, the game hides itself and shows a resize message until it fits.

## Test

```bash
python3 -m unittest -v
```
