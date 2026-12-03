with open('scripts/tests/test_f4_1_integration_logic.py', 'rb') as f:
    content = f.read()

old = b'def _show_error(self, message: str):\n        self.sidebar_status.set_status(f"Error: {message}", "error")\n\n    def wait_for_worker(self, timeout=1.0):'

new = b'def _show_error(self, message: str):\n        self.sidebar_status.set_status(f"Error: {message}", "error")\n\n    def on_closing(self):\n        self._closing = True\n        self.sidebar_status.set_status("Finalizando operaci\xc3\xb3n...", "warning")\n        if self._maintenance_running:\n            self._shutdown_pending = True\n            return\n        self._do_shutdown()\n\n    def wait_for_worker(self, timeout=1.0):'

if old in content:
    content = content.replace(old, new)
    with open('scripts/tests/test_f4_1_integration_logic.py', 'wb') as f:
        f.write(content)
    print('Replaced successfully')
else:
    print('Not found')
    # Debug: find the function
    idx = content.find(b'def _show_error')
    if idx >= 0:
        print('Found at', idx)
        print(repr(content[idx:idx+200]))
