"""The window itself, loaded from the installed program: run on Xvfb, with the program's path as argument."""
import importlib.machinery, importlib.util, signal, subprocess, sys, unittest

loader = importlib.machinery.SourceFileLoader("tasks_program", sys.argv.pop(1))
program = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
loader.exec_module(program)
GLib, Gtk = program.GLib, program.Gtk


def run_for(ms):
    loop = GLib.MainLoop()
    GLib.timeout_add(ms, loop.quit)
    loop.run()


class Window(unittest.TestCase):
    def setUp(self):
        self.window = program.Tasks()
        self.addCleanup(self.window.hide)

    def test_nothing_chosen_nothing_done(self):
        looks = []
        original = self.window.refresh
        self.window.refresh = lambda: looks.append(1) or original()
        for _ in range(3):
            self.window._send(signal.SIGTERM)       # nothing selected: nothing is ended
        run_for(1700)
        self.assertEqual(looks, [])
        buttons = self.buttons()
        self.window.view.get_selection().unselect_all()
        self.assertEqual([b.get_sensitive() for b in buttons], [False, False])
        self.window.view.get_selection().select_path(0)
        self.assertEqual([b.get_sensitive() for b in buttons], [True, True])

    def buttons(self):
        top = self.window.get_child().get_children()[0]
        return [b for b in top.get_children() if type(b) is Gtk.Button]

    def dim(self, pid):
        return self.window.store[self.window.rows[pid]][7] is not None

    def child(self, code):
        child = subprocess.Popen([sys.executable, "-c", code + "; print(flush=True); time.sleep(30)"], stdout=subprocess.PIPE)
        self.addCleanup(child.stdout.close)
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)
        child.stdout.readline()
        self.window.refresh()
        self.select(child.pid)
        return child

    def test_end_is_told_at_once_and_the_row_goes_soon(self):
        child = self.child("import time")
        name = self.window.before[child.pid].name
        self.buttons()[0].clicked()
        self.assertIn(name, self.window.status.get_text())
        self.assertTrue(self.dim(child.pid))
        self.window.refresh()                       # the two-second look does not wipe it
        self.assertIn(name, self.window.status.get_text())
        child.wait(5)
        run_for(300)
        self.assertNotIn(child.pid, self.window.rows)
        self.assertNotIn(name, self.window.status.get_text())
        self.assertEqual(self.window.asked, {})

    def test_a_second_click_does_not_end_the_next_one(self):
        first, second = self.child("import time"), self.child("import time")
        self.window.search.set_text(first.args[-1])
        run_for(400)
        for row in self.window.sorted:
            if row[0] == first.pid:
                self.window.view.set_cursor(row.path)       # as a click does
        self.assertEqual(self.window.selected(), [first.pid])
        end = self.buttons()[0]
        end.clicked()
        first.wait(5)
        run_for(300)
        self.assertNotIn(first.pid, self.window.rows)
        self.assertEqual(self.window.selected(), [])
        self.assertFalse(end.get_sensitive())
        end.clicked()
        run_for(200)
        self.assertIsNone(second.poll())

    def test_one_that_does_not_answer_is_told_and_can_be_killed(self):
        child = self.child("import signal, time; signal.signal(15, signal.SIG_IGN)")
        end, kill = self.buttons()
        end.clicked()
        asked = self.window.status.get_text()
        run_for(3400)
        late = self.window.status.get_text()
        self.assertNotEqual(late, asked)
        self.assertIn(self.window.before[child.pid].name, late)
        self.assertFalse(self.dim(child.pid))
        run_for(2100)
        self.assertEqual(self.window.status.get_text(), late)
        kill.clicked()
        self.assertEqual(child.wait(5), -signal.SIGKILL)
        run_for(300)
        self.assertNotIn(child.pid, self.window.rows)

    def test_what_cannot_be_ended_is_told_for_long_enough_to_read(self):
        child = self.child("import time")
        self.window.before[child.pid].start -= 1
        self.buttons()[0].clicked()
        run_for(2500)
        self.assertIn(str(child.pid), self.window.status.get_text())
        self.assertIsNone(child.poll())

    def select(self, pid):
        self.window.search.set_text(str(pid))
        run_for(400)
        selection = self.window.view.get_selection()
        selection.unselect_all()
        for row in self.window.sorted:
            if row[0] == pid:
                selection.select_iter(row.iter)
        self.assertEqual(self.window.selected(), [pid])

    def test_a_number_taken_by_another_process_loses_the_selection_and_is_not_signalled(self):
        child = subprocess.Popen(["sleep", "30"])
        self.addCleanup(child.kill)
        self.window.refresh()
        self.select(child.pid)
        # what was shown was an earlier process with this number
        self.window.before[child.pid].start -= 1
        self.window._send(signal.SIGKILL)
        run_for(100)
        self.assertIsNone(child.poll())
        self.select(child.pid)
        self.window.before[child.pid].start -= 1
        self.window.refresh()
        self.assertEqual(self.window.selected(), [])


if __name__ == "__main__":
    unittest.main()
