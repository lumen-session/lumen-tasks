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


if __name__ == "__main__":
    unittest.main()
