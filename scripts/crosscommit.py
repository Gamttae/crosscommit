#!/usr/bin/env python3
"""crosscommit: build a crossword whose answers are words from a repo's commit subjects and whose clues are those subjects
with the answer blanked out. Standard library only."""
import argparse, hashlib, random, re, subprocess, sys

# a usable answer is a run of letters with no letter, digit or underscore touching it (so no snake_case or hash fragments)
WORD_RE = re.compile(r"(?<![A-Za-z0-9_])[A-Za-z]+(?![A-Za-z0-9_])")


def git(repo, *args):
    p = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args), p.stderr.strip() or "not a git repository?"))
    return p.stdout


def read_subjects(repo, rev="HEAD"):
    """[(short_hash, subject)] newest first."""
    out = git(repo, "log", rev, "--format=%h%x1f%s")
    rows = []
    for line in out.splitlines():
        h, _, s = line.partition("\x1f")
        if s.strip():
            rows.append((h, s.strip()))
    return rows


def usable_subject(s):
    """Skip merges and subjects that would make a useless clue (too short, too long, or mostly code)."""
    return not s.startswith("Merge ") and 25 <= len(s) <= 90 and s.count("`") == 0 and len(s.split()) >= 4


def candidates(subjects, min_len=4, max_len=10):
    """word -> (hash, subject) for words that occur exactly once in a usable subject (so the blank is unambiguous).
    The oldest commit using the word wins, and each commit gives at most one word."""
    found, used = {}, set()
    for h, s in reversed(subjects):
        if h in used or not usable_subject(s):
            continue
        words = [w.lower() for w in WORD_RE.findall(s)]
        for w in sorted(set(words)):
            if min_len <= len(w) <= max_len and w.isascii() and words.count(w) == 1 and w not in found:
                found[w] = (h, s)
                used.add(h)
                break
    return found


def clue_text(word, subject):
    return re.sub(r"(?<![A-Za-z0-9_])%s(?![A-Za-z0-9_])" % re.escape(word), "_" * len(word), subject, count=1, flags=re.IGNORECASE)


def _fits(grid, word, r, c, dr, dc):
    """True if `word` can be laid starting at (r,c) in direction (dr,dc) without breaking crossword rules.
    Returns the number of crossings, or -1 if it does not fit."""
    before = (r - dr, c - dc)
    after = (r + dr * len(word), c + dc * len(word))
    if before in grid or after in grid:
        return -1
    crossings = 0
    for i, ch in enumerate(word):
        p = (r + dr * i, c + dc * i)
        if p in grid:
            if grid[p] != ch or (r + dr * (i - 1), c + dc * (i - 1)) in grid and i > 0:
                return -1  # wrong letter, or the word would run along an existing word
            crossings += 1
        else:
            # a fresh letter must not touch a perpendicular neighbour
            for q in ((p[0] + dc, p[1] + dr), (p[0] - dc, p[1] - dr)):
                if q in grid:
                    return -1
    return crossings


def _area(grid):
    rows = [r for r, _ in grid]
    cols = [c for _, c in grid]
    return (max(rows) - min(rows) + 1) * (max(cols) - min(cols) + 1)


def build(words, seed, max_words=14, tries=40):
    """Best of `tries` seeded greedy layouts: most words placed, then smallest bounding box."""
    rng = random.Random(seed)
    pool = sorted(words)
    best = None
    for _ in range(tries):
        order = pool[:]
        rng.shuffle(order)
        grid, placed = _layout(order, max_words)
        key = (-len(placed), _area(grid) if grid else 0)
        if best is None or key < best[0]:
            best = (key, grid, placed)
    return best[1], best[2]


