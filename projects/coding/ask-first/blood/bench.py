import subprocess,time,re,statistics as s,sys
from pathlib import Path
def run(c,d):
    t=time.perf_counter(); r=subprocess.run(c,cwd=d,capture_output=True,text=True); return time.perf_counter()-t,r
def body(m,i,lang):
    f="" if lang=="rust" else ""
    call=f"step_{m}_{i-1}(a)" if i else "x"
    sc=";" if lang=="rust" else ""
    return (f"pub fn step_{m}_{i}(x: u64) -> u64 {{\n    let a = x / 3 + {i+1}{sc}\n    let b = a % 97 + {m+1}{sc}\n    let c = if b > 50 {{ a }} else {{ b }}{sc}\n"
            f"    let d = {call}{sc}\n    let e = c / 2 + d / 2{sc}\n    if e > a {{ e - a }} else {{ a - e }}\n}}\n\n")
def make(root,lang,mods,fns):
    root=Path(root)
    if lang=="rust":
        subprocess.run(["cargo","new","-q","--vcs","none",str(root)],check=True)
        for m in range(mods): (root/f"src/m{m}.rs").write_text("".join(body(m,i,lang) for i in range(fns)))
        (root/"src/main.rs").write_text("".join(f"mod m{m};\n" for m in range(mods))+"fn main() {\n    let mut t: u64 = 0;\n"+"".join(f"    t = t / 2 + m{m}::step_{m}_{fns-1}({m});\n" for m in range(mods))+'    println!("{t}");\n}\n')
    else:
        subprocess.run(["blood","new",str(root)],check=True,capture_output=True)
        n=root.name
        for m in range(mods): (root/f"m{m}.blood").write_text(f"namespace {n}.m{m}\n\n"+"".join(body(m,i,lang) for i in range(fns)))
        (root/"main.blood").write_text(f"namespace {n}\n\npub fn main() needs {{ std.sys.Stdio }} fails {{ std.sys.IoError }} {{\n    let t: u64 = 0\n"+"".join(f"    t = t / 2 + {n}.m{m}.step_{m}_{fns-1}({m})\n" for m in range(mods))+'    std.sys.Stdio.write_out("${t}\\n")?\n}\n')
    return root
for mods,fns in [tuple(map(int,a.split('x'))) for a in sys.argv[1:]]:
    lines=mods*fns*9
    for lang,cmd,ext in (("blood",["blood","check"],"blood"),("rust",["cargo","check","-q","--offline"],"rs")):
        d=make(f"/home/u/p{lang}{mods}",lang,mods,fns)
        t0,r=run(cmd,d)
        if r.returncode: print(lang,"FAILED",(r.stdout+r.stderr)[:900]); continue
        f=d/(f"m{mods//2}.blood" if lang=="blood" else f"src/m{mods//2}.rs"); ts=[]; txt=f.read_text()
        for k in range(7):
            f.write_text(txt.replace(f"% 97 + {mods//2+1}",f"% {101+k} + {mods//2+1}",1)); t,r=run(cmd,d); assert r.returncode==0; ts.append(t)
        f.write_text(txt.replace("-> u64 {\n    let a = x / 3 + 1","-> u64 {\n    let a = \"oops\" / 3 + 1",1)); t,r=run(cmd,d)
        print(f"{lang} {lines} lines: first {t0:.2f}s, after one-line change median {s.median(ts):.3f}s ({min(ts):.3f}-{max(ts):.3f}), planted type error caught {r.returncode!=0}",flush=True)
