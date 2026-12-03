with open('src/tech_cyan/ui/main_window.py', 'r', encoding='utf-8') as f:
    content = f.read()

idx = content.find('elif operation == "reindex_collection":')
if idx >= 0:
    section = content[idx:idx+300]
    print(section)