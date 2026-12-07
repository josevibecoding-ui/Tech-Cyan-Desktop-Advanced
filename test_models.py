import sys
sys.path.insert(0, 'src')
sys.path.insert(0, 'vendor/document_engine/src')

from tech_cyan.models import (
    ConversationSessionDTO, ConversationMessageDTO, 
    SearchHistoryDTO, OperationHistoryDTO,
    new_id, now_iso, to_json, from_json
)

# Test 1: DTOs
print('Test 1: DTOs...')
session = ConversationSessionDTO(
    session_id='test1', title='Test', created_at='2024-01-01T00:00:00',
    updated_at='2024-01-01T00:00:00', message_count=0, provider_mode='mock', is_archived=False
)
print('  ConversationSessionDTO:', session.to_dict())

msg = ConversationMessageDTO(
    message_id='msg1', session_id='test1', role='user', content='Hola',
    evidence_json='[]', citations_json='{}', provider_mode='mock',
    warnings_json='[]', tokens_used=10, created_at='2024-01-01T00:00:00'
)
print('  ConversationMessageDTO:', msg.to_dict())

search = SearchHistoryDTO(search_id='s1', query='test', filters_json='{}', results_count=5, provider_mode='mock', clicked_doc_id=None, created_at='2024-01-01T00:00:00')
print('  SearchHistoryDTO:', search.to_dict())

op = OperationHistoryDTO(operation_id='op1', operation_type='scan', display_name='Escanear', started_at='2024-01-01T00:00:00', finished_at=None, duration_seconds=None, status='running', result_summary='', items_processed=0, ocr_pages=0, warnings_json='[]', errors_json='[]', error_code=None, triggered_by='user', created_at='2024-01-01T00:00:00')
print('  OperationHistoryDTO:', op.to_dict())

# Test utilidades
print('Test 2: Utilidades...')
print('  new_id():', new_id())
print('  now_iso():', now_iso())
print('  to_json({"a": 1}):', to_json({"a": 1}))
json_str = '{"a": 1}'
print('  from_json("' + json_str + '"):', from_json(json_str))

print('\nTodos los tests de modelos pasaron!')