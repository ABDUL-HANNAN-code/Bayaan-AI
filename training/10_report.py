"""Step 10: puts the results together for the Results page of the app.

usage: python 10_report.py
Reads words.json, sentences.json, videos.json, names.json and evaluation/summary.json (step 11) in results/.
Writes ../data/accuracy.json.
"""

import json

import numpy as np

from common import RESULTS, ROOT
from backend.language.gloss_to_text import translate


def read(name):
    return json.loads((RESULTS / f'{name}.json').read_text(encoding='utf-8'))


def percent(x):
    return f'{x:.1%}'


def main():
    words, sentences, videos, names = (read(x) for x in ('words', 'sentences', 'videos', 'names'))
    every, reliable = words['lists']['every sign'], words['lists']['reliable']
    first, five = (np.mean(list(words[k].values())) for k in ('first', 'five'))
    people = sentences['people']
    tested = len(sentences['sentences']) * len(people)
    pauses = np.mean([p['with_pauses'] for p in people.values()])
    joined = np.mean([p['without_pauses'] for p in people.values()])
    learned = np.mean([p['after_setup'] for p in people.values()])
    at_once, later = sentences['reliable'], sentences['reliable_after_setup']
    v, low = videos['summary'], words['low_camera']
    more = read('evaluation/summary')
    scores, outside = more['single_signs']['both'], more['independent']

    tests = [
        dict(
            name='Single signs, first guess',
            how=(
                'All 788 signs, read by networks that have never seen the person. '
                f'Precision {percent(scores["precision"])}, recall {percent(scores["recall"])}, F1-score {scores["f1"]:.3f}'
            ),
            result=percent(every['mean']),
            n=every['tests'],
        ),
        dict(
            name='Single signs, right sign among the first five',
            how='The same recordings. The app offers these signs when it is not sure',
            result=percent(five),
            n=every['tests'],
        ),
        dict(
            name=f'The {len(reliable["signs"])} reliable signs',
            how='The list was chosen without the person it was tried on. Repeated for every person',
            result=percent(reliable['mean']),
            n=reliable['tests'],
        ),
        dict(
            name='Real videos, from the file to the sign',
            how='The videos of the dictionary, opened and followed by the app itself',
            result=percent(v['first']),
            n=v['videos'],
        ),
        dict(
            name='Whole sentences, a short pause after each sign',
            how='Right only if the English and the Urdu sentence are exactly the intended ones',
            result=percent(pauses),
            n=tested,
        ),
        dict(
            name='The same sentences with the clips of the public dictionary',
            how='These clips show several people, so they are not part of the result above',
            result=percent(sentences['dictionary_clips']['with_pauses']),
            n=len(sentences['sentences']),
        ),
        dict(
            name='Estimate: sentences of the six people after the set-up',
            how=(
                'The person has made 30 common signs once (Practise, "Most used"), and Bayaan AI has learned the ones it '
                'misread. There is only one recording of each sign per person, so the second attempt was imitated'
            ),
            result=percent(learned),
            n=tested,
        ),
        dict(
            name='Whole sentences without a pause',
            how='The hands go straight from one sign to the next',
            result=percent(joined),
            n=sentences['without_pauses_tests'],
        ),
        dict(
            name=f'The {at_once["count"]} sentences that are reliable at once',
            how='Chosen without the person they were tried on, with a short pause after each sign',
            result=percent(at_once['mean']),
            n=at_once['tests'],
        ),
        dict(
            name=f'Estimate: the {later["count"]} sentences that are reliable after the set-up',
            how='Chosen in the same way, from the results after the set-up',
            result=percent(later['mean']),
            n=later['tests'],
        ),
        dict(
            name='Spelled names, "My name is ..."',
            how=(
                f'30 names from our list of known names, spelled without a pause. A name that is not on the list is right in '
                f'{percent(names["mean"]["name not on the list"]["sentence"])}, so add yours under Settings'
            ),
            result=percent(names['mean']['with the list']['sentence']),
            n=names['names'] * len(names['people']),
        ),
        dict(
            name='Camera below the chin, looking up',
            how='A limit: the hands are seen from below. Put the camera at eye level',
            result=percent(np.mean([share for share, _ in low.values()])),
            n=sum(count for _, count in low.values()),
        ),
        dict(
            name='Recordings of another project: 13 letters of the Urdu alphabet',
            how=(
                'A limit. Webcam recordings that were never used for training, without the depth of the fingers. The right '
                f'letter was among the first five in {percent(outside["urdu_letters"]["five"]["both"])}'
            ),
            result=percent(outside['urdu_letters']['first']['both']),
            n=outside['urdu_letters']['recordings'],
        ),
        dict(
            name='Recordings of another project: 19 words',
            how=(
                'A limit. Most of these words were read as another sign every time, so the signs themselves may differ from '
                'those of our dictionary. The project report explains this test'
            ),
            result=percent(outside['words']['first']['both']),
            n=outside['words']['recordings'],
        ),
    ]
    rows = []
    for s in sentences['sentences']:
        t = translate(s['signs'])
        rows.append(
            dict(
                english=t['english'],
                urdu=t['urdu'],
                gloss=t['gloss'],
                ok=sum(s['right'].values()),
                ok_after=sum(s['after_setup'].values()),
                n=len(s['right']),
                reliable=s['reliable'],
                reliable_after=s['reliable_after_setup'],
            )
        )
    rows.sort(key=lambda r: (not r['reliable'], not r['reliable_after'], -r['ok'], -r['ok_after'], r['english']))
    out = dict(
        overall=float(every['mean']),
        summary=(
            f'Bayaan AI was tested only on people it had never seen while learning. Its first guess is right for '
            f'{percent(every["mean"])} of single signs. For the {len(reliable["signs"])} reliable signs it is right in '
            f'{percent(reliable["mean"])} of the tests. With a short pause after each sign, {percent(pauses)} of whole '
            f'sentences are completely right.'
        ),
        words={
            x: dict(n=w['n'], ok=w['ok'], mixed=sorted(set(w['mixed']) - {'<none>'}))
            for x, w in words['words'].items()
        },
        reliable=reliable['signs'],
        tests=tests,
        sentences=rows,
        sentences_how=(
            f'{len(rows)} everyday sentences, put together from the recordings of six people and read by the app. The '
            f'numbers count the people for whom the whole sentence was right, at once and after the set-up on the '
            f'Practise page. Reliable sentences were right for all six and have only signs that are hard to mix up.'
        ),
    )
    path = ROOT / 'data' / 'accuracy.json'
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    for t in tests:
        print(f'{t["result"]:>6}  {t["n"]:>5} tests  {t["name"]}')
    print(f'first guess {percent(first)} (mean of the sets)')


if __name__ == '__main__':
    main()
