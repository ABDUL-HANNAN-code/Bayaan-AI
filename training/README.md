# How Bayaan AI was trained and tested

You do not need this folder to use Bayaan AI. It shows how the networks in `models/` were made and where every number on the
page **Results** comes from. All steps can be repeated.

## The steps

| Step | Script | What it does | Time on our laptop |
|---|---|---|---|
| 1 | `1_download.py` | Gets the recordings as hand and body positions (about 7 GB of downloads) | depends on the internet |
| 2 | `2_prepare.py` | Writes all positions relative to the shoulders | some minutes |
| 3 | `3_train.py` | Trains one network | 18 to 94 minutes for each |
| 4 | `4_language_model.py` | Learns from written sentences which sign follows which | some seconds |
| 5 | `5_words.py` | Tests single signs, makes the list of reliable signs | about 10 minutes |
| 6 | `6_sentences.py` | Tests whole sentences, makes the list of reliable sentences | about an hour |
| 7 | `7_videos.py` | Tests real videos, from the file to the sentence | about an hour |
| 8 | `8_compare.py` | Runs version 2.0 on the same recordings | some minutes |
| 9 | `9_names.py` | Tests names that are spelled letter by letter | about 15 minutes |
| 10 | `10_report.py` | Writes `data/accuracy.json` for the page **Results** | some seconds |
| 11 | `11_evaluate.py` | Confusion matrix, precision, recall, F1-score, one network against two, with and without the language model, recordings of another project | about two hours |
| 12 | `12_teach.py` | Makes `models/past.npz`, which the app needs to learn new signs, and tests the training of taught signs and sentences | about half an hour |

Our laptop has two processor cores (Intel i5-7300U), 16 GB of memory and no graphics card. The results of steps 3, 5 to 9,
11 and 12 are in `results/`. What every network printed while it learned is in `results/logs/`. `make_samples.py` makes the videos in `samples/` and is not part of the training.

Run the scripts in this folder with the Python that Bayaan AI uses:

```
set PY=%LOCALAPPDATA%\BayaanAI\venv3\Scripts\python.exe
%PY% 1_download.py
%PY% 2_prepare.py
%PY% 3_train.py a1 --fold a --seed 1 --front --rounds 40
%PY% 3_train.py a2 --fold a --seed 11
```

and so on for `b1 b2 c1 c2 d1 d2` with `--fold b`, `c` and `d` (seeds 2, 3, 4 and 12, 13, 14). The two networks of the app are
`3_train.py f1 --seed 21` and `3_train.py f2 --seed 22`. (If an earlier version was installed on
this computer, `run_windows.bat` uses its Python again. Then the path is a different one.)

## The recordings

The source is HFAD, the sign dictionary of the Hamza Foundation Academy for the Deaf in Lahore, published by the
sign-language-translator project (CC BY 4.0).

- Seven people made the 788 signs, each sign once. One of them, signer 206, made 369.
- Several cameras filmed at the same time. We use the front camera and one that stands lower.
- The clips of the public dictionary come on top. That makes 10,983 recordings, about 14 for each sign.

The project publishes the positions of hands and body that MediaPipe found in every picture. So we did not have to work with
the videos of the seven people.

## The training

- **What the network sees**: 32 moments of a movement, each with 288 numbers (`backend/engine/features.py`).
- **The network**: SignNet, 2.5 million weights (`backend/engine/model.py`).
- **Variations** (`backend/engine/variations.py`, used by `samples.py`): with one recording per person and sign, a network could learn the recordings by heart. So each
  recording looks different in every round: other speed, fewer pictures per second, a hand lost for a moment, a part of the
  way up and down cut off, another camera angle and distance, other arm lengths, noise.
- **Signs in a sentence**: 35% of the samples show a sign between two others.
- **No sign**: 10% of the samples show transitions, half signs and resting hands. The right answer is `<none>`.
- **How it learns**: 32 rounds, 96 samples at a time, AdamW, learning rate up to 0.003 (one cycle), label smoothing 0.1. We
  keep the running mean of the weights.
- **Two networks** are trained with different random numbers, and the app takes the mean of their answers.

## The tests

**Nobody is tested by a network that has seen them.** There are four groups of people. For each group we trained two networks
without this group:

| Group | Left out and tested |
|---|---|
| a | signers 205 and 206, dictionary clips |
| b | signers 101 and 253 |
| c | signers 151 and 255 |
| d | signer 203 |

The first network of each group (`a1` to `d1`) learned from the front camera only, the second (`a2` to `d2`) from both cameras.
The two networks in `models/` also learned from both cameras, and from everybody. So they cannot be tested on these recordings
any more. We expect them to be at least as good, because they have seen more people.

**The lists are chosen without the person they are tried on.** A sign is called reliable if it was right for all other people
with a good lead over the second guess. Then we look at the person who was left out. This is repeated for everybody, and the
result is the mean. Without this rule we would choose the signs that happened to be right and then praise the result.

A sentence is reliable if it was right for all people and all its signs have a good lead. There are two lists: right at once, and
right after the set-up. In the second list the 30 signs of the set-up count as safe, because the app has learned them.

