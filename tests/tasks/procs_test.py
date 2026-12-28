import os, signal, subprocess, sys, time, unittest

import lumen_procs as procs


class Procs(unittest.TestCase):
    def test_a_process_is_seen_with_what_it_runs(self):
        p = subprocess.Popen(["sleep", "30"])
        self.addCleanup(p.kill)
        seen = procs.snapshot()
        me = seen[p.pid]
        self.assertEqual(me.name, "sleep")
        self.assertEqual(me.command, "sleep 30")
        self.assertEqual(me.uid, os.getuid())
        self.assertTrue(me.user)
        self.assertIn(os.getpid(), seen)

    def test_the_processor_used_between_two_looks(self):
        p = subprocess.Popen([sys.executable, "-c", "while True: pass"])
        self.addCleanup(p.kill)
        time.sleep(0.2)
        before = procs.snapshot()
        t = time.monotonic()
        time.sleep(1.0)
        now = procs.with_cpu(procs.snapshot(), before, time.monotonic() - t)
        self.assertGreater(now[p.pid].cpu, 50)

    def test_ending_a_process_of_ours(self):
        p = subprocess.Popen(["sleep", "30"])
        self.assertIs(procs.send(p.pid, signal.SIGTERM), True)
        self.assertEqual(p.wait(5), -signal.SIGTERM)

    def test_what_is_gone_is_said(self):
        p = subprocess.Popen(["true"])
        p.wait()
        self.assertEqual(procs.send(p.pid), "it is gone already")

    def test_a_number_taken_by_another_process_is_not_signalled(self):
        p = subprocess.Popen(["sleep", "30"])
        self.addCleanup(p.kill)
        seen = procs.snapshot()[p.pid]
        self.assertEqual(procs.send(p.pid, signal.SIGKILL, seen.start - 1), "it is gone already")
        time.sleep(0.2)
        self.assertIsNone(p.poll())
        self.assertIs(procs.send(p.pid, signal.SIGTERM, seen.start), True)
        self.assertEqual(p.wait(5), -signal.SIGTERM)

    def test_one_that_ended_is_not_there_even_before_its_parent_looks(self):
        p = subprocess.Popen(["sleep", "30"])
        start = procs.snapshot()[p.pid].start
        self.assertTrue(procs.there(p.pid, start))
        self.assertFalse(procs.there(p.pid, start - 1))
        p.kill()
        time.sleep(0.2)
        self.assertFalse(procs.there(p.pid, start))     # a zombie still
        p.wait()
        self.assertFalse(procs.there(p.pid, start))

    def test_sizes_and_totals(self):
        self.assertEqual(procs.memory_text(512), "512 B")
        self.assertEqual(procs.memory_text(1536), "1.5 KiB")
        self.assertEqual(procs.memory_text(3 * 1024 ** 3), "3.0 GiB")
        used, total, load = procs.totals()
        self.assertTrue(0 < used <= total)
        self.assertRegex(procs.uptime_text(), r"^\d+d \d\d:\d\d$")


if __name__ == "__main__":
    unittest.main()
