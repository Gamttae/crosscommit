import io, os, subprocess, sys, tempfile, unittest
from contextlib import redirect_stdout, redirect_stderr
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import crosscommit as cc

SUBJECTS = [
    "Added tomato plants along the northern fence", "Fixed broken fences around the garden gate",
    "Update watering rules for the summer season", "Trim hedges around gates before winter arrives",
    "Remove old stones from the field entrance", "Added pepper plants near the greenhouse door",
    "Merge branch basil into the main garden", "Fixed leaky water pipes under the wooden bench",
    "Paint the wooden benches with fresh green paint", "Build another greenhouse beside the compost piles",
    "Clean the compost piles every single weekend", "Replace rusty hinges on the shed door today",
    "Sharpen garden shears before pruning roses", "Plant lavender between the tomato rows again",
    "Harvest ripe peppers from the greenhouse early", "Mulch flower beds after the heavy autumn rain",
]


def make_repo(subjects=SUBJECTS):
    d = tempfile.mkdtemp()
    env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@e.x", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@e.x")
    run = lambda *a: subprocess.run(["git", "-C", d] + list(a), env=env, check=True, capture_output=True)
    run("init", "-q")
    for i, s in enumerate(subjects):
        with open(os.path.join(d, "f.txt"), "w") as fh:
            fh.write(str(i))
        run("add", ".")
        run("commit", "-q", "-m", s)
    return d


def runs(grid):
    """Every maximal horizontal/vertical run of 2+ letters, as (word, r, c, dr, dc)."""
    out = []
    for (r, c) in grid:
        for dr, dc in ((0, 1), (1, 0)):
            if (r - dr, c - dc) in grid:
                continue
            w, p = "", (r, c)
            while p in grid:
                w += grid[p]
                p = (p[0] + dr, p[1] + dc)
            if len(w) >= 2:
                out.append((w, r, c, dr, dc))
    return sorted(out)


class Candidates(unittest.TestCase):
    def test_word_must_be_whole_and_unique_in_subject(self):
        subs = [("a1", "the tomato and the tomato again in rows")]
        self.assertNotIn("tomato", cc.candidates(subs))
        self.assertEqual(len(cc.candidates(subs)), 1)  # one word per commit

    def test_one_word_per_commit_and_oldest_first(self):
        subs = [("new", "Plant lavender between the rows"), ("old", "Plant lavender between the rows")]
        c = cc.candidates(subs)
        self.assertEqual(c["between"][0], "old")  # oldest commit wins a word
        self.assertEqual(len({h for h, _ in c.values()}), len(c))  # each commit gives at most one word
        self.assertEqual(len(c), 2)

    def test_skips_merges_code_and_snake_case(self):
        subs = [("m", "Merge pull request #12 from someone/branch"), ("c", "Use `foo_bar_baz` for the lookup call"),
                ("s", "Rename helper_function_name across the whole project")]
        c = cc.candidates(subs)
        self.assertNotIn("foo", c)
        self.assertNotIn("helper", c)
        self.assertNotIn("pull", c)
        self.assertTrue(all(h == "s" for h, _ in c.values()))  # only whole words from the plain subject

    def test_length_bounds(self):
        subs = [("a", "Zip it in the quickest manner now")]
        self.assertEqual(list(cc.candidates(subs, min_len=9, max_len=9)), [])
        self.assertEqual(list(cc.candidates(subs, 8, 8)), ["quickest"])

    def test_clue_blanks_exactly_the_answer(self):
        self.assertEqual(cc.clue_text("fences", "Fixed broken fences around the gate"), "Fixed broken ______ around the gate")
        self.assertEqual(cc.clue_text("gate", "Gate and gateway"), "____ and gateway")


class Layout(unittest.TestCase):
    def pz(self, seed="1"):
        subs = [("h%d" % i, s) for i, s in enumerate(SUBJECTS)]
        return cc.make_puzzle(subs, seed)

    def test_grid_is_a_valid_crossword(self):
        pz = self.pz()
        self.assertGreaterEqual(len(pz["placed"]), 5)
        # every run of 2+ letters is exactly one placed word, and nothing else
        self.assertEqual(runs(pz["grid"]), sorted(pz["placed"]))

    def test_connected(self):
        pz = self.pz()
        grid = pz["grid"]
        seen, stack = set(), [next(iter(grid))]
        while stack:
            p = stack.pop()
            if p in seen:
                continue
            seen.add(p)
            for d in ((0, 1), (1, 0), (0, -1), (-1, 0)):
                q = (p[0] + d[0], p[1] + d[1])
                if q in grid:
                    stack.append(q)
        self.assertEqual(seen, set(grid))

    def test_deterministic_and_seed_changes_layout(self):
        a, b = self.pz("1"), self.pz("1")
        self.assertEqual(cc.format_puzzle(a), cc.format_puzzle(b))
        outs = {cc.format_puzzle(self.pz(str(i))) for i in range(6)}
        self.assertGreater(len(outs), 1)

    def test_numbers_and_clues_cover_all_words(self):
        pz = self.pz()
        listed = sorted(w for _, w in pz["across"] + pz["down"])
        self.assertEqual(listed, sorted(w for w, *_ in pz["placed"]))
        text = cc.format_puzzle(pz)
        self.assertEqual(text.count("____") >= len(pz["placed"]), True)

    def test_answers_hidden_unless_asked(self):
        pz = self.pz()
        grid_part = cc.format_puzzle(pz).split("ACROSS")[0]
        self.assertNotRegex(grid_part, "[A-Z]")
        self.assertRegex(cc.format_puzzle(pz, answers=True).split("ACROSS")[0], "[A-Z]")


class Cli(unittest.TestCase):
    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = cc.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_not_a_repo(self):
        code, _, err = self.run_main([tempfile.mkdtemp()])
        self.assertEqual(code, 2)
        self.assertIn("error", err)

    def test_too_few_words(self):
        code, _, err = self.run_main([make_repo(["tiny repo history here ok"])])
        self.assertEqual(code, 2)
        self.assertIn("need 3", err)

    def test_runs_on_a_repo_and_is_stable(self):
        d = make_repo()
        c1, o1, _ = self.run_main([d, "--seed", "x"])
        c2, o2, _ = self.run_main([d, "--seed", "x"])
        self.assertEqual((c1, c2), (0, 0))
        self.assertEqual(o1, o2)
        self.assertIn("ACROSS", o1)

    def test_same_puzzle_in_a_clone(self):
        d = make_repo()
        c = tempfile.mkdtemp()
        subprocess.run(["git", "clone", "-q", d, c + "/x"], check=True, capture_output=True)
        self.assertEqual(self.run_main([d])[1], self.run_main([c + "/x"])[1])


if __name__ == "__main__":
    unittest.main()