**A sentence is right only if the English and the Urdu text are exactly the intended ones.** The 441 sentences are in
`sentences.txt`. Their signs come from the single recordings of one person. The language model for this test was made without
these sentences.

**Spelled names are tested with names that were not used to choose the settings.** The search compares the letters with a list
of known names (`backend/engine/spelling.py`). We chose its bonus with 30 names and tested it with 30 others. We also took
each name off the list once, because many users have a name that we did not think of.

<!-- RESULTS -->
## The results

| Test | Right | From person to person | Tests |
|---|---|---|---|
| Single signs, all 788, first guess | **90.6%** | 86.3% to 95.2% | 5885 |
| Single signs, right sign among the first five | **97.5%** | 95.9% to 99.2% | 5885 |
| The 405 reliable signs | **95.8%** | 92.6% to 99.3% | 3193 |
| Whole sentences, a short pause after each sign | **89.6%** | 70.1% to 97.7% | 2646 |
| The same with the clips of the public dictionary | **65.8%** | several people | 441 |
| Estimate: the sentences after the set-up "Most used" (second attempt imitated by the computer) | **94.0%** | 87.8% to 97.7% | 2646 |
| The 69 sentences that are reliable at once | **96.1%** | worst 93.2% | 447 |
| Estimate: the 281 sentences that are reliable after the set-up | **97.5%** | worst 94.7% | 1731 |
| Whole sentences without a pause | **79.1%** | 59.3% to 90.0% | 2592 |
| Spelled names, "My name is ...", for names on our list | **84.4%** | 53.3% to 100.0% | 180 |
| Single signs, camera looking up from below | **73.4%** | 51.3% to 81.7% | 5097 |

**Person by person**

| Person | Single signs, first guess | Among five | Sentences with pauses | After the set-up | Without pauses |
|---|---|---|---|---|---|
| Signer 205 | 90.2% | 98.5% | 93.2% | 95.9% | 72.5% |
| Signer 206 | 87.0% | 95.9% | not tested | not tested | not tested |
| Dictionary clips | 88.2% | 96.6% | 65.8% | 93.0% | 61.3% |
| Signer 101 | 93.9% | 98.9% | 97.7% | 97.7% | 89.8% |
| Signer 253 | 89.1% | 96.1% | 90.0% | 92.3% | 73.1% |
| Signer 151 | 85.8% | 96.2% | 70.1% | 87.8% | 59.3% |
| Signer 255 | 94.9% | 99.0% | 93.4% | 97.1% | 90.0% |
| Signer 203 | 93.0% | 99.2% | 93.4% | 93.4% | 90.0% |

Here two signs that look the same count as different. In a sentence, 81.4% of all tests were right and shown without any
question mark. 2.4% were wrong and shown without a question mark.

**Real videos (step 7).** The app opened all 788 dictionary videos and followed the hands itself. First guess 90.5%, among
five 96.3%. Read like an uploaded video, exactly the one right sign came out in 87.6%; 5.2% were wrong and shown without a
question mark.

**Spelled names (step 9).** 30 names, spelled by the same six people. MY NAME and the name in one go: 84.4% right for a name
on the list, 12.8% for a name that is not on it, and 18.3% if the app had no list at all. With the choice "Letters and
numbers", names on the list are right in 91.1% without pauses and in 79.4% with a pause after each letter.

**One network or two, with or without the language model (step 11).** The same recordings, read by networks that had
never seen the person. Details for every sign, person and answer are in `results/evaluation/`.

| | One sign, first guess | F1-score | Sentences with pauses | Sentences without |
|---|---|---|---|---|
| Both networks and the Bigram model, as in the app | 90.5% | 0.905 | 89.6% | 78.9% |
| Both networks, no Bigram model | the same | the same | 82.4% | 67.3% |
| Network 1 alone (a1 to d1) | 87.0% | 0.871 | 84.4% | 73.0% |
| Network 2 alone (a2 to d2) | 89.4% | 0.894 | 86.2% | 74.0% |

The sentences were joined again for this test, with new random pauses. So the first row differs a little from the table above.

**Version 2.0 (step 8).** On the same 1157 recordings of signers 206 and 253: sign finder with 775 signs 11.9%, Bayaan AI
88.8%. The other two models of 2.0 know fewer words. On the recordings of their own words, the standard model with 36 words
was right in 66.7% (36 recordings) and the wide model with 159 words in 52.5% (99 recordings). Shown any other sign, the
standard model still answered with a word in 996 cases.
<!-- end -->

## Signs and sentences that a user teaches (step 12)

Four people whom the test networks had never seen taught 16 sentences each, eight at a time, with three recordings for each.
The sentences and the further tries were joined from single signs, with other speed, transitions and small changes each time.

| What was shown | Tests | Only compared | Trained |
|---|---|---|---|
| The taught sentence, a new try: found | 480 | 100.0% | 100.0% |
| One single sign of it, read as the sentence | 164 | 1.8% | 0.0% |
| Its beginning, without the last sign, read as the sentence | 80 | 61.3% | 13.8% |
| Its end, without the first sign, read as the sentence | 80 | 66.2% | 6.2% |
| One sign exchanged, read as the sentence | 328 | 48.2% | 2.7% |
| Wrong order, read as the sentence | 120 | 79.2% | 0.0% |
| Dictionary signs of these people, still right | 6304 | 92.5% | 92.6% |

