import re

with open(r'C:\workspace\Tech-Cyan-Desktop-Advanced\scripts\tests\test_6c_verification.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace all Unicode checkmarks and crosses
content = content.replace('✓', 'OK')
content = content.replace('✗', 'FAIL')

with open(r'C:\workspace\Tech-Cyan-Desktop-Advanced\scripts\tests\test_6c_verification.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Done")