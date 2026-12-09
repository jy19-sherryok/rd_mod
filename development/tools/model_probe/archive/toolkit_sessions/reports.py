import json

data=json.load(open('reports-dump.json',encoding='utf8'))
def walk(node, path=''):
    if isinstance(node, dict):
        text = node.get('text') or node.get('message') or ''
        if 'skip' in str(text).lower():
            print(path, '|', str(text)[:300])
        for key in ('children','records','roots'):
            for child in node.get(key, []) or []:
                walk(child, path + '/' + key)
    elif isinstance(node, list):
        for child in node:
            walk(child, path)
walk(data)
