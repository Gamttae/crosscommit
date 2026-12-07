# crosscommit

A crossword made from your repo's commit history. The answers are words from commit subjects. The clue for each answer is the commit subject with that word blanked out, plus the short hash, so you can `git show` it if you give up.

Python 3.11+, standard library only, works offline, needs `git` on PATH. Same repo, rev and `--seed` always give the same puzzle.

Real run on a full clone of psf/requests (HEAD `76dfda3d`):

```
$ python3 scripts/crosscommit.py . --seed demo --words 9
     1_              2_
 3_  _   _   _   _   _   _   _
     _               _
     _               _
     _       4_      _
     5_  _   _   _
             _
 6_  7_  _   _   _   _   _
     _       _               8_
     _       _               _
     _                       _
 9_  _   _   _   _   _   _   _
     _                       _

ACROSS
  3. (8) new (elegant) request ________ model.  [296d8cc0]
  5. (4) Remove ____ link to unixstickers.com  [8f20b7dc]
  6. (7) Drop support for _______ 3.7  [58cea7a7]
  9. (8) Test case for requests getting stuck on post redirect with ________ stream  [38dd089c]
DOWN
  1. (6) Added readline ______ to response object.  [5f16a8a6]
  2. (5) Use httpbin to assert the _____ redirection URL  [56a1b55a]
  4. (6) shorter and ______ version extraction from __init__.py  [ce234d53]
  7. (6) add 'max_redirects' to Session's __attrs__ to ensure ______ serialization of Session  [4ffae386]
  8. (5) add _____ to urlencode in model._encode_params to enable list as dict value  [d2ff0f40]
```

With `--answers` the grid is filled in:

```
     1M              2F
 3D  E   C   O   D   I   N   G
     T               N
     H               A
     O       4F      L
     5D  E   A   D
             S
 6C  7P  Y   T   H   O   N
     R       E               8D
     O       R               O
     P                       S
 9S  E   E   K   A   B   L   E
     R                       Q
```

## Options

| Option | Meaning |
| --- | --- |
| `repo` | repo path, default `.` |
| `--rev REV` | only use history up to `REV` |
| `--seed S` | any string, changes the layout |
| `--words N` | maximum number of answers, default 14 |
| `--min-len N` / `--max-len N` | answer length bounds, default 4 to 10 |
| `--answers` | fill in the grid |

Exit code 2 for a missing repo or a history with too few usable words (fewer than 3 answers placed).

## What counts as an answer

- A whole word of letters only (no snake_case, hash fragments or digits touching it) that appears exactly once in the subject, so the blank is unambiguous.
- Merge commits, subjects with backticks, and subjects shorter than 25 or longer than 90 characters are skipped, because they make bad clues.
- Each commit gives at most one answer. If a word is used by several commits, the oldest one is the clue.

## How the grid is built

A greedy placer crosses each word with the ones already placed. It tries 40 seeded shuffles and keeps the layout with the most words, then the smallest bounding box. It will not let a word run along another word, so every run of two or more letters in the grid is a clue. The tests check this, and that the grid is connected.

Limits: the layout is not optimal, small repos give small puzzles, and a clue can still be vague ("Fix the thing"). Puzzles are solvable by construction (answers come from the clues), but not every clue has a single obvious answer, so cross letters matter.

## Prior art

I searched GitHub and the web on 2026-12-07 for a crossword or word puzzle generated from git commit messages and found none. Related, but different: `lightswitch05/commit-cloud` and other commit word clouds, `gauthordle` (guess the author), and many crossword generators that take a fixed word list. See also `repodle` (a Wordle that uses the same idea).

## Tests

```
python3 -m unittest discover -s tests
```

MIT licensed.
