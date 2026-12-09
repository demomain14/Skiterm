# Skiterm

A dependency-free skee-ball game for Linux terminals.

## Run

```bash
python3 skiball.py
```

Use the arrow keys to aim and adjust power, press **Space** to roll the ball,
and press **Q** to quit. Score points by landing in the numbered targets.

Skiterm requires a terminal at least **50 columns by 26 rows**. If the terminal
is smaller, the game hides itself and shows a resize message until it fits.

## Test

```bash
python3 -m unittest -v
```
