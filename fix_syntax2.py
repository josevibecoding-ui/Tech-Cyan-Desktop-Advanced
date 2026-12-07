with open('src/tech_cyan/ui/main_window.py', 'r') as f:
    lines = f.readlines()

# Fix line 2405 - need to indent it to be inside the if block
lines[2404] = '                self.history_service.delete_conversation_session(session["session_id"])\n'
lines[2405] = '                self._historial_cargar_conversaciones()\n'
lines[2406] = '                if self._current_conversation_session_id == session["session_id"]:\n'
lines[2407] = '                    self._current_conversation_session_id = None\n'
lines[2408] = '                    self.historial_chat_title.configure(text="Selecciona una conversación")\n'
lines[2409] = '                    for widget in self.historial_chat_messages.winfo_children():\n'
lines[2410] = '                        widget.destroy()\n'

with open('src/tech_cyan/ui/main_window.py', 'w') as f:
    f.writelines(lines)
print('Fixed!')
