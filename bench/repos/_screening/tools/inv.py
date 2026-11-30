import json, sys
d = json.load(open(sys.argv[1]))
n = {}
for f in d["files"]:
    if f["kind"] != "program":
        if f["kind"] not in ("other",):
            print(f"   [{f['kind']}/{f.get('subkind')}] {f['path']}")
        continue
    st = f["parse_status"]; n[st] = n.get(st, 0) + 1
    print(f"{st:8s} {f['path']:40s} {','.join(f['programs']):20s} L={f['lines']:5d} calls={f['calls']} cpy={f['copybooks']} jcl={f['jcl_steps']}")
    if f["parse_reason"]:
        print("         ", f["parse_reason"].split("; tolerant")[0][:200])
print("SUMMARY", n)
