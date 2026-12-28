# The ten networks

| Network | Left out | Cameras | Recordings | Rounds | Minutes | Right in training | First guess / first five on the people left out, in % |
|---|---|---|---|---|---|---|---|
| `a1` | 205, 206, dictionary clips | front | 3,940 | 40 | 35 | 96.8% | 205: 86.2 / 97.6, 206: 82.7 / 94.9, dictionary clips: 83.9 / 93.9 |
| `b1` | 101, 253 | front | 4,310 | 40 | 18 | 95.8% | 101: 92.5 / 98.0, 253: 85.5 / 96.1 |
| `c1` | 151, 255 | front | 4,310 | 40 | 20 | 96.7% | 151: 82.1 / 94.9, 255: 90.7 / 98.4 |
| `d1` | 203 | front | 5,098 | 40 | 20 | 96.5% | 203: 91.8 / 98.9 |
| `a2` | 205, 206, dictionary clips | front and low | 7,880 | 32 | 27 | 93.8% | 205: 88.6 / 98.2, 206: 84.0 / 95.7, dictionary clips: 85.9 / 96.6 |
| `b2` | 101, 253 | front and low | 7,831 | 32 | 20 | 92.7% | 101: 94.0 / 99.1, 253: 85.5 / 96.1 |
| `c2` | 151, 255 | front and low | 7,831 | 32 | 22 | 93.3% | 151: 84.0 / 95.3, 255: 92.4 / 99.1 |
| `d2` | 203 | front and low | 9,407 | 32 | 24 | 93.8% | 203: 91.9 / 99.1 |
| `f1` | nobody | front and low | 10,983 | 32 | 94 | 94.5% | cannot be tested |
| `f2` | nobody | front and low | 10,983 | 32 | 44 | 94.6% | cannot be tested |

- "Right in training" is measured on the varied samples of the last round, so it includes signs inside sentences and movements
  that are no sign.
- The last column is one network alone, asked about whole recordings. The app uses the mean of two networks and also looks at
  shorter pieces of a recording, so its results are better: see `words.json`.
- The laptop was used for other work at the same time, so the minutes differ a lot.
