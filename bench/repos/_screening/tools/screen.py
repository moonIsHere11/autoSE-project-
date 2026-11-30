import re, sys
from pathlib import Path
EXT = {".cbl", ".cob", ".cobol"}
OOS = [(r"\bEXEC\s+SQL\b","SQL"),(r"\bEXEC\s+CICS\b","CICS"),(r"\bEXEC\s+DLI\b","DLI"),(r"INDEXED","INDEXED"),(r"RELATIVE","RELATIVE"),
       (r"^.{6}[ ]\s*(SORT|MERGE)\s+\S","SORT"),(r"SCREEN\s+SECTION","SCREEN"),(r"REPORT\s+SECTION","REPORT"),
       (r"\bCALL\s+[A-Z][A-Z0-9-]*\b(?!\s*['\"])","dynCALL?"),(r"ACCEPT\s+\S+\s+FROM\s+(DATE|TIME|DAY)","DATE"),
       (r"ACCEPT\s+\S+\s+(AT|LINE)\b","ACCEPT-AT"),(r"DISPLAY\s+.*\b(AT|LINE)\s+\d","DISP-AT"),(r"FUNCTION\s+(CURRENT-DATE|RANDOM)","nondet")]
def scan(root):
    progs=[]; cpy=0
    for f in sorted(Path(root).rglob("*")):
        if not f.is_file(): continue
        s=f.suffix.lower()
        if s in (".cpy",".copy"): cpy+=1; continue
        if s not in EXT: continue
        t=f.read_text(errors="replace")
        if not re.search(r"PROCEDURE\s+DIVISION",t,re.I):
            cpy+=1; continue
        loc=sum(1 for l in t.splitlines() if l.strip() and not (len(l)>6 and l[6] in "*/"))
        flags=sorted({w for rx,w in OOS if re.search(rx,t,re.I|re.M)})
        calls=len(re.findall(r"\bCALL\s+['\"]",t,re.I))
        copies=len(re.findall(r"\bCOPY\s+",t,re.I))
        progs.append((str(f.relative_to(root)),loc,flags,calls,copies))
    return progs,cpy
if __name__=="__main__":
    if len(sys.argv)>2:
        p,c=scan(sys.argv[1])
        for x in p: print(x)
        print("cpy",c); sys.exit()
    for d in sorted(Path(sys.argv[1]).iterdir()):
        if not d.is_dir(): continue
        p,c=scan(d)
        clean=[x for x in p if not x[2]]
        print(f"{d.name:55s} progs={len(p):3d} clean={len(clean):3d} cleanLOC={sum(x[1] for x in clean):6d} totLOC={sum(x[1] for x in p):6d} cpy={c:3d} calls={sum(x[3] for x in p)} copies={sum(x[4] for x in p)}")
