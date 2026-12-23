import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import isolado  # noqa: E402,F401
from botlib.saidas import ditado  # noqa: E402


def entry(ts, delivery):
    return {"timestamp": ts, "metadata": {"linux": {"delivery": delivery}}}


class Clock:
    def __init__(self):
        self.t = 0.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


def run(phases, entries):
    """phases/entries: o que o superwhisper responde a cada volta; a última resposta se repete."""
    clock, i = Clock(), {"n": 0}

    def at(seq):
        return seq[min(i["n"], len(seq) - 1)]

    def sleep(s):
        i["n"] += 1
        clock.sleep(s)

    return ditado.wait_pasted("old", phase=lambda: at(phases), newest=lambda: at(entries),
                              sleep=sleep, now=clock.now, limit=60)


class WaitPasted(unittest.TestCase):
    def test_returns_the_new_dictation_once_it_is_pasted(self):
        got = run(["recording", "recording", "processing", "idle"],
                  [entry("old", "pasted"), entry("old", "pasted"), entry("new", None), entry("new", "pasted")])
        self.assertEqual(got["timestamp"], "new")

    def test_cancelled_recording_sends_nothing(self):
        self.assertIsNone(run(["recording", "idle"], [entry("old", "pasted")]))

    def test_a_recording_cancelled_by_superwhisper_stops_the_wait_soon(self):
        for stopped in ("cancelled", "unloaded"):
            clock, phases = Clock(), ["recording", stopped]
            got = ditado.wait_pasted("old", phase=lambda: phases.pop(0) if len(phases) > 1 else phases[0],
                                     newest=lambda: entry("old", "pasted"), sleep=clock.sleep, now=clock.now)
            self.assertIsNone(got)
            self.assertLess(clock.t, 10, stopped)

    def test_a_dictation_only_copied_is_not_sent(self):
        self.assertIsNone(run(["recording", "idle"], [entry("old", "pasted"), entry("new", "copied")]))

    def test_gives_up_when_superwhisper_does_not_answer(self):
        self.assertIsNone(run([""], [{}]))


class Wake(unittest.TestCase):
    def wake(self, readies, limit=30):
        clock, loads, answers = Clock(), [], list(readies)
        ok = ditado.wake(ready=lambda: answers.pop(0) if len(answers) > 1 else answers[0],
                         load=lambda: loads.append(1), sleep=clock.sleep, now=clock.now, limit=limit)
        return ok, len(loads), clock.t

    def test_ready_models_start_at_once(self):
        self.assertEqual(self.wake([True]), (True, 0, 0.0))

    def test_unloaded_models_are_loaded_once_and_waited_for(self):
        ok, loads, waited = self.wake([False, False, False, True])
        self.assertEqual((ok, loads), (True, 1))
        self.assertGreater(waited, 0)

    def test_models_that_never_load_give_up(self):
        ok, loads, waited = self.wake([False], limit=5)
        self.assertEqual((ok, loads), (False, 1))
        self.assertLessEqual(waited, 6)


if __name__ == "__main__":
    unittest.main()
