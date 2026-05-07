import json

def get_keys(obj, indent=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            print(f"{indent}{k}")
            if isinstance(v, (dict, list)):
                if isinstance(v, list) and len(v) > 0 and isinstance(v[0], dict):
                    print(f"{indent}  [0] ->")
                    get_keys(v[0], indent + "    ")
                else:
                    get_keys(v, indent + "  ")

with open("data.json", encoding="utf-8") as f:
    d = json.load(f)
    
with open("data_keys.txt", "w", encoding="utf-8") as out:
    import sys
    sys.stdout = out
    get_keys(d)