Single signs, with real repeats (the outside recordings of step 11, 90 signs, 15 at a time, three recordings taught):

| What was shown | Tests | Only compared | Trained and compared |
|---|---|---|---|
| The taught sign: found | 1780 | 88.2% | 87.7% |
| Only a part of it, read as the whole sign | 24 | 79.2% | 16.7% |
| Another sign that was not taught, read as a taught one | 890 | 31.9% | 29.2% |
| Dictionary signs of signer 203, lost to a taught sign | 4728 | 0.04% | 0.00% |

Words (380 recordings) and Urdu letters (260) of this person that our dictionary has too, read by the app itself: 5.3% and
34.6% right before teaching, 90.3% and 83.5% after three other recordings of each were taught.

We chose the rule for single signs (the mean of trained and compared) and the needed certainty (30% for signs, 50% for
sentences) with these same recordings. So the numbers can be a little too good.

## What we tried and left out

Every version below was tried on the same recordings: six people and the dictionary clips, for each of them 337 sentences with
pauses and 144 without. The numbers say how many sentences were completely right. We made these trials before the search knew
any names, so the first row is not exactly the result above.

| Version | With pauses | Without pauses |
|---|---|---|
| **The version we chose** | **85.5%** | **74.2%** |
| Without the language model | 81.0% | 63.6% |
| With our first values for the sentence search | 85.6% | 71.1% |
| Networks with a second training stage | 83.2% | 74.3% |
| Four networks instead of two, which is twice the work | 82.9% | 74.7% |
| A language model that also knows how sentences begin | 85.4% | 74.8% |

- **The language model is worth its place.** Without it, one sentence in ten is lost when there are no pauses.
- **The second training stage** was eight more rounds in which some samples showed two or three signs in one piece. The network
  should learn that such a piece is not one sign. It did, but then it read MY as OUR for signer 203, and that spoiled more
  sentences than it saved. We went back to one stage.
- **Several looks at one movement.** We changed every movement a little (speed, camera), read it two to eight times and took the
  mean. On 394 dictionary videos the first guess was right in 89.1 to 89.6%, against 89.3% with one look.
- **More careful tracking of uploaded videos.** The larger body model in every picture gave 88.5% on 113 dictionary videos,
  against 89.4% with the faster way of the app, and it takes longer.
- **The set-up stores only signs that were misread.** We also tried to store the uncertain ones. That helped one person and hurt
  another, and the mean stayed at 87%.

## What the numbers do not say

- The sentences were put together from single signs. The only collection of whole PSL sentences
  that we found (CSLRPSL2024) has 14 sentences and is for research only. Fluent signing of deaf people is harder.
- All recordings were made on purpose, by people who stood in front of a camera in good light.
- "After the set-up" is partly imitated. There is only one recording of each sign per person, so the second attempt was made
  from the first one with other speed, camera and hand positions.
- Seven people are few. The result for one new person can be clearly better or worse than the mean.
- We compared different versions of the app on the same people. So the final numbers can be a little too good.

## Numbers in the code

Some numbers in `backend/engine/decode.py` were measured here:

- `PARAMS` holds the costs of the sentence search. We tried 48 combinations on a third of the test sentences, with three signers
  and the dictionary clips. `insert` 0.5, `split` 0.5, `gamma` 0.75 and `none_long` 1.0 are the best compromise. Compared
  with our first values (`insert` 0.85, `gamma` 0.55, no `split`, no `none_long`), sentences without pauses gained three
  percentage points, and those with pauses stayed the same.
  Values close to these give nearly the same result. A stronger language model (`lm` 0.4 and more) made everything worse.
- `known` 0.65 is the bonus for each letter of a known name. Less common names count 0.6 of it, and names that the user has
  added 1.4 (`RARE` and `MINE` in `backend/language/lexicon.py`). With a higher bonus, names that are not on the list are more
  often read as similar names that are.
- `CERTAINTY` turns "how much worse is the best sentence without this word" into a probability. It is a logistic regression over
  all words of step 6. The script prints the fitted values again. `ALONE` does the same for the mode "One word at a time",
  from the probability of the first guess and its lead over the next sign. Step 5 prints it. With these values 84.9% of all
  single signs were right and shown without a question, and 3.1% were wrong and shown.
- `LESS = 0.35`: an example that the user recorded (a correction, or a single sign that was taught) counts a little less than a trained sign, otherwise it would push other signs
  aside. With this value a newly taught sign was found in 94 to 97.5% of further attempts after one recording, and in 99 to 100%
  after three. Between 0.2 and 0.5% of the other signs were read wrong because of it. The further attempts were imitated in the
  same way as for the set-up.
- In a sentence, a sign outside the everyday list needs five times the evidence. The everyday signs are in
  `data/vocabulary.json`, and step 5 makes this list.
