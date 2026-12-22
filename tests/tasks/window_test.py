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

    def test_end_looks_again_once(self):
        looks = []
        original = self.window.refresh
        self.window.refresh = lambda: looks.append(1) or original()
        for _ in range(3):
            self.window._send(signal.SIGTERM)       # nothing selected: nothing is ended
        run_for(1700)
        self.assertEqual(len(looks), 3)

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
