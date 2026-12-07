with open('src/tech_cyan/ui/main_window.py', 'r') as f:
    lines = f.readlines()

# Fix line 1562 - need to indent it to be inside the try block
lines[1561] = '                self._maintenance_thread.start()\n'

# Fix line 1563 - need to indent the except to match the try
lines[1562] = '            except Exception as e:\n'
lines[1563] = '                self._operation_running = False\n'
lines[1564] = '                self._maintenance_running = False\n'
lines[1565] = '                self._maintenance_thread = None\n'
lines[1566] = '                self._reset_maintenance_buttons()\n'
lines[1567] = '                self._show_error(f"Error al iniciar operacion: {e}")\n'

with open('src/tech_cyan/ui/main_window.py', 'w') as f:
    f.writelines(lines)
print('Fixed!')