def _layout(order, max_words):
    """One greedy placement. Returns (grid {(r,c): letter}, placed [(word, r, c, dr, dc)])."""
    grid, placed = {}, []
    for w in order:
        if len(placed) >= max_words:
            break
        if not placed:
            for i, ch in enumerate(w):
                grid[(0, i)] = ch
            placed.append((w, 0, 0, 0, 1))
            continue
        best = None
        for (pw, pr, pc, pdr, pdc) in placed:
            dr, dc = pdc, pdr  # cross the other way
            for i, ch in enumerate(w):
                for j in range(len(pw)):
                    if pw[j] != ch:
                        continue
                    r, c = pr + pdr * j - dr * i, pc + pdc * j - dc * i
                    n = _fits(grid, w, r, c, dr, dc)
                    if n >= 1 and (best is None or n > best[0]):
                        best = (n, r, c, dr, dc)
        if best:
            _, r, c, dr, dc = best
            for i, ch in enumerate(w):
                grid[(r + dr * i, c + dc * i)] = ch
            placed.append((w, r, c, dr, dc))
    return grid, placed


def number(placed):
    """Assign clue numbers in reading order. Returns ({(r,c): n}, across [(n, word)], down [(n, word)])."""
    starts = sorted({(r, c) for _, r, c, _, _ in placed})
    nums = {p: i + 1 for i, p in enumerate(starts)}
    across = sorted((nums[(r, c)], w) for w, r, c, dr, dc in placed if dc == 1)
    down = sorted((nums[(r, c)], w) for w, r, c, dr, dc in placed if dr == 1)
    return nums, across, down


def render(grid, nums, answers=False):
    rows = [r for r, _ in grid]
    cols = [c for _, c in grid]
    r0, r1, c0, c1 = min(rows), max(rows), min(cols), max(cols)
    lines = []
    for r in range(r0, r1 + 1):
        cells = []
        for c in range(c0, c1 + 1):
            if (r, c) not in grid:
                cells.append("    ")
            else:
                ch = grid[(r, c)].upper() if answers else "_"
                n = nums.get((r, c))
                cells.append(("%2d%s " % (n, ch)) if n else (" %s  " % ch))
        lines.append("".join(cells).rstrip())
    return "\n".join(lines)


def make_puzzle(subjects, seed, min_len=4, max_len=10, max_words=14):
    cand = candidates(subjects, min_len, max_len)
    grid, placed = build(cand.keys(), seed, max_words)
    nums, across, down = number(placed)
    return {"grid": grid, "placed": placed, "nums": nums, "across": across, "down": down, "cand": cand}


def format_puzzle(pz, answers=False):
    out = [render(pz["grid"], pz["nums"], answers), ""]
    for title, items in (("ACROSS", pz["across"]), ("DOWN", pz["down"])):
        out.append(title)
        for n, w in items:
            h, s = pz["cand"][w]
            out.append("  %d. (%d) %s  [%s]" % (n, len(w), clue_text(w, s), h))
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description="A crossword made from your repo's commit subjects")
    p.add_argument("repo", nargs="?", default=".")
    p.add_argument("--rev", default="HEAD")
    p.add_argument("--seed", default="0", help="any string; the same repo, rev and seed give the same puzzle")
    p.add_argument("--min-len", type=int, default=4)
    p.add_argument("--max-len", type=int, default=10)
    p.add_argument("--words", type=int, default=14, help="maximum number of answers")
    p.add_argument("--answers", action="store_true", help="fill in the grid")
    a = p.parse_args(argv)
    try:
        subjects = read_subjects(a.repo, a.rev)
    except RuntimeError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    seed = hashlib.sha256(("%s|%s" % (a.seed, subjects[-1][0] if subjects else "")).encode()).hexdigest()
    pz = make_puzzle(subjects, seed, a.min_len, a.max_len, a.words)
    if len(pz["placed"]) < 3:
        print("error: could only place %d words (need 3). The commit history has too few usable words." % len(pz["placed"]), file=sys.stderr)
        return 2
    print(format_puzzle(pz, a.answers))
    return 0


def cli():
    sys.exit(main())


if __name__ == "__main__":
    cli()
