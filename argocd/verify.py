#!/usr/bin/env python3
"""Check the generated Applications offline, the way Argo CD's repo-server renders them.

For every kustomize source in out/*.yaml: copy the repo, write the Application's images/patches into
that source's kustomization (what Argo CD does), run `kustomize build`, then
  1. without the simulation patches and sim-images.yaml, the union of all sources must equal `kustomize build example`
     (same objects, same content) -- the split into layers changes nothing;
  2. with them, no production address may be left, and every simulation patch must have changed
     something (a patch whose target does not match fails silently in kustomize).

  python3 verify.py <path to cgu-manifests clone>
"""
import copy, glob, json, os, shutil, subprocess, sys, tempfile, yaml

HERE = os.path.dirname(os.path.abspath(__file__))
PROD = ["120.126.23.7", "120.126.23.246", "120.126.23.25", "10.100.4.40", "10.100.4.71",
        "/kflow_dev/shared"]

def kfile(d):
    for n in ("kustomization.yaml", "kustomization.yml", "Kustomization"):
        if os.path.exists(os.path.join(d, n)):
            return os.path.join(d, n)
    raise SystemExit(f"no kustomization in {d}")

def build(repo, path, images, patches):
    with tempfile.TemporaryDirectory() as tmp:
        work = os.path.join(tmp, "repo")
        shutil.copytree(repo, work, ignore=shutil.ignore_patterns(".git"), symlinks=True)
        kf = kfile(os.path.join(work, path))
        k = yaml.safe_load(open(kf)) or {}
        if images:
            k.setdefault("images", [])
            for spec in images:          # same parsing as `kustomize edit set image`
                name, _, rest = spec.partition("=")
                img = {"name": name}
                if rest:
                    new, _, tag = rest.rpartition(":") if ":" in rest.split("/")[-1] else (rest, "", "")
                    img["newName"] = new
                    if tag:
                        img["newTag"] = tag
                elif ":" in name.split("/")[-1]:
                    n, _, tag = name.rpartition(":")
                    img = {"name": n, "newTag": tag}
                k["images"] = [i for i in k["images"] if i.get("name") != img["name"]] + [img]
        if patches:
            k["patches"] = (k.get("patches") or []) + patches
        yaml.safe_dump(k, open(kf, "w"))
        r = subprocess.run(["kustomize", "build", os.path.dirname(kf)], capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"kustomize build {path} failed:\n{r.stderr}")
        return [d for d in yaml.safe_load_all(r.stdout) if d]

def key(d):
    return (d.get("apiVersion"), d["kind"], d["metadata"].get("namespace", ""), d["metadata"]["name"])

def main():
    repo = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    sim = yaml.safe_load(open(os.path.join(HERE, "sim-patches.yaml"))) or {}
    sim_images = yaml.safe_load(open(os.path.join(HERE, "sim-images.yaml"))) or []
    apps = [yaml.safe_load(open(f)) for f in sorted(glob.glob(os.path.join(HERE, "out", "*.yaml")))]
    apps = [a for a in apps if a["kind"] == "Application" and "sources" in a["spec"]]

    plain, patched, owner = {}, {}, {}
    ok = True
    for app in apps:
        for s in app["spec"]["sources"]:
            kz = s.get("kustomize", {})
            if s["path"].startswith("argocd/"):   # sim-only additions: not part of example/,
                for d in build(repo, s["path"], kz.get("images"), kz.get("patches", [])):  # only scanned
                    patched[key(d)] = d
                print(f"sim-only source {s['path']}: left out of the comparison with example/")
                continue
            all_i = kz.get("images")
            base_i = [i for i in (all_i or []) if i not in sim_images]
            sim_p = sim.get(s["path"], [])
            all_p = kz.get("patches", [])
            base_p = [p for p in all_p if p not in sim_p]
            for d in build(repo, s["path"], base_i, base_p):
                k = key(d)
                if k in plain:
                    print(f"DUPLICATE {k} in {owner[k]} and {app['metadata']['name']}"); ok = False
                plain[k] = d; owner[k] = app["metadata"]["name"]
            if sim_p:
                after = {key(d): d for d in build(repo, s["path"], all_i, all_p)}
                before = {key(d): d for d in build(repo, s["path"], all_i, base_p)}
                changed = [k for k in after if after[k] != before.get(k)] + [k for k in before if k not in after]
                print(f"sim patches on {s['path']}: {len(sim_p)} patch(es), {len(changed)} object(s) changed: "
                      + ", ".join(f"{k[1]}/{k[3]}" for k in changed))
                if len(changed) == 0:
                    print("  ERROR: simulation patches changed nothing"); ok = False
                patched.update(after)
            else:
                patched.update({key(d): d for d in build(repo, s["path"], all_i, base_p)})

    ex = subprocess.run(["kustomize", "build", os.path.join(repo, "example")], capture_output=True, text=True)
    example = {key(d): d for d in yaml.safe_load_all(ex.stdout) if d}
    missing, extra = set(example) - set(plain), set(plain) - set(example)
    def no_keep(d):      # the PVC protection annotation is an intended difference
        d = copy.deepcopy(d)
        ann = d["metadata"].get("annotations") or {}
        if ann.get("argocd.argoproj.io/sync-options") == "Prune=false,Delete=false":
            del ann["argocd.argoproj.io/sync-options"]
            if not ann:
                d["metadata"].pop("annotations")
        return d
    differ = [k for k in set(example) & set(plain) if example[k] != no_keep(plain[k])]
    print(f"\nexample: {len(example)} objects | layers (no sim patches): {len(plain)} objects")
    print(f"missing from layers: {len(missing)}  extra in layers: {len(extra)}  content differs: {len(differ)}")
    for k in sorted(missing)[:20]: print("  missing", k)
    for k in sorted(extra)[:20]: print("  extra  ", k)
    for k in sorted(differ)[:20]: print("  differs", k)
    if missing or extra or differ:
        ok = False

    text = json.dumps(list(patched.values()))
    left = [p for p in PROD if p in text]
    print(f"\nproduction addresses left after simulation patches: {left or 'none'}")
    if left:
        ok = False
        for d in patched.values():
            s = json.dumps(d)
            for p in left:
                if p in s:
                    print(f"  {p} in {key(d)}")
    print("\nRESULT:", "OK" if ok else "FAILED")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
