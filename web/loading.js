// The loading animation. It plays once, when the app opens, and does not wait for the program itself.
// The hands make the sign CONVERT of Pakistani Sign Language, drawn from tracked points like the ones the app reads.
// Then the points turn into the word بیان: the finger tips become its dots. The drawing runs in its own thread.
(() => {
  // 47 moments of 2 hands with 21 points each (x, y), then both elbows. 30 moments are one second.
  const HANDS = '-117 -15 -92 -18 -72 -24 -57 -27 -44 -26 -70 -57 -51 -66 -37 -68 -25 -67 -84 -61 -64 -69 -51 -61 -43 -52 -99 -60 -81 -51 -75 -29 -72 -12 -115 -52 -101 -43 -95 -28 -92 -15 112 127 99 130 83 144 69 159 59 172 87 169 77 189 70 191 66 191 88 172 62 186 49 176 44 162 87 172 62 181 52 171 50 161 87 170 67 178 58 174 55 168 -116 -18 -91 -20 -71 -25 -56 -28 -44 -28 -67 -60 -46 -67 -30 -69 -17 -69 -81 -65 -61 -67 -51 -53 -45 -41 -97 -64 -79 -52 -75 -30 -74 -13 -113 -57 -100 -47 -94 -31 -92 -19 107 117 99 125 87 142 74 158 64 170 82 162 71 178 65 179 62 177 79 162 56 174 47 162 46 148 76 160 54 167 48 156 49 145 74 155 57 162 51 156 52 149 -115 -22 -90 -23 -70 -26 -55 -29 -43 -30 -63 -64 -39 -69 -22 -72 -7 -73 -78 -71 -57 -65 -51 -45 -50 -29 -94 -70 -77 -55 -76 -31 -76 -14 -111 -63 -98 -52 -93 -36 -92 -24 99 104 98 113 90 129 77 143 65 154 80 150 72 167 67 170 64 172 71 149 51 158 46 143 49 130 65 145 46 151 44 137 49 125 61 139 45 144 44 135 48 126 -114 -26 -90 -25 -69 -28 -54 -30 -44 -31 -59 -68 -34 -72 -16 -75 0 -78 -74 -76 -55 -64 -53 -41 -55 -24 -91 -75 -75 -58 -76 -34 -78 -18 -108 -69 -96 -58 -93 -42 -92 -30 93 92 96 96 91 108 76 118 62 128 82 136 78 158 73 168 68 176 69 137 51 144 47 128 51 114 59 133 42 137 42 121 48 109 53 127 38 131 39 120 45 109 -114 -30 -89 -28 -68 -30 -52 -33 -45 -35 -55 -71 -29 -75 -10 -79 6 -82 -70 -81 -52 -65 -55 -41 -60 -23 -88 -81 -73 -62 -76 -38 -80 -23 -106 -76 -94 -63 -92 -48 -92 -37 88 82 94 82 92 91 77 99 62 107 84 125 80 151 74 165 68 176 69 127 51 132 48 114 52 100 57 124 41 126 41 108 48 95 48 118 35 121 36 108 43 97 -115 -34 -90 -32 -67 -34 -51 -37 -45 -39 -52 -75 -25 -79 -6 -83 10 -87 -67 -85 -50 -68 -56 -43 -64 -26 -85 -86 -71 -66 -76 -44 -82 -29 -104 -82 -92 -69 -92 -53 -93 -44 84 75 93 74 94 81 79 88 64 95 84 118 79 145 73 159 66 172 69 120 51 122 49 103 53 90 56 116 41 115 42 97 49 85 46 111 33 111 35 98 42 88 -118 -39 -92 -36 -69 -39 -52 -42 -47 -43 -52 -79 -24 -83 -4 -87 12 -91 -66 -89 -49 -72 -57 -48 -68 -32 -84 -91 -70 -71 -77 -49 -85 -37 -103 -88 -91 -74 -92 -59 -94 -51 82 68 92 67 95 75 81 81 66 88 86 112 79 139 72 154 65 167 69 114 52 114 51 94 56 80 56 110 42 107 44 89 52 77 46 104 33 103 36 90 44 80 -121 -44 -94 -41 -70 -44 -53 -47 -48 -48 -53 -83 -24 -87 -4 -91 13 -95 -67 -93 -49 -77 -59 -53 -70 -38 -84 -96 -69 -76 -78 -55 -87 -44 -103 -93 -91 -79 -93 -65 -96 -58 81 61 92 61 97 69 83 75 69 82 87 106 81 134 73 149 66 163 70 109 54 107 54 86 59 72 57 105 43 100 47 81 55 70 46 99 34 96 37 82 46 74 -123 -48 -95 -45 -71 -48 -54 -51 -49 -53 -53 -88 -24 -92 -4 -95 13 -99 -67 -98 -49 -82 -60 -58 -73 -43 -84 -101 -70 -81 -80 -61 -89 -49 -103 -98 -91 -84 -94 -70 -98 -63 81 55 92 54 98 63 86 70 71 76 89 101 82 129 74 144 67 158 71 103 56 100 56 79 63 65 58 100 45 93 49 74 57 64 47 93 35 89 39 76 48 67 -124 -51 -96 -48 -72 -51 -55 -55 -51 -58 -54 -91 -24 -96 -4 -100 13 -105 -68 -102 -51 -86 -62 -62 -75 -47 -85 -105 -72 -85 -81 -65 -91 -54 -104 -102 -93 -88 -95 -74 -100 -67 82 47 94 47 100 56 88 64 74 70 90 94 84 122 76 137 70 151 73 97 58 93 59 71 66 58 59 94 47 86 52 67 60 57 48 87 37 82 42 68 51 60 -125 -53 -97 -50 -74 -53 -56 -58 -54 -62 -55 -94 -25 -100 -5 -105 11 -110 -69 -104 -53 -89 -65 -65 -77 -50 -87 -107 -74 -88 -83 -68 -92 -56 -106 -105 -95 -91 -97 -76 -102 -68 82 38 95 39 102 48 90 56 75 62 92 86 87 113 79 128 73 141 75 89 61 85 62 63 68 50 61 86 49 77 54 59 63 48 50 80 39 74 44 60 53 52 -127 -52 -98 -51 -75 -55 -58 -60 -56 -65 -57 -96 -28 -103 -9 -109 7 -115 -72 -106 -56 -91 -67 -67 -79 -53 -90 -109 -77 -90 -85 -69 -94 -58 -109 -105 -98 -91 -100 -77 -104 -69 81 30 94 30 102 38 91 46 76 52 95 75 90 102 83 116 77 129 77 79 64 75 65 54 70 40 63 77 52 67 56 49 64 39 51 71 41 65 46 51 54 43 -128 -50 -99 -51 -76 -55 -59 -62 -58 -66 -61 -97 -33 -106 -14 -113 2 -121 -76 -107 -59 -93 -69 -68 -80 -53 -94 -108 -80 -90 -87 -69 -95 -56 -113 -103 -101 -90 -102 -75 -106 -67 78 25 93 22 102 27 92 33 77 38 96 63 93 88 87 102 81 114 79 70 67 63 67 41 70 28 65 68 54 56 58 38 64 28 52 64 43 55 47 41 54 34 -129 -47 -99 -49 -76 -55 -60 -62 -59 -65 -66 -98 -38 -109 -20 -117 -6 -126 -82 -106 -63 -93 -70 -68 -80 -52 -100 -105 -83 -87 -88 -66 -95 -53 -118 -98 -104 -85 -104 -71 -108 -62 77 21 91 15 100 16 91 19 77 23 98 49 96 71 91 83 86 93 82 58 70 48 68 28 70 15 67 59 56 44 58 26 63 16 54 56 45 44 48 31 54 23 -129 -41 -99 -46 -77 -54 -61 -62 -59 -63 -72 -97 -45 -110 -28 -121 -15 -130 -88 -103 -67 -90 -71 -65 -79 -49 -105 -100 -86 -82 -89 -60 -94 -48 -122 -90 -106 -77 -104 -63 -107 -55 77 16 89 7 98 5 89 5 75 7 98 33 98 51 93 59 88 67 84 43 71 32 67 14 68 3 70 46 58 30 58 14 63 5 57 45 46 33 49 21 55 13 -128 -33 -98 -41 -77 -52 -62 -60 -59 -60 -78 -94 -53 -110 -37 -122 -24 -133 -95 -97 -70 -86 -71 -61 -78 -45 -111 -91 -87 -74 -87 -53 -92 -40 -125 -80 -107 -67 -102 -53 -103 -44 78 9 88 -2 94 -8 85 -10 71 -8 98 15 98 27 94 33 89 39 85 26 71 14 65 -2 64 -10 72 30 58 16 58 2 62 -5 60 32 48 21 50 10 56 4 -126 -23 -98 -35 -78 -48 -63 -58 -59 -57 -84 -89 -61 -108 -46 -122 -34 -134 -101 -89 -73 -79 -71 -54 -76 -39 -116 -80 -87 -64 -85 -45 -88 -33 -127 -66 -105 -54 -99 -41 -98 -32 79 2 86 -12 90 -21 80 -24 66 -24 97 -4 98 2 93 5 89 9 86 7 70 -5 63 -18 61 -23 75 13 58 1 58 -9 62 -15 63 17 50 8 51 0 57 -5 -125 -13 -98 -28 -78 -43 -63 -54 -58 -53 -90 -82 -69 -103 -55 -119 -44 -131 -106 -79 -75 -70 -70 -47 -73 -33 -118 -67 -86 -53 -82 -36 -85 -26 -127 -51 -102 -41 -95 -29 -94 -22 79 -6 85 -23 86 -34 75 -39 62 -40 96 -24 98 -22 93 -22 88 -20 88 -12 69 -24 60 -33 57 -37 77 -4 57 -14 57 -21 61 -24 66 3 51 -5 52 -11 58 -14 -124 -2 -99 -21 -79 -39 -64 -49 -57 -48 -94 -73 -76 -96 -64 -112 -54 -126 -108 -67 -75 -61 -67 -41 -69 -28 -118 -53 -84 -43 -78 -28 -80 -19 -124 -35 -96 -28 -90 -19 -91 -14 80 -14 83 -33 82 -47 71 -54 57 -56 95 -43 97 -47 92 -50 86 -49 89 -31 68 -43 57 -49 52 -50 79 -21 57 -29 56 -33 61 -34 69 -12 53 -18 53 -21 59 -23 -121 5 -99 -17 -80 -35 -63 -44 -55 -42 -97 -64 -81 -88 -71 -104 -64 -118 -109 -55 -74 -52 -64 -35 -63 -24 -115 -39 -79 -33 -72 -20 -74 -14 -118 -20 -89 -17 -83 -9 -85 -5 81 -23 81 -44 78 -60 67 -69 54 -71 94 -62 94 -70 89 -76 83 -77 89 -50 66 -61 53 -65 47 -63 82 -37 57 -44 55 -45 59 -44 72 -26 54 -31 54 -33 60 -33 -114 10 -97 -14 -79 -33 -62 -41 -51 -37 -99 -54 -85 -78 -78 -95 -72 -109 -108 -43 -72 -44 -59 -30 -56 -20 -111 -25 -72 -24 -65 -14 -67 -8 -109 -6 -79 -6 -74 -1 -77 3 81 -33 78 -55 74 -73 63 -83 52 -87 90 -79 88 -90 82 -98 77 -102 89 -67 62 -78 48 -79 41 -76 83 -53 55 -59 53 -58 57 -56 76 -39 54 -44 53 -45 59 -44 -106 18 -92 -9 -76 -30 -58 -38 -45 -34 -98 -44 -88 -67 -82 -84 -78 -98 -104 -30 -67 -36 -53 -25 -49 -17 -104 -11 -64 -16 -57 -8 -59 -2 -99 8 -67 2 -63 7 -67 11 79 -43 74 -66 67 -85 58 -95 48 -99 85 -95 79 -106 73 -114 68 -120 87 -83 57 -92 42 -90 34 -86 83 -67 52 -72 49 -69 53 -67 78 -52 53 -56 51 -56 56 -55 -97 31 -88 0 -73 -24 -55 -35 -40 -32 -96 -33 -89 -56 -85 -72 -82 -85 -98 -18 -61 -30 -46 -22 -42 -15 -94 1 -55 -9 -48 -3 -50 2 -86 19 -55 9 -51 12 -55 16 77 -54 68 -76 59 -95 48 -104 37 -107 79 -108 67 -118 60 -123 56 -127 82 -95 49 -102 35 -97 29 -93 81 -79 47 -82 44 -77 48 -75 77 -62 50 -66 48 -65 52 -64 -90 40 -85 9 -71 -19 -53 -33 -37 -32 -92 -21 -89 -43 -86 -58 -83 -70 -90 -7 -55 -23 -41 -19 -36 -14 -83 11 -45 -4 -39 -1 -41 4 -73 28 -42 13 -38 14 -43 17 72 -63 62 -85 51 -103 38 -111 26 -112 71 -119 52 -127 42 -124 38 -122 76 -105 40 -109 27 -102 23 -96 77 -88 41 -88 38 -83 43 -80 75 -71 47 -72 45 -70 49 -70 -80 43 -81 13 -70 -15 -52 -30 -36 -33 -87 -9 -86 -29 -83 -43 -80 -54 -82 5 -50 -16 -36 -18 -31 -17 -72 20 -36 0 -30 -2 -33 1 -59 34 -30 16 -27 13 -31 13 65 -69 53 -90 42 -107 30 -116 19 -120 62 -126 38 -131 25 -122 21 -114 69 -114 32 -115 20 -104 16 -96 72 -96 36 -93 33 -86 38 -83 71 -78 44 -76 41 -74 46 -74 -68 41 -72 14 -66 -11 -50 -27 -35 -31 -80 1 -81 -17 -77 -29 -73 -38 -72 13 -45 -11 -32 -19 -26 -20 -60 25 -29 1 -25 -5 -27 -4 -47 35 -21 15 -19 8 -23 7 56 -71 42 -91 32 -109 23 -120 14 -128 50 -131 25 -132 13 -121 9 -111 59 -120 23 -116 12 -103 9 -94 65 -103 30 -96 27 -87 33 -83 67 -85 40 -79 37 -75 42 -75 -55 39 -61 16 -58 -5 -47 -20 -35 -25 -72 5 -72 -10 -66 -20 -59 -27 -63 16 -43 -10 -31 -20 -24 -23 -52 24 -28 -2 -23 -10 -25 -10 -39 30 -21 9 -19 1 -21 0 47 -71 32 -88 22 -106 14 -118 7 -129 38 -132 14 -129 3 -117 0 -107 49 -123 15 -115 4 -100 1 -89 57 -108 24 -97 21 -86 27 -81 61 -91 35 -82 32 -76 36 -74 -48 38 -48 20 -46 2 -41 -11 -35 -17 -63 2 -60 -10 -51 -18 -42 -24 -58 8 -42 -13 -30 -21 -22 -23 -50 14 -33 -7 -27 -15 -24 -16 -42 19 -29 0 -25 -6 -24 -7 41 -67 23 -81 12 -99 5 -111 -2 -121 27 -129 4 -125 -5 -111 -7 -101 39 -123 7 -112 -2 -94 -4 -83 49 -111 18 -97 15 -83 20 -78 56 -95 30 -84 26 -76 29 -73 -47 38 -40 25 -37 9 -34 -3 -32 -10 -56 -6 -47 -15 -36 -20 -26 -24 -57 -3 -42 -16 -30 -20 -21 -22 -55 2 -40 -12 -30 -16 -24 -18 -51 9 -39 -4 -32 -6 -28 -6 37 -62 17 -74 4 -90 -5 -101 -13 -109 16 -125 -4 -122 -12 -113 -15 -106 30 -121 0 -108 -7 -89 -7 -77 42 -110 12 -94 10 -79 14 -72 51 -95 26 -83 21 -73 23 -70 -47 38 -39 28 -35 14 -33 4 -31 -3 -55 -9 -41 -17 -29 -21 -20 -23 -56 -7 -41 -15 -30 -16 -22 -17 -55 -2 -41 -12 -31 -14 -25 -15 -52 5 -40 -1 -34 0 -31 2 33 -58 12 -67 -3 -81 -14 -90 -25 -95 8 -119 -10 -124 -19 -127 -23 -129 23 -118 -6 -104 -12 -83 -10 -71 36 -107 7 -89 6 -74 11 -67 47 -92 22 -79 17 -69 20 -65 -48 38 -43 31 -41 20 -37 11 -32 5 -56 -7 -40 -15 -28 -19 -18 -22 -54 -7 -39 -13 -29 -12 -23 -12 -51 -3 -37 -10 -29 -10 -25 -11 -45 4 -35 1 -31 5 -30 9 30 -54 9 -61 -8 -73 -20 -80 -32 -83 2 -114 -13 -127 -22 -139 -28 -149 18 -114 -10 -101 -15 -79 -12 -66 33 -104 4 -86 3 -70 9 -63 45 -89 20 -75 15 -65 18 -61 -48 37 -49 33 -48 24 -41 17 -33 12 -56 -5 -40 -13 -27 -17 -17 -21 -51 -7 -37 -11 -28 -10 -22 -10 -45 -4 -32 -8 -27 -5 -25 -3 -37 2 -28 0 -27 6 -27 11 29 -50 8 -57 -10 -69 -24 -76 -34 -78 -2 -111 -14 -129 -23 -144 -29 -156 16 -112 -11 -98 -16 -76 -13 -62 31 -102 3 -83 2 -67 8 -60 43 -87 19 -72 14 -62 17 -58 -49 35 -53 33 -53 25 -45 19 -35 16 -56 -3 -40 -11 -27 -16 -17 -20 -48 -6 -35 -10 -26 -11 -20 -13 -40 -4 -27 -5 -25 3 -26 7 -31 0 -23 0 -23 7 -26 12 31 -47 8 -56 -10 -67 -25 -74 -35 -75 -3 -110 -15 -129 -23 -145 -29 -157 16 -111 -11 -97 -16 -74 -13 -61 31 -101 3 -81 2 -66 7 -59 43 -86 19 -70 14 -60 17 -57 -49 34 -55 32 -56 25 -46 20 -36 17 -56 -3 -41 -10 -28 -15 -17 -20 -46 -6 -34 -10 -25 -13 -18 -17 -35 -5 -23 -3 -24 8 -28 15 -26 0 -18 1 -21 9 -25 14 34 -46 9 -55 -10 -67 -25 -73 -34 -75 -2 -109 -15 -129 -23 -144 -29 -157 16 -110 -11 -97 -16 -74 -13 -61 32 -100 4 -81 2 -65 7 -58 44 -85 19 -69 14 -60 16 -56 -48 33 -56 31 -57 24 -48 19 -37 17 -56 -3 -41 -9 -29 -14 -18 -19 -44 -6 -33 -10 -25 -13 -18 -17 -32 -4 -21 -1 -24 11 -29 19 -22 1 -16 3 -19 10 -24 15 36 -45 10 -54 -9 -67 -24 -74 -34 -74 -2 -109 -15 -129 -23 -144 -29 -157 16 -110 -10 -97 -16 -75 -13 -61 32 -100 4 -81 2 -65 6 -58 44 -85 20 -69 14 -60 15 -56 -46 33 -55 30 -58 23 -48 19 -37 17 -56 -3 -42 -9 -30 -15 -19 -20 -43 -6 -33 -9 -25 -11 -20 -14 -31 -4 -21 0 -24 12 -29 19 -20 1 -15 3 -19 10 -24 15 37 -44 10 -54 -9 -67 -24 -74 -34 -75 -2 -109 -15 -129 -23 -144 -28 -157 17 -110 -10 -98 -15 -75 -13 -61 32 -100 4 -81 2 -65 7 -58 44 -85 20 -69 14 -60 15 -56 -46 32 -54 29 -57 22 -48 18 -38 16 -57 -3 -43 -10 -31 -15 -20 -20 -45 -6 -34 -9 -26 -12 -21 -15 -33 -4 -23 -1 -24 8 -28 14 -23 0 -17 2 -19 8 -23 12 37 -44 10 -55 -9 -68 -23 -75 -34 -75 -2 -109 -15 -129 -22 -145 -28 -157 17 -110 -10 -98 -15 -75 -13 -61 32 -100 4 -81 3 -65 7 -58 44 -85 20 -70 14 -60 15 -56 -49 30 -55 28 -56 21 -48 16 -38 15 -59 -4 -44 -10 -32 -16 -22 -20 -48 -6 -37 -11 -28 -14 -21 -18 -38 -4 -27 -5 -26 1 -27 6 -28 0 -21 -1 -22 3 -24 6 38 -44 10 -55 -9 -68 -23 -76 -35 -75 -2 -110 -14 -129 -22 -145 -28 -157 17 -111 -10 -98 -15 -75 -13 -61 32 -100 4 -81 3 -65 7 -58 44 -85 20 -70 14 -60 15 -56 -53 27 -57 25 -56 18 -47 15 -38 14 -60 -5 -45 -11 -33 -16 -23 -20 -52 -7 -39 -12 -29 -16 -20 -20 -43 -4 -32 -8 -28 -5 -27 -2 -35 0 -27 -4 -25 -2 -25 0 38 -44 10 -55 -9 -69 -23 -76 -35 -75 -2 -110 -15 -129 -22 -145 -28 -158 16 -111 -11 -98 -15 -75 -13 -62 32 -101 4 -81 3 -65 7 -59 44 -85 20 -70 14 -60 15 -56 -56 25 -59 23 -57 17 -47 13 -38 13 -60 -6 -45 -12 -33 -17 -23 -21 -54 -7 -41 -13 -29 -18 -19 -21 -48 -5 -35 -9 -31 -6 -29 -3 -41 0 -31 -5 -28 -4 -28 -2 38 -45 10 -55 -9 -69 -23 -76 -35 -75 -2 -110 -15 -130 -22 -145 -28 -158 16 -111 -11 -98 -16 -76 -13 -62 32 -101 4 -81 3 -65 7 -59 43 -85 19 -70 14 -60 15 -56 -59 23 -60 21 -57 15 -47 12 -38 12 -60 -7 -45 -13 -33 -18 -22 -21 -56 -8 -41 -14 -29 -18 -19 -21 -51 -5 -37 -9 -33 -5 -32 -1 -45 0 -34 -5 -31 -3 -31 -1 38 -45 10 -55 -9 -69 -23 -77 -35 -75 -2 -110 -15 -130 -22 -145 -28 -158 16 -111 -11 -98 -16 -76 -13 -62 32 -101 4 -81 2 -65 7 -59 43 -85 19 -70 14 -60 15 -56 -61 21 -61 18 -57 13 -47 11 -38 10 -60 -8 -45 -14 -32 -18 -22 -21 -57 -8 -41 -14 -29 -18 -19 -21 -52 -5 -37 -8 -34 -3 -34 1 -48 1 -36 -3 -33 0 -34 2 38 -45 10 -56 -9 -69 -23 -77 -35 -75 -2 -110 -14 -130 -22 -145 -28 -158 16 -111 -11 -98 -16 -76 -13 -62 32 -101 4 -80 2 -65 7 -59 43 -85 19 -70 14 -60 15 -57 -61 20 -62 17 -58 11 -47 9 -39 9 -60 -9 -45 -15 -33 -18 -22 -21 -57 -8 -42 -14 -29 -18 -19 -21 -53 -4 -38 -8 -34 -3 -35 1 -49 2 -37 -2 -35 1 -36 4 38 -45 10 -55 -9 -69 -23 -76 -35 -75 -2 -110 -14 -130 -22 -145 -28 -158 16 -111 -11 -98 -16 -76 -13 -62 32 -100 3 -80 2 -65 7 -59 43 -85 19 -70 14 -60 15 -57 -62 19 -62 16 -58 10 -48 8 -39 8 -60 -10 -45 -15 -33 -18 -23 -21 -57 -9 -42 -14 -29 -18 -19 -21 -53 -5 -38 -8 -34 -4 -34 0 -48 1 -37 -2 -35 1 -36 4 38 -44 10 -55 -9 -69 -23 -76 -35 -75 -2 -109 -14 -129 -21 -145 -28 -157 16 -110 -11 -98 -16 -75 -13 -62 32 -100 3 -80 2 -65 7 -58 43 -85 19 -70 14 -60 15 -57 -62 18 -63 15 -59 9 -49 8 -40 7 -60 -10 -46 -15 -34 -18 -24 -20 -56 -9 -42 -15 -30 -18 -20 -20 -52 -6 -38 -9 -34 -4 -34 0 -48 -1 -37 -4 -34 0 -35 3 39 -44 11 -55 -8 -69 -23 -76 -35 -75 -2 -109 -13 -129 -21 -144 -28 -156 17 -110 -11 -97 -16 -75 -13 -61 32 -100 3 -80 3 -65 7 -58 43 -85 19 -69 14 -60 15 -56 -63 17 -63 14 -58 8 -48 6 -40 5 -60 -11 -46 -15 -34 -17 -25 -18 -57 -10 -42 -14 -31 -16 -22 -17 -53 -6 -39 -8 -34 -3 -33 1 -49 -1 -38 -4 -35 0 -35 3 39 -44 11 -55 -8 -69 -23 -76 -35 -75 -1 -109 -13 -128 -21 -144 -27 -156 17 -109 -11 -97 -15 -75 -13 -61 32 -99 4 -79 3 -64 8 -58 44 -84 19 -69 14 -59 16 -56 -64 17 -62 12 -56 6 -46 4 -38 2 -60 -11 -45 -15 -34 -16 -25 -17 -58 -9 -43 -13 -31 -14 -23 -14 -56 -4 -40 -7 -35 -2 -34 3 -53 1 -40 -1 -36 2 -36 6 40 -44 12 -55 -7 -69 -22 -76 -35 -75 0 -108 -12 -128 -20 -143 -27 -155 18 -109 -10 -97 -15 -75 -12 -61 33 -99 4 -79 3 -64 8 -58 44 -84 19 -68 15 -59 17 -56',
    ELBOWS = '-193 60 187 37 -194 58 187 37 -197 54 187 37 -200 49 187 37 -203 44 187 37 -207 38 187 37 -210 32 186 37 -213 28 185 36 -216 24 184 36 -218 21 182 36 -218 20 180 36 -217 22 177 37 -214 25 174 39 -210 32 171 40 -204 41 169 41 -198 50 167 42 -192 59 165 43 -185 66 165 42 -178 70 164 41 -171 72 165 39 -163 74 165 37 -157 75 166 34 -151 77 166 32 -147 79 168 30 -143 81 172 28 -140 82 177 26 -139 83 183 24 -137 83 188 22 -135 84 192 20 -132 86 195 19 -129 88 195 18 -126 91 195 18 -125 93 194 18 -124 96 194 18 -124 98 194 18 -124 100 194 18 -124 101 194 19 -124 101 194 19 -124 101 194 19 -124 100 194 19 -124 98 193 18 -124 96 193 18 -124 94 193 18 -124 93 193 18 -124 92 193 18 -124 91 193 18 -125 91 193 18';
  const WORD = {
    alif: 'M514 128 C544 193 560 218 597 253 C635 289 655 331 650 394 C647 333 622 289 574 264 C562 258 556 265 562 276 C607 348 623 411 605 494 C591 559 561 626 561 684 C561 732 581 756 611 756 C645 756 664 722 674 691 C684 661 693 649 710 649 C730 649 742 663 752 652 C762 642 768 613 768 590 C788 634 778 695 755 716 C732 738 711 714 699 714 C680 714 673 745 654 772 C634 801 610 822 582 822 C541 822 529 777 536 729 C550 626 594 556 593 469 C592 409 558 347 536 319 C543 376 597 407 578 499 C570 538 556 594 544 636 C551 572 563 528 560 478 C556 402 511 352 527 252 C520 235 509 214 504 192 Q507 155 514 128Z',
    noon: 'M397 622 C374 693 359 780 399 811 C436 840 490 790 505 753 C513 733 499 693 490 655 C482 620 490 590 500 561 C513 609 542 651 527 730 C511 818 462 910 398 878 C433 906 499 925 482 997 C480 960 441 946 403 918 C382 902 369 868 360 833 C344 770 358 687 397 622Z',
    swash: 'M386 891 C392 937 420 952 444 968 C473 986 482 1004 470 1044 C455 1091 439 1124 433 1157 C431 1126 462 1079 458 1057 C452 1026 400 1013 389 979 C380 954 382 924 386 891Z',
    fine: 'M559 674 C546 787 503 950 462 1063 C490 964 537 779 559 674Z',
  };
  const DOTS = ['M429 668 Q444 680 460 692 Q454 712 437 727 Q425 713 408 702 Q416 685 429 668Z', 'M728 753 Q745 768 761 779 Q752 800 737 816 Q723 798 704 787 Q718 770 728 753Z', 'M592 841Q605 854 623 864L621 871Q606 886 594 901Q581 886 563 874Q578 858 592 841Z', 'M623 864Q638 851 651 837Q664 851 682 862Q667 880 653 896Q637 881 621 871Z'];
  // how a pen writes the word, from right to left: glyph, width of the pen, start and end in the writing time, way
  const PEN = [
    ['alif', 176, 0, 0.6, [772, 588, 757, 690, 712, 690, 680, 720, 640, 775, 592, 795, 552, 760, 552, 680, 582, 580, 603, 480, 588, 380, 548, 290, 525, 200, 512, 122]],
    ['noon', 140, 0.35, 0.8, [500, 556, 498, 640, 520, 705, 500, 790, 440, 850, 380, 830, 362, 740, 398, 615]],
    ['fine', 60, 0.5, 0.92, [560, 668, 520, 860, 460, 1068]],
    ['noon', 96, 0.72, 0.92, [392, 880, 440, 920, 484, 1004]],
    ['swash', 120, 0.76, 1, [384, 884, 400, 950, 455, 1010, 462, 1060, 432, 1160]],
  ];
  const SPOTS = [429, 698, 732, 785, 594, 868, 651, 864]; // the middle of each dot
  const TO_DOT = { 8: 0, 29: 1, 4: 2, 25: 3 }; // finger tips that become dots: both index fingers, both thumbs
  const BONES = [[0, 1, 2, 3, 4], [0, 5, 6, 7, 8], [5, 9, 10, 11, 12], [9, 13, 14, 15, 16], [13, 17, 18, 19, 20], [0, 17]]; // prettier-ignore
  const plan = { hands: [0, 1.42], fly: [1.34, 1.86], tile: [1.5, 2.0], write: [1.52, 2.2], open: 2.5, end: 3.25 }; // prettier-ignore
  const clamp = v => Math.max(0, Math.min(1, v)),
    part = (t, [a, b]) => (b > a ? clamp((t - a) / (b - a)) : 1),
    soft = u => u * u * (3 - 2 * u),
    out = u => 1 - (1 - u) ** 3,
    both = u => (u < 0.5 ? 4 * u ** 3 : 1 - (2 - 2 * u) ** 3 / 2),
    back = u => 1 + 2.2 * (u - 1) ** 3 + 1.2 * (u - 1) ** 2,
    mix = (a, b, u) => a + (b - a) * u,
    IN = Math.cos(Math.PI / 4) / Math.cos(Math.PI / 8);

  function painter(canvas, post) {
    const c = canvas.getContext('2d'),
      hands = HANDS.split(' ').map(Number),
      elbows = ELBOWS.split(' ').map(Number),
      count = hands.length / 84,
      glyph = {},
      dots = DOTS.map(d => new Path2D(d));
    for (const k in WORD) glyph[k] = new Path2D(WORD[k]);
    const pens = PEN.map(([g, w, a, b, way]) => {
      const p = [],
        n = way.length / 2;
      // a smooth line through the points of the way
      for (let i = 0; i < n - 1; i++)
        for (let s = 0; s < 14; s++) {
          const q = j => Math.max(0, Math.min(n - 1, i + j)) * 2,
            u = s / 14,
            f = o => {
              const [p0, p1, p2, p3] = [-1, 0, 1, 2].map(j => way[q(j) + o]);
              return 0.5 * (2 * p1 + (p2 - p0) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u + (3 * p1 - p0 - 3 * p2 + p3) * u ** 3); // prettier-ignore
            };
          p.push([f(0), f(1)]);
        }
      p.push(way.slice(-2));
      return { g, w, a, b, p };
    });
    // the other points of the hands go to places along the word
    const places = [];
    for (let i = 0; i < 38; i++) {
      const [pen, k, of] = i < 18 ? [0, i, 18] : i < 28 ? [1, i - 18, 10] : i < 33 ? [2, i - 28, 5] : [4, i - 33, 5],
        s = pens[pen],
        u = (k + 0.5) / of;
      places.push([...s.p[Math.round(u * (s.p.length - 1))], mix(s.a, s.b, u)]);
    }
    let W = 0, H = 0, R = 1, t0 = 0, ready = false, held = 0, home = null, run = 0, told = 0, opening = 0, going = true; // prettier-ignore
    const star = (x, y, r, turn = 0) => {
      for (let i = 0; i < 16; i++) {
        const a = (i * Math.PI) / 8 + turn,
          q = i % 2 ? r * IN : r;
        c[i ? 'lineTo' : 'moveTo'](x + q * Math.sin(a), y - q * Math.cos(a));
      }
      c.closePath();
    };
    const moment = f => {
      const i = Math.min(count - 2, Math.floor(f)),
        u = f - i,
        p = [];
      for (let k = 0; k < 84; k += 2)
        p.push([mix(hands[i * 84 + k], hands[i * 84 + 84 + k], u), mix(hands[i * 84 + k + 1], hands[i * 84 + 85 + k], u)]); // prettier-ignore
      return [p, [0, 1].map(k => [0, 1].map(o => mix(elbows[i * 4 + k * 2 + o], elbows[i * 4 + 4 + k * 2 + o], u)))];
    };
    /** Draw the picture at the time t. `still` is the finished logo without movement. */
    function draw(t, idle = 0, still = false) {
      const s = Math.min(H, W * 1.15),
        cx = W / 2,
        cy = H / 2,
        kh = (s * 0.74) / 350, // size of the hands
        kl = (s * 0.6) / 1089, // size of the logo
        ly = cy - s * 0.035,
        gone = still ? 0 : clamp((t - plan.open) / (plan.end - plan.open)),
        go = soft(gone) ** 1.3,
        far = Math.hypot(W, H) / 2 / IN + 30;
      c.setTransform(R, 0, 0, R, 0, 0);
      c.clearRect(0, 0, W, H);
      c.save();
      // the cloth: it opens as a star at the end
      const hole = go * far;
      if (go) {
        c.beginPath();
        c.rect(0, 0, W, H);
        star(cx, cy, hole, -0.5 * (1 - go));
        c.clip('evenodd');
      }
      const g = c.createRadialGradient(cx, cy, 0, cx, cy, s * 0.95);
      g.addColorStop(0, '#22329c');
      g.addColorStop(1, '#141f6e');
      c.fillStyle = g;
      c.fillRect(0, 0, W, H);
      // two rings of the ajrak star turn while something is converted
      const turn = (still ? 0 : out(part(t, [0, plan.open])) * 0.9) + idle * 0.5;
      c.lineJoin = 'round';
      for (const [r, dir, a, w] of [[0.47, 1, 0.6, 2], [0.452, 1, 0.34, 1.2], [0.56, -1, 0.26, 1.4]]) {
        c.beginPath();
        star(cx, cy, s * r, turn * dir);
        c.strokeStyle = `rgba(150,174,255,${a})`;
        c.lineWidth = w;
        c.stroke();
      }
      c.fillStyle = 'rgba(190,206,255,.55)';
      for (let i = 0; i < 16; i++) {
        const a = (i * Math.PI) / 8 - turn;
        c.beginPath();
        c.arc(cx + s * 0.505 * Math.sin(a), cy - s * 0.505 * Math.cos(a), s * 0.0045, 0, 7);
        c.fill();
      }
      if (go) {
        c.restore();
        c.save();
        c.beginPath();
        star(cx, cy, hole, -0.5 * (1 - go));
        c.strokeStyle = `rgba(245,180,41,${0.9 * (1 - go)})`;
        c.lineWidth = 3;
        c.stroke();
      }
      const fly = still ? 1 : part(t, plan.fly),
        write = still ? 1 : part(t, plan.write),
        tile = still ? 1 : part(t, plan.tile);
      // the logo, which goes to its place in the header at the end
      const e = home ? both(clamp(gone * 1.15)) : 0,
        k = home ? mix(kl, home.h / 1089, e) : kl * (1 + 0.12 * go),
        ox = home ? mix(cx, home.x, e) : cx,
        oy = home ? mix(ly, home.y, e) : ly,
        fade = home ? 1 - clamp((gone - 0.9) / 0.1) : 1 - go;
      const place = () => c.setTransform(R * k, 0, 0, R * k, R * (ox - 559.5 * k), R * (oy - 666 * k));
      if (tile > 0) {
        place();
        c.globalAlpha = fade * clamp(tile * 5);
        const h = 782 * back(tile),
          y = 1205 - h,
          q = Math.min(128, h / 2);
        c.fillStyle = '#790010';
        c.beginPath();
        c.roundRect(302, y, 515, h, q);
        c.fill();
        c.globalAlpha = fade * clamp((tile - 0.5) * 2);
        c.strokeStyle = '#f3dfba';
        for (const [i, w] of [[13, 4], [23, 1.8]]) {
          c.lineWidth = w;
          c.beginPath();
          c.roundRect(302 + i, y + i, 515 - 2 * i, Math.max(0, h - 2 * i), Math.max(0, q - i));
          c.stroke();
        }
        c.globalAlpha = 1;
      }
      if (write > 0) {
        place();
        c.globalAlpha = fade;
        c.fillStyle = c.strokeStyle = '#fff';
        c.lineCap = 'round';
        if (write === 1) for (const g of Object.values(glyph)) c.fill(g);
        else
          for (const s of pens) {
            const u = part(write, [s.a, s.b]);
            if (!u) continue;
            c.save();
            c.clip(glyph[s.g]);
            c.beginPath();
            const n = Math.max(1, Math.round(soft(u) * (s.p.length - 1)));
            for (let i = 0; i <= n; i++) c.lineTo(...s.p[i]);
            c.lineWidth = s.w;
            c.stroke();
            c.restore();
          }
        c.globalAlpha = 1;
      }
      const look = still ? 0 : part(t, plan.hands),
        shown = still ? 0 : clamp((t - plan.hands[0]) / 0.16) * (1 - clamp(fly * 3.2));
      const at = ([x, y]) => [cx + x * kh, cy + y * kh];
      const f = (count - 1.01) * look;
      const [now, elbow] = moment(f),
        p = now.map(at);
      c.setTransform(R, 0, 0, R, 0, 0);
      c.lineCap = 'round';
      if (shown > 0) {
        for (const side of [0, 1]) {
          const q = i => p[side * 21 + i],
            trail = [];
          // the lower arm
          const el = at(elbow[side]),
            wrist = q(0),
            m = [mix(wrist[0], el[0], 0.62), mix(wrist[1], el[1], 0.62)],
            arm = c.createLinearGradient(...wrist, ...m);
          arm.addColorStop(0, `rgba(190,206,255,${0.24 * shown})`);
          arm.addColorStop(1, 'rgba(190,206,255,0)');
          c.strokeStyle = arm;
          c.lineWidth = 34 * kh;
          c.beginPath();
          c.moveTo(...wrist);
          c.lineTo(...m);
          c.stroke();
          // the ink of the index finger
          for (let b = 0; b < 11; b++) trail.push(at(moment(Math.max(0, f - b * 0.9))[0][side * 21 + 8]));
          for (let b = 0; b < 10; b++) {
            c.strokeStyle = `rgba(245,180,41,${0.6 * shown * (1 - b / 10)})`;
            c.lineWidth = 9 * kh * (1 - b / 11);
            c.beginPath();
            c.moveTo(...trail[b]);
            c.lineTo(...trail[b + 1]);
            c.stroke();
          }
          // the hand: a soft shape, and in it the lines that the app sees
          c.beginPath();
          for (const line of BONES) line.forEach((i, n) => c[n ? 'lineTo' : 'moveTo'](...q(i)));
          c.strokeStyle = `rgba(190,206,255,${0.26 * shown})`;
          c.lineWidth = 19 * kh;
          c.stroke();
          c.strokeStyle = `rgba(255,255,255,${0.92 * shown})`;
          c.lineWidth = 2.6 * kh;
          c.stroke();
        }
      }
      // the points: first joints of the hands, then ink and dots of the word
      if (!still && fly < 1) {
        let n = 0;
        const put = ([x, y]) => [ox + (x - 559.5) * k, oy + (y - 666) * k];
        for (let i = 0; i < 42; i++) {
          const dot = TO_DOT[i],
            tip = dot !== undefined || (i % 21 && i % 21 % 4 === 0);
          const goal = dot !== undefined ? [SPOTS[dot * 2], SPOTS[dot * 2 + 1], 1] : places[n++];
          const u = both(clamp(fly * 1.25 - (i % 21) * 0.012)),
            [x, y] = put(goal),
            bend = Math.sin(u * Math.PI) * s * 0.06 * (i % 2 ? 1 : -1),
            px = mix(p[i][0], x, u) + bend,
            py = mix(p[i][1], y, u) - Math.abs(bend) * 0.6;
          if (dot !== undefined && fly > 0) {
            // the finger tip turns into the dot
            c.setTransform(R * k, 0, 0, R * k, R * (px - goal[0] * k), R * (py - goal[1] * k));
            c.translate(goal[0], goal[1]);
            c.rotate((1 - u) * 2.4);
            c.scale(mix(0.35, 1, u), mix(0.35, 1, u));
            c.translate(-goal[0], -goal[1]);
            c.fillStyle = '#f5b429';
            c.fill(dots[dot]);
            c.setTransform(R, 0, 0, R, 0, 0);
            continue;
          }
          const inked = dot === undefined ? 1 - clamp((write - goal[2]) * 6) : 1,
            see = clamp((t - plan.hands[0]) / 0.16) * inked;
          if (see <= 0) continue;
          c.globalAlpha = see;
          c.fillStyle = tip ? '#f5b429' : '#fff';
          c.beginPath();
          c.arc(px, py, (tip ? 6.6 : 4) * kh, 0, 7);
          c.fill();
        }
        c.globalAlpha = 1;
      } else {
        place();
        c.globalAlpha = fade;
        c.fillStyle = '#f5b429';
        dots.forEach((d, i) => {
          const land = still ? 1 : part(t, [plan.fly[1], plan.fly[1] + 0.22]),
            beat = 1 + 0.35 * Math.sin(land * Math.PI) + (idle ? 0.22 * Math.max(0, Math.sin(idle * 5 - i * 0.8)) : 0);
          c.save();
          c.translate(SPOTS[i * 2], SPOTS[i * 2 + 1]);
          c.scale(beat, beat);
          c.translate(-SPOTS[i * 2], -SPOTS[i * 2 + 1]);
          c.fill(d);
          c.restore();
        });
        c.globalAlpha = 1;
      }
      if (canvas.named) {
        const a = (still ? 1 : out(part(t, [1.95, 2.3]))) * (1 - clamp(go * 3));
        if (a > 0) {
          c.setTransform(R, 0, 0, R, 0, 0);
          c.globalAlpha = a;
          c.fillStyle = '#fff';
          c.font = `600 ${s * 0.05}px Readex`;
          c.textAlign = 'center';
          c.fillText('Bayaan AI', cx, ly + s * 0.375 + (1 - a) * 10);
          c.globalAlpha = 1;
        }
      }
      c.restore();
    }
    const next = f => (self.requestAnimationFrame || (g => setTimeout(() => g(performance.now()), 16)))(f);
    function loop(id) {
      next(() => {
        if (id !== run) return;
        const now = performance.now();
        if (!going) t0 = now; // the first picture is not on the screen yet
        let t = (now - t0) / 1000,
          idle = 0;
        // wait with the finished word until the page is there
        if (t > plan.open && !opening) {
          if (!ready) {
            held ||= now;
            idle = (now - held) / 1000;
            t = plan.open;
          } else {
            t0 = now - plan.open * 1000;
            t = plan.open;
            opening = 1;
            post('open');
          }
        }
        if (told < 1) {
          told = 1;
          draw(t, idle);
          post('drawn');
        } else if (t < plan.end) draw(t, idle);
        if (t < plan.end) return loop(id);
        c.setTransform(1, 0, 0, 1, 0, 0);
        c.clearRect(0, 0, canvas.width, canvas.height);
        run++;
        post('done');
      });
    }
    const size = o => {
      W = o.w;
      H = o.h;
      R = Math.min(o.ratio, 1600 / Math.max(1, Math.min(W, 1600))); // enough for a sharp picture, and still fast
      canvas.width = Math.round(W * R);
      canvas.height = Math.round(H * R);
    };
    return {
      draw,
      size,
      start(o) {
        size(o);
        home = o.home;
        ready = false;
        held = told = opening = 0;
        t0 = performance.now();
        going = false;
        loop(++run);
      },
      go() {
        going = true;
      },
      ready(o) {
        if (o?.home) home = o.home;
        ready = true;
      },
      skip() {
        if (!opening && going) t0 = Math.min(t0, performance.now() - plan.open * 1000);
      },
      test: (o, name) => {
        size(o);
        home = o.home;
        canvas.named = name;
      },
    };
  }

  // ---- in its own thread
  if (typeof document === 'undefined') {
    let p;
    self.onmessage = ({ data: [what, o] }) => {
      if (what === 'canvas') {
        p = painter(o, m => self.postMessage(m));
        const f = new FontFace('Readex', 'url(/fonts/ReadexPro.ttf)', { weight: '160 700' });
        f.load().then(
          () => {
            self.fonts.add(f);
            o.named = true;
          },
          () => {}
        );
      } else p[what](o);
    };
    self.painter = painter;
    return;
  }

  // ---- in the page
  const root = document.documentElement,
    calm = () => root.dataset.motion === 'calm' || matchMedia('(prefers-reduced-motion: reduce)').matches,
    box = document.createElement('div'),
    canvas = document.createElement('canvas');
  box.className = 'loading-cloth';
  box.setAttribute('aria-hidden', 'true');
  box.append(canvas);
  document.body.prepend(box);
  let send,
    state = '',
    guard = 0,
    opened,
    shown;
  const whenOpen = new Promise(r => (opened = r)),
    whenShown = new Promise(r => (shown = r));
  const hear = m => {
    if (m === 'drawn') {
      box.classList.add('drawn');
      // two pictures later the browser shows the drawing. From then on a busy page cannot stop it
      requestAnimationFrame(() =>
        requestAnimationFrame(() => {
          send('go');
          shown();
        })
      );
    } else if (m === 'open') {
      state = 'open';
      box.classList.add('open');
      delete root.dataset.loading;
      opened();
    } else if (m === 'done') end();
  };
  function end() {
    clearTimeout(guard);
    state = '';
    box.className = 'loading-cloth';
    delete root.dataset.loading;
    opened();
    shown();
  }
  /** The place of the logo in the header. */
  const home = () => {
    const r = document.querySelector('.top .brand svg')?.getBoundingClientRect();
    return r && r.bottom > 0 ? { x: r.left + r.width / 2, y: r.top + r.height / 2, h: r.height } : null;
  };
  const view = () => ({ w: innerWidth, h: innerHeight, ratio: devicePixelRatio || 1 });
  function start() {
    if (!send) {
      if (canvas.transferControlToOffscreen && window.Worker) {
        const w = new Worker('/loading.js');
        w.onmessage = e => hear(e.data);
        w.onerror = end;
        const far = canvas.transferControlToOffscreen();
        w.postMessage(['canvas', far], [far]);
        send = (what, x) => w.postMessage([what, x]);
      } else {
        const p = painter(canvas, hear);
        canvas.named = true;
        send = (what, x) => p[what](x);
      }
    }
    state = 'on';
    box.className = 'loading-cloth on';
    root.dataset.loading = '';
    send('start', { ...view(), home: home() });
    // never keep somebody waiting behind the cloth
    clearTimeout(guard);
    guard = setTimeout(end, 15000);
  }
  window.pageLoading = {
    /** Solved when the animation is on the screen: then the program may start its heavy work. */
    shown: whenShown,
    /** Solved when the first page can be seen. */
    opened: whenOpen,
    /** The program is there: the cloth may open. */
    ready() {
      if (state) send('ready', { home: home() });
    },
  };
  addEventListener('pointerdown', () => state && state !== 'open' && send('skip'), true);
  addEventListener('keydown', () => state && state !== 'open' && send('skip'), true);
  addEventListener('resize', () => state && send('size', view()));
  if (calm() || document.hidden) {
    opened();
    shown();
  } else start();
})();
