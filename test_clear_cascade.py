#!/usr/bin/env python3
"""Test para verificar el cascade delete de clear_conversation_sessions."""

import tempfile
import os
from vendor.document_engine.src.documental.database import Repository

def test_clear_conversation_sessions_cascade():
    """Test que verifica que clear_conversation_sessions elimina en cascada."""
    import tempfile
    import os
    
    # Crear BD temporal
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    tmp.close()
    db_path = tmp.name
    
    try:
        repo = Repository(db_path, create_if_missing=True)
        conn = repo.conn
        c = conn.cursor()
        
        # Verificar que foreign_keys está activado
        c.execute("PRAGMA foreign_keys")
        fk_status = c.fetchone()[0]
        print(f"Foreign keys habilitados: {fk_status}")
        
        # Insertar 3 sesiones con datos relacionados
        session_ids = ['session-1', 'session-2', 'session-3']
        chat_ids = ['chat-1', 'chat-2', 'chat-3']
        msg_ids = ['msg-1', 'msg-2', 'msg-3']
        cite_ids = ['cite-1', 'cite-2', 'cite-3']
        
        for i in range(3):
            # Sesión
            c.execute('''
                INSERT INTO conversation_sessions (session_id, title, provider_mode, created_at, updated_at, message_count, is_archived)
                VALUES (?, ?, ?, datetime('now'), datetime('now'), ?, 0)
            ''', (session_ids[i], f'Session {i+1}', 'mock', i*2))
            
            # Chat
            c.execute('''
                INSERT INTO conversation_chats (chat_id, session_id, title, provider_mode, created_at, updated_at)
                VALUES (?, ?, ?, ?, datetime('now'), datetime('now'))
            ''', (chat_ids[i], session_ids[i], f'Chat {i+1}', 'mock'))
            
            # Mensaje
            c.execute('''
                INSERT INTO conversation_messages (message_id, chat_id, role, content, evidence_json, citations_json, provider_mode, tokens_used, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ''', (msg_ids[i], chat_ids[i], 'user', f'Question {i+1}', '[]', '{}', 'mock', 0))
            
            # Cita
            c.execute('''
                INSERT INTO evidence_citations (evidence_id, message_id, doc_index, page_number, section_text, source_hash, is_historical, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, datetime('now'))
            ''', (cite_ids[i], msg_ids[i], 0, 1, 'Test section', 'hash123', 0))
        
        conn.commit()
        
        # Verificar conteos antes
        c.execute("SELECT COUNT(*) FROM conversation_sessions")
        sessions_before = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM conversation_chats")
        chats_before = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM conversation_messages")
        msgs_before = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM evidence_citations")
        cites_before = c.fetchone()[0]
        
        print(f"Antes: sessions={sessions_before}, chats={chats_before}, msgs={msgs_before}, cites={cites_before}")
        
        # Llamar a clear_conversation_sessions
        count = repo.clear_conversation_sessions()
        print(f"Sesiones eliminadas reportadas: {count}")
        
        # Verificar conteos después
        c.execute("SELECT COUNT(*) FROM conversation_sessions")
        sessions_after = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM conversation_chats")
        chats_after = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM conversation_messages")
        msgs_after = c.fetchone()[0]
        c.execute("SELECT COUNT(*) FROM evidence_citations")
        cites_after = c.fetchone()[0]
        
        print(f"Después: sessions={sessions_after}, chats={chats_after}, msgs={msgs_after}, cites={cites_after}")
        
        # Verificaciones
        assert sessions_after == 0, f"Esperaba 0 sesiones, got {sessions_after}"
        assert chats_after == 0, f"Esperaba 0 chats, got {chats_after}"
        assert msgs_after == 0, f"Esperaba 0 mensajes, got {msgs_after}"
        assert cites_after == 0, f"Esperaba 0 citas, got {cites_after}"
        assert count == 3, f"Esperaba 3 sesiones eliminadas, got {count}"
        
        print("✅ TEST PASÓ: Cascade delete funciona correctamente")
        return True
        
    finally:
        if 'repo' in locals():
            repo.close()
        if os.path.exists(db_path):
            try:
                os.unlink(db_path)
            except PermissionError:
                pass  # Windows puede retener el archivo momentáneamente


def test_history_service_clear():
    """Test usando HistoryService.clear_conversation_sessions()."""
    import tempfile
    import os
    import sys
    
    # Añadir el directorio src al path
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))
    
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
    tmp.close()
    db_path = tmp.name
    
    try:
        repo = Repository(db_path, create_if_missing=True)
        from tech_cyan.settings_service import SettingsService
        from tech_cyan.history_service import HistoryService
        
        settings = SettingsService(repo)
        history = HistoryService(settings)
        
        # Crear 3 sesiones
        for i in range(3):
            sid = history.create_conversation_session(f"Test Session {i+1}", "mock")
            history.add_conversation_message(sid, "user", f"Pregunta {i+1}", provider_mode="mock")
            history.add_conversation_message(sid, "assistant", f"Respuesta {i+1}", provider_mode="mock")
        
        # Verificar antes
        sessions = history.get_conversation_sessions()
        print(f"Sesiones antes: {len(sessions)}")
        
        # Limpiar
        count = history.clear_conversation_sessions()
        print(f"Eliminadas: {count}")
        
        # Verificar después
        sessions = history.get_conversation_sessions()
        print(f"Sesiones después: {len(sessions)}")
        
        assert len(sessions) == 0, "Debería haber 0 sesiones"
        assert count == 3, f"Deberían eliminarse 3, se eliminaron {count}"
        
        print("✅ TEST HistoryService.clear_conversation_sessions PASÓ")
        return True
        
    finally:
        if 'repo' in locals():
            repo.close()
        if os.path.exists(db_path):
            try:
                os.unlink(db_path)
            except PermissionError:
                pass  # Windows puede retener el archivo momentáneamente


if __name__ == "__main__":
    print("=== Test 1: Cascade delete en Repository ===")
    test_clear_conversation_sessions_cascade()
    
    print("\n=== Test 2: HistoryService.clear_conversation_sessions ===")
    test_history_service_clear()
    
    print("\n✅ TODOS LOS TESTS PASARON")